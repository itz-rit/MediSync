from fastapi.testclient import TestClient

from app import access, db, main


def test_reception(tmp_path, monkeypatch):
    engine = db.s.create_engine("sqlite:///" + str(tmp_path / "test.db"))
    monkeypatch.setattr(main, "engine", engine)
    monkeypatch.setattr(access, "engine", engine)
    monkeypatch.setattr(access, "demo", True)
    monkeypatch.setattr(db, "engine", engine)
    db.meta.create_all(engine)
    with engine.begin() as c:
        h = db.uid()
        c.execute(db.T["hospitals"].insert().values(id=h, name="Demo"))
        for role in ["Receptionist", "Patient"]:
            db.insert(c, h, "profiles", name=role, role=role, subject=db.uid())
        dep = db.insert(c, h, "departments", name="General")
        docs = [
            db.insert(
                c,
                h,
                "doctors",
                name=name,
                department=dep,
                specialty="General",
                fee=0,
                opening=8,
                closing=20,
                weekdays="0123456",
            )
            for name in ["A", "B"]
        ]
        from app.sessions import provision

        provision(c)
    client = TestClient(main.app, base_url="http://testserver/api/v1/")
    monkeypatch.setattr(main, "now", lambda: "2026-12-24T08:00:00")
    day = "2026-12-24"
    url = "schedule?day=" + day
    assert client.get(url).status_code == 401

    def login(name):
        client.headers["Authorization"] = (
            "Bearer "
            + client.post(
                "login", json={"login": name, "password": "Meridian!26-" + name}
            ).json()["token"]
        )

    login("patient")
    assert client.get(url).status_code == 403
    login("reception")
    pid = client.post(
        "patients", json=dict(name="Test", phone="0123456789", dob="1999-01-01")
    ).json()["id"]
    slot = client.get("slots", params=dict(day=day, doctor=docs[0])).json()[0]

    def book(doc):
        return client.post(
            "appointments", json=dict(day=day, doctor=doc, patient=pid, slot=slot)
        )

    aid = book(docs[0]).json()["id"]
    assert book(docs[1]).status_code == 409
    assert book(docs[0]).status_code == 409
    assert client.post(f"appointments/{aid}/cancel").is_success
    aid = book(docs[0]).json()["id"]
    assert client.post(f"appointments/{aid}/check-in").is_success
    assert client.post(f"appointments/{aid}/check-in").status_code == 409
    assert [
        v["number"]
        for v in client.get(url).json()["appointments"]
        if v["status"] == "Waiting"
    ] == [1]
    engine.dispose()
