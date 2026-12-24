import pytest, time
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from sqlalchemy.dialects import postgresql
from app import db, main, access, automation, predictions, sessions, controls
from app.db import T, s, roles, insert
from app.views import queries


@pytest.fixture
def setup(tmp_path, monkeypatch):
    engine = s.create_engine("sqlite:///" + str(tmp_path / "advanced.db"))
    for module in (db, access, main):
        monkeypatch.setattr(module, "engine", engine)
    monkeypatch.setenv("N8N_ENABLED", "false")
    monkeypatch.setenv("GEMINI_ENABLED", "false")
    monkeypatch.setattr(predictions, "folder", tmp_path)
    db.meta.create_all(engine)
    with engine.begin() as c:
        h = db.uid()
        c.execute(T["hospitals"].insert().values(id=h, name="Unit"))

        def add(k, **kw):
            return insert(c, h, k, **kw)

        dep = add("departments", name="General")
        d = add(
            "doctors",
            name="D",
            specialty="Test",
            department=dep,
            weekdays="0123456",
            opening=8,
            closing=16,
            fee=500,
        )
        p, p2 = [
            add(
                "patients",
                name=n,
                dob="2000-01-01",
                phone="0000000000",
                gender="",
                email="",
                archived=0,
                blood="",
                address="",
                emergency="",
                history="",
                allergies="",
            )
            for n in ["First", "Other"]
        ]
        for i, r in enumerate(roles):
            user = add(
                "profiles",
                name=r,
                subject=db.uid(),
                role=r,
                doctor=d if i == 3 else None,
                patient=p if i == 6 else None,
            )
            add(
                "sessions",
                profile=user,
                token=sessions.key("token" + str(i)),
                expires=int(time.time()) + 100,
            )
        bed = add("beds", name="B", ward=add("wards", name="W"), status="Available")
        m = add(
            "medicines",
            name="Test",
            supplier=add("suppliers", name="S", phone="0"),
            unit="box",
            generic="test",
            batch="test",
            manufacturer="test",
            category="demo",
            price=20,
            cost=10,
            quantity=1,
            threshold=2,
            expiry="2099-01-01",
        )
        a = add(
            "appointments",
            doctor=d,
            patient=p,
            slot="2099-01-02T08:30",
            status="Confirmed",
        )
    client = TestClient(
        main.app,
        base_url="http://testserver/api/v1/",
        headers={"Authorization": "Bearer token1"},
    )
    yield client, dict(h=h, p=p, p2=p2, d=d, b=bed, m=m, a=a)
    engine.dispose()


@pytest.mark.parametrize("role", range(7), ids=roles)
def test_roles(setup, role):
    client, x = setup
    client.headers["Authorization"] = "Bearer token" + str(role)
    result = client.get("workspace")
    assert result.status_code == 200
    assert client.get("ml/metrics").status_code == (200 if role < 2 else 403)
    if role == 6:
        assert len(result.json()["data"]["patients"]) == 1


@pytest.mark.parametrize("kind", ["booking", "bed", "inventory"])
def test_race(setup, kind):
    client, x = setup
    path, payload = {
        "booking": (
            "appointments",
            dict(
                patient=x["p"], doctor=x["d"], day="2099-01-01", slot="2099-01-01T08:30"
            ),
        ),
        "bed": ("actions/admit", dict(patient=x["p"], bed=x["b"])),
        "inventory": ("actions/withdraw", dict(id=x["m"], quantity="1")),
    }[kind]
    with ThreadPoolExecutor(2) as pool:
        results = list(
            pool.map(lambda _: client.post(path, json=payload).status_code, [0, 1])
        )
    assert sorted(results) == [201 if kind == "booking" else 200, 409]


def test_reservation(setup):
    c, x = setup
    assert c.post(
        "actions/reserve", json=dict(bed=x["b"], patient=x["p"], minutes="10")
    ).is_success
    assert (
        c.post("actions/admit", json=dict(bed=x["b"], patient=x["p2"])).status_code
        == 409
    )
    with db.engine.begin() as conn:
        conn.execute(T["reservations"].update().values(expires="2000-01-01"))
    assert c.post("actions/admit", json=dict(bed=x["b"], patient=x["p2"])).is_success


def test_dedup_and_simulation(setup):
    c, x = setup
    with db.engine.begin() as conn:
        a = automation.emit(conn, x["h"], "appointment.created", x["a"])
        assert a == automation.emit(conn, x["h"], "appointment.created", x["a"])
    assert automation.process(a) == "Simulated"
    assert automation.process(a) is None


def test_webhook_auth_and_retry(setup, monkeypatch):
    client, x = setup
    monkeypatch.setenv("N8N_ENABLED", "true")
    monkeypatch.setenv("N8N_NOTIFICATION_WEBHOOK_URL", "https://example.invalid")
    monkeypatch.setenv("N8N_WEBHOOK_SECRET", "s" * 32)
    seen = []

    def fake(url, **kw):
        seen.append(kw)
        raise automation.httpx.ConnectError("offline")

    monkeypatch.setattr(automation.httpx, "post", fake)
    assert client.post("automation/test").json()["result"] == "Pending"
    assert seen[0]["headers"]["X-MediSync-Secret"] == "s" * 32
    assert seen[0]["headers"]["Idempotency-Key"] == seen[0]["json"]["id"]
    assert set(seen[0]["json"]) == {"event", "id", "record", "created"}
    with db.engine.begin() as conn:
        conn.execute(automation.E.update().values(attempts=3, due=""))
    assert automation.process(seen[0]["json"]["id"]) == "Failed"


def test_fallback_and_validation(setup):
    c, x = setup
    assert c.post("ml/no-show", json={"appointment": "oops"}).status_code == 422
    for path in ["ml/no-show", "ml/waiting-time"]:
        assert not c.post(path, json={"appointment": x["a"]}).json()["available"]
    assert (
        c.post("ai/chat", json={"question": "visits today"}).json()["source"] == "Local"
    )
    assert c.get("analytics/overview").json()["kpis"]["visits"] == 0
    assert (
        c.get("analytics/inventory?start=2026-01-01&end=2025-01-01").status_code == 422
    )


@pytest.mark.parametrize("fmt", ["pdf", "xlsx", "csv"])
def test_report(setup, fmt):
    c, x = setup
    response = c.post(
        "reports/generate",
        json=dict(
            start="2026-01-01", end="2026-01-07", name="Daily operations", format=fmt
        ),
    )
    assert response.is_success
    file = c.get("reports/" + response.json()["id"] + "/download")
    assert file.content.startswith(
        {"pdf": b"%PDF", "xlsx": b"PK", "csv": b"\xef\xbb\xbf"}[fmt]
    )


def test_postgres_ddl_compile():
    for t in db.meta.sorted_tables:
        assert s.schema.CreateTable(t).compile(dialect=postgresql.dialect())
    assert len(queries("postgresql")) == 10


@pytest.mark.parametrize("kind", ["waiting-time", "no-show"])
def test_numeric_inputs(setup, monkeypatch, kind):
    class Estimator:
        def predict(self, x):
            assert x.to_numpy(dtype=float)[0, 0] in range(7)
            return [12]

        def predict_proba(self, x):
            import numpy

            self.predict(x)
            return numpy.array([[0.9, 0.1]])

    data = {k: (Estimator(), ["weekday", "hour"]) for k in ["waiting", "no-show"]}
    monkeypatch.setattr(
        predictions, "bundle", lambda h: dict(models=data, version="test")
    )
    c, x = setup
    assert c.post("ml/" + kind, json={"appointment": x["a"]}).is_success


def test_rate_limit():
    key = db.uid()
    controls.limit(key, 1)
    with pytest.raises(access.HTTPException) as error:
        controls.limit(key, 1)
    assert error.value.status_code == 429


def test_bad_pdf():
    with pytest.raises(access.HTTPException):
        controls.pdf("JVBERi0xLjQK")
