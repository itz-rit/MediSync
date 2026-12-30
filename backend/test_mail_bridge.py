"""Local synthetic fixtures only. No network or live credentials."""

import json
from datetime import date, timedelta

import httpx
import pytest
from fastapi.testclient import TestClient

from app import automation, db, main, reports
from test_advanced import setup as hospital  # noqa: F401 - registered pytest fixture


@pytest.fixture
def bridge(request, monkeypatch):
    _, ids = request.getfixturevalue("hospital")
    monkeypatch.setenv("APP_ENV", "staging")
    monkeypatch.setenv("N8N_EMAIL_ENABLED", "false")
    monkeypatch.setenv("N8N_CALLBACK_SECRET", "c" * 40)
    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "h" * 40)
    monkeypatch.setenv("N8N_APPROVED_EVENTS", "{}")
    monkeypatch.setenv("N8N_TEST_RECIPIENTS", '["test@example.invalid"]')
    monkeypatch.setenv("N8N_CLOUD_CALLBACKS", "false")
    client = TestClient(
        main.app,
        base_url="http://localhost/api/v1/automation/mail/",
        client=("127.0.0.1", 52222),
        headers={"X-MediSync-Callback": "c" * 40},
    )

    def make(name, record=None):
        record = record or ids["a"]
        with db.engine.begin() as c:
            eid = automation.emit(c, ids["h"], name, record, db.uid())
            c.execute(
                automation.E.update()
                .where(automation.E.c.id == eid)
                .values(status="Sending", due="2099-01-01T00:00:00")
            )
            created = c.scalar(
                db.s.select(automation.E.c.created).where(automation.E.c.id == eid)
            )
        return {
            "id": eid,
            "event": name,
            "record": record,
            "created": created,
            "channel": automation.target(name),
            "dryRun": True,
        }

    def allow(*events):
        monkeypatch.setenv("N8N_ENABLED", "true")
        monkeypatch.setenv("N8N_EMAIL_ENABLED", "true")
        monkeypatch.setenv(
            "N8N_APPROVED_EVENTS",
            json.dumps({e["id"]: "test@example.invalid" for e in events}),
        )
        for e in events:
            e["dryRun"] = False

    return client, ids, make, allow


def test_callback_rejects_and_previews(bridge, monkeypatch):
    client, ids, make, allow = bridge
    event = make("appointment.confirmed")
    assert (
        client.post(
            "claim", json=event, headers={"X-MediSync-Callback": "wrong"}
        ).status_code
        == 403
    )
    assert client.post("claim", json=dict(event, record=ids["p"])).status_code == 409
    assert (
        client.post("claim", json=dict(event, channel="NOTIFICATION")).status_code
        == 409
    )
    assert (
        client.post(
            "claim", json=dict(event, recipient="test@example.invalid")
        ).status_code
        == 422
    )
    preview = client.post("claim", json=event).json()
    assert preview["status"] == "preview" and "recipient" not in preview
    assert preview["fields"]["doctor"] == "D" and "patient" not in json.dumps(preview)
    assert client.post("claim", json=dict(event, dryRun=False)).status_code == 403
    allow(event)
    for address in [
        "",
        "a@example.invalid,b@example.invalid",
        "a@example.invalid\r\nBcc: test@example.invalid",
    ]:
        monkeypatch.setenv("N8N_APPROVED_EVENTS", json.dumps({event["id"]: address}))
        assert client.post("claim", json=event).status_code == 403
    with db.engine.connect() as c:
        assert not c.scalar(db.T["journals"].select())


def test_confirmation_claim_and_replay(bridge):
    client, _ids, make, allow = bridge
    e = make("appointment.confirmed")
    other = make("appointment.confirmed")
    created = make("appointment.created")
    allow(e, other, created)
    assert client.post("claim", json=created).json() == {"status": "ignored"}
    reply = client.post("claim", json=e).json()
    assert reply["status"] == "claimed"
    db.engine.dispose()
    assert client.post("claim", json=e).status_code == 409
    assert client.post("claim", json=other).status_code == 409
    ack = {"id": e["id"], "claim": reply["claim"]}
    assert client.post("receipt", json=dict(ack, id=other["id"])).status_code == 409
    assert client.post("receipt", json=ack).json() == {"status": "sent"}
    for replay in [e, other]:
        assert client.post("claim", json=replay).json() == {"status": "duplicate"}


def test_daily_report_semantic_dedup(bridge):
    client, ids, make, allow = bridge
    day = db.now()[:10]
    with db.engine.begin() as c:
        reports = [
            db.insert(
                c,
                ids["h"],
                "reports",
                name="Daily operations",
                parameters=json.dumps({"start": day, "end": day}),
            )
            for _ in range(2)
        ]
    a, b = [make("report.daily", r) for r in reports]
    allow(a, b)
    result = client.post("claim", json=a).json()
    assert result["fields"] == {"date": day, "bookings": 0, "receipts": "INR 0.00"}
    assert (
        client.post(
            "receipt", json={"id": a["id"], "claim": result["claim"]}
        ).status_code
        == 200
    )
    assert client.post("claim", json=b).json() == {"status": "duplicate"}


def test_repeated_daily_tick_creates_one_report(bridge):
    _, ids, _, _ = bridge
    day = db.now()[:10]
    with db.engine.begin() as c:
        reports.daily(c, ids["h"], day)
        reports.daily(c, ids["h"], day)
        assert len(c.execute(db.T["reports"].select()).all()) == 1
        assert c.execute(automation.E.select()).one().name == "report.daily"


def test_eligibility_and_minimization(bridge):
    client, ids, make, _ = bridge
    tomorrow = str(date.fromisoformat(db.now()[:10]) + timedelta(days=1))
    a = db.T["appointments"]
    with db.engine.begin() as c:
        c.execute(a.update().values(slot=tomorrow + "T08:30"))
        notice = db.insert(
            c, ids["h"], "notifications", patient=None, message="internal-only"
        )
    assert (
        client.post("claim", json=make("appointment.reminder")).json()["status"]
        == "preview"
    )
    with db.engine.begin() as c:
        c.execute(a.update().values(status="Cancelled"))
    for name in ["appointment.reminder", "appointment.confirmed"]:
        assert client.post("claim", json=make(name)).json()["status"] == "stale"
    assert (
        client.post("claim", json=make("appointment.cancelled")).json()["status"]
        == "preview"
    )
    assert (
        client.post("claim", json=make("inventory.low_stock", ids["m"])).json()[
            "fields"
        ]["remaining"]
        == 1
    )
    reply = client.post("claim", json=make("admin.notice", notice)).json()
    assert set(reply["fields"]) == {"issued"} and "internal-only" not in json.dumps(
        reply
    )


def test_loopback_only_in_staging(bridge, monkeypatch):
    _, _, make, _ = bridge
    event = make("appointment.confirmed")
    with db.engine.connect() as c:
        row = c.execute(
            automation.E.select().where(automation.E.c.id == event["id"])
        ).one()
    monkeypatch.setenv("N8N_ENABLED", "true")

    def mock(url, **kw):
        assert kw["trust_env"] is False and kw["follow_redirects"] is False
        return httpx.Response(
            200, json={"status": "preview"}, request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(automation.httpx, "post", mock)
    var = "N8N_APPOINTMENT_WEBHOOK_URL"
    url = "http://localhost:5678/webhook/medisync/appointments"
    monkeypatch.setenv(var, url)
    assert automation.send(row) == "Simulated"
    for bad in (
        url + "?other",
        url.replace("localhost", "localhost.example"),
        url.replace("appointments", "notifications"),
    ):
        monkeypatch.setenv(var, bad)
        with pytest.raises(ValueError):
            automation.send(row)
    monkeypatch.setenv(var, url)
    monkeypatch.setenv("APP_ENV", "production")
    with pytest.raises(ValueError):
        automation.send(row)


def test_cloud_preview_requires_https_opt_in_and_secret(bridge, monkeypatch):
    _, _, make, _ = bridge
    event = make("appointment.confirmed")
    for scheme, enabled, token, status in [
        ("https", "false", "c" * 40, 403),
        ("http", "true", "c" * 40, 403),
        ("https", "true", "wrong", 403),
        ("https", "true", "c" * 40, 200),
    ]:
        monkeypatch.setenv("N8N_CLOUD_CALLBACKS", enabled)
        client = TestClient(
            main.app, base_url=f"{scheme}://localhost", client=("192.0.2.1", 5000)
        )
        response = client.post(
            "/api/v1/automation/mail/claim",
            json=event,
            headers={"X-MediSync-Callback": token},
        )
        assert response.status_code == status


def test_event_approval_alone_is_insufficient(bridge, monkeypatch):
    client, _, make, allow = bridge
    event = make("appointment.confirmed")
    allow(event)
    monkeypatch.setenv("N8N_TEST_RECIPIENTS", "[]")
    assert client.post("claim", json=event).status_code == 403


def test_cloud_empty_success_is_retryable(bridge, monkeypatch):
    _, _, make, _ = bridge
    event = make("appointment.confirmed")
    monkeypatch.setenv("N8N_ENABLED", "true")
    monkeypatch.setenv("N8N_APPOINTMENT_WEBHOOK_URL", "https://example.invalid/hook")
    monkeypatch.setattr(
        automation.httpx,
        "post",
        lambda url, **kw: httpx.Response(202, request=httpx.Request("POST", url)),
    )
    with db.engine.begin() as c:
        c.execute(
            automation.E.update()
            .where(automation.E.c.id == event["id"])
            .values(due=db.now())
        )
    assert automation.process(event["id"]) == "Pending"
