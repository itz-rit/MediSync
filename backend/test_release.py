import os, sys, subprocess, time, json
from types import SimpleNamespace
from unittest.mock import MagicMock
import pytest, jwt, httpx
from cryptography.hazmat.primitives.asymmetric import ec
from app import access, assistant, automation, storage, db
from test_advanced import setup as fixture_setup
from google import genai
from google.genai import errors


@pytest.fixture
def system(fixture_setup):
    return fixture_setup


@pytest.mark.parametrize(
    "field,value",
    [
        ("DEMO_MODE", "true"),
        ("FRONTEND_URL", "https://*"),
        ("FRONTEND_URL", "http://localhost:5173"),
        ("DATABASE_URL", "postgresql://localhost/test"),
        ("SUPABASE_JWKS_URL", "https://wrong.invalid/jwks"),
    ],
)
def test_reject_config(field, value):
    env = dict(
        os.environ,
        APP_ENV="production",
        DEMO_MODE="false",
        FRONTEND_URL="https://ui.invalid",
        DATABASE_URL="postgresql://localhost/test?sslmode=require",
        SUPABASE_URL="https://project.invalid",
        SUPABASE_JWKS_URL="https://project.invalid/auth/v1/.well-known/jwks.json",
    )
    env[field] = value
    result = subprocess.run(
        [sys.executable, "-c", "import app.db"], env=env, capture_output=True
    )
    assert result.returncode and b"RuntimeError" in result.stderr


@pytest.mark.parametrize("origin,valid", [
    ("http://localhost:5173", True),
    ("http://127.0.0.1:5173", True),
    ("http://localhost.example:5173", False),
    ("http://localhost:5174", False),
])
def test_staging_origin(origin, valid):
    env = dict(os.environ, APP_ENV="staging", DEMO_MODE="false",
               FRONTEND_URL=origin, DATABASE_URL="postgresql://localhost/test?sslmode=require",
               SUPABASE_URL="https://project.invalid",
               SUPABASE_JWKS_URL="https://project.invalid/auth/v1/.well-known/jwks.json")
    result = subprocess.run([sys.executable, "-c", "import app.db"], env=env, capture_output=True)
    assert (result.returncode == 0) == valid


@pytest.mark.parametrize(
    "variant",
    [
        "valid",
        "logged_out",
        "missing_session",
        "staging_skew",
        "staging_future",
        "staging_expired",
        "production_future",
        "expired",
        "wrong_issuer",
        "wrong_audience",
        "unknown",
        "anonymous",
        "tampered",
    ],
)
def test_supabase_jwt(system, monkeypatch, variant):
    client, x = system
    monkeypatch.setattr(access, "demo", False)
    monkeypatch.setattr(access, "active_session", lambda c, sid, sub: variant != "logged_out")
    monkeypatch.setattr(db, "demo", False)
    monkeypatch.setenv("SUPABASE_URL", "https://project.invalid")
    key = ec.generate_private_key(ec.SECP256R1())
    monkeypatch.setattr(
        access,
        "signing_keys",
        lambda url: SimpleNamespace(
            get_signing_key_from_jwt=lambda token: SimpleNamespace(key=key.public_key())
        ),
    )
    with db.engine.connect() as c:
        p = db.T["profiles"].c
        sub = c.scalar(db.s.select(p.subject).where(p.role == "Patient"))
    claims = dict(
        session_id=db.uid(),
        sub=sub,
        iss="https://project.invalid/auth/v1",
        role="authenticated",
        aud="authenticated",
        iat=int(time.time()),
        exp=int(time.time()) + 60,
    )
    claims.update(
        {
            "staging_skew": {"iat": int(time.time()) + 2},
            "staging_future": {"iat": int(time.time()) + 30},
            "staging_expired": {"exp": int(time.time()) - 1},
            "production_future": {"iat": int(time.time()) + 30},
            "expired": {"exp": 1},
            "wrong_issuer": {"iss": "test"},
            "wrong_audience": {"aud": "test"},
            "unknown": {"sub": db.uid()},
            "anonymous": {"is_anonymous": True},
        }.get(variant, {})
    )
    monkeypatch.setenv("APP_ENV", "staging" if variant.startswith("staging") else "production")
    if variant == "missing_session":
        del claims["session_id"]
    token = jwt.encode(
        claims,
        key if variant != "tampered" else ec.generate_private_key(ec.SECP256R1()),
        algorithm="ES256",
    )
    client.headers["Authorization"] = "Bearer " + token
    result = client.get("workspace")
    assert result.status_code == ({"valid": 200, "staging_skew": 200, "unknown": 403}.get(variant, 401))
    if variant == "valid":
        assert [r["id"] for r in result.json()["data"]["patients"]] == [x["p"]]
        assert client.get("system").status_code == 403
        assert (
            client.post(
                "login", json={"login": "admin", "password": "demo"}
            ).status_code
            == 403
        )


@pytest.mark.parametrize("case", ["ok", "429", "503", "timeout", "invalid", "malformed", "empty"])
def test_sdk(monkeypatch, case):
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_MODEL", "demo-model")
    monkeypatch.setenv("GEMINI_API_KEY", "test-only")
    sdk = MagicMock()
    monkeypatch.setattr(genai, "Client", sdk)
    generate = sdk.return_value.__enter__.return_value.models.generate_content
    if case in ("429", "503"):
        generate.side_effect = errors.APIError(
            int(case), {"error": {"message": "failed"}}
        )
    elif case == "timeout":
        generate.side_effect = TimeoutError
    else:
        generate.return_value.text = {
            "invalid": '["other"]', "malformed": "{", "empty": "[]"
        }.get(case, '["visits"]')
    values = {"revenue_INR": 10, "visits": 2}
    keys, source = assistant.arrange("weekly", values)
    assert source == ("Gemini ordering" if case == "ok" else "Local fallback")
    assert keys == (["visits", "revenue_INR"] if case == "ok" else list(values))
    assert generate.call_args.kwargs["contents"].endswith(json.dumps(values))


def test_briefings_and_fallback(system, monkeypatch):
    from decimal import Decimal

    client, _ = system
    monkeypatch.setattr(
        assistant, "forecast",
        lambda *args: [{"week": Decimal("3.25"), "name": "local-only", "shortage": True}],
    )
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "fixture")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    sdk = MagicMock()
    monkeypatch.setattr(genai, "Client", sdk)
    generate = sdk.return_value.__enter__.return_value.models.generate_content
    generate.return_value.text = '["visits"]'
    for question, metric in [
        ("Hospital operational summary", "visits"),
        ("Appointment trends", "previous_week_bookings"),
        ("Bed occupancy", "occupied_beds"),
        ("Pharmacy demand", "projected_demand_7d_units"),
        ("Revenue analytics", "previous_week_same_days_INR"),
        ("Administrative KPI interpretation", "bookings"),
    ]:
        question += " private-canary 0000000000"
        result = client.post("ai/chat", json={"question": question}).json()
        assert result["source"] == "Gemini ordering" and metric in result["kpis"]
        prompt = generate.call_args.kwargs["contents"]
        assert "local-only" not in prompt
        if metric == "projected_demand_7d_units":
            assert result["kpis"][metric] == 3.25
        schema = generate.call_args.kwargs["config"].response_json_schema
        assert set(schema["items"]["enum"]) == set(result["kpis"])
        assert "private-canary" not in prompt and "0000000000" not in prompt
        assert json.loads(prompt[prompt.index("{"):]) == result["kpis"]
    assert generate.call_count == 6
    generate.side_effect = TimeoutError
    request = {"question": "Visits today"}
    first = client.post("ai/chat", json=request).json()
    assert first["source"] == "Local fallback"
    assert client.post("ai/chat", json=request).json() == first
    client.headers["Authorization"] = "Bearer token6"
    assert client.post("ai/chat", json=request).status_code == 403
    assert generate.call_count == 8


def test_private_storage(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://project.invalid")
    monkeypatch.setenv("SUPABASE_SERVICE_ROLE_KEY", "sb_secret_test_only")

    def fetch(url, headers, timeout):
        assert (
            "Authorization" not in headers
            and headers["apikey"] == "sb_secret_test_only"
        )
        return httpx.Response(200, content=b"pdf", request=httpx.Request("GET", url))

    monkeypatch.setattr(storage.httpx, "get", fetch)
    assert storage.storage("documents/example.pdf") == "cGRm"
    with pytest.raises(access.HTTPException):
        storage.storage("other/example.pdf")


@pytest.mark.parametrize(
    "channel,event",
    [
        ("NOTIFICATION", "inventory.low_stock"),
        ("NOTIFICATION", "admin.notice"),
        ("APPOINTMENT", "appointment.confirmed"),
        ("APPOINTMENT", "appointment.cancelled"),
        ("APPOINTMENT", "appointment.reminder"),
        ("DAILY_REPORT", "report.daily"),
    ],
)
def test_acknowledged_delivery(system, monkeypatch, channel, event):
    c, x = system
    monkeypatch.setenv("N8N_ENABLED", "true")
    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "x" * 32)
    monkeypatch.setenv(
        "N8N_" + channel + "_WEBHOOK_URL", "https://workflow.invalid/receiver"
    )
    calls = []

    def post(url, **kw):
        calls.append(url)
        assert kw["headers"]["Idempotency-Key"] == kw["json"]["id"]
        assert kw["json"]["event"] == event
        assert kw["headers"]["X-MediSync-Secret"] == "x" * 32
        return httpx.Response(200, json={"status": "sent"}, request=httpx.Request("POST", url))

    monkeypatch.setattr(automation.httpx, "post", post)
    with db.engine.begin() as conn:
        eid = automation.emit(conn, x["h"], event, x["a"])
    assert automation.process(eid) == "Delivered"
    assert automation.process(eid) is None and len(calls) == 1


@pytest.mark.parametrize("topic,values", [
    ("free text", {"visits": 1}),
    ("summary", {"patient": 123}),
    ("summary", {"visits": "synthetic name"}),
])
def test_aggregate_boundary(monkeypatch, topic, values):
    monkeypatch.setenv("GEMINI_ENABLED", "true")
    monkeypatch.setenv("GEMINI_API_KEY", "fixture")
    monkeypatch.setenv("GEMINI_MODEL", "fixture")
    sdk = MagicMock()
    monkeypatch.setattr(genai, "Client", sdk)
    assert assistant.arrange(topic, values) == (list(values), "Local fallback")
    sdk.assert_not_called()


def test_notice_outbox_contains_reference_only(system):
    client, _ = system
    body = {"message": "Synthetic operations notice"}
    assert client.post("system/notice", json=body).status_code == 403
    client.headers["Authorization"] = "Bearer token0"
    assert client.post("system/notice", json=body).status_code == 200
    with db.engine.connect() as conn:
        event = conn.execute(automation.E.select()).one()
        notice = conn.execute(db.T["notifications"].select()).one()
        assert event.name == "admin.notice" and event.status == "Pending"
        assert json.loads(event.payload) == {"record": notice.id}


def test_retry_schedule_and_stable_id(system, monkeypatch):
    from datetime import datetime, timedelta

    _, x = system
    clock = datetime(2026, 1, 1)
    monkeypatch.setattr(automation, "now", lambda: clock.isoformat())
    seen = []

    def offline(row):
        seen.append(row.id)
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(automation, "send", offline)
    with db.engine.begin() as conn:
        eid = automation.emit(conn, x["h"], "appointment.reminder", x["a"])
    for seconds in (60, 120, 240):
        assert automation.process(eid) == "Pending"
        clock += timedelta(seconds=seconds - 1)
        assert automation.process(eid) is None
        clock += timedelta(seconds=1)
    assert automation.process(eid) == "Failed"
    assert seen == [eid] * 4
