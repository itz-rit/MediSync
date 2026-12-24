from fastapi.testclient import TestClient
from app import db, access, main, operations, sessions


def test_workflows(tmp_path, monkeypatch):
    e = db.s.create_engine("sqlite:///" + str(tmp_path / "workflow.db"))
    for module in (main, db, access):
        monkeypatch.setattr(module, "engine", e)
    for module in (main, operations):
        monkeypatch.setattr(module, "now", lambda: "2026-12-24T08:00:00")
    db.meta.create_all(e)
    with e.begin() as c:
        h = db.uid()
        c.execute(db.T["hospitals"].insert().values(id=h, name="Test"))

        def add(k, **values):
            return db.insert(c, h, k, **values)

        dep = add("departments", name="OPD")
        doc = add(
            "doctors",
            name="Dr Test",
            department=dep,
            opening=8,
            closing=19,
            weekdays="0123456",
            fee=60000,
            specialty="General",
        )
        ward = add("wards", name="A")
        beds = [
            add("beds", ward=ward, name=str(j), status="Available") for j in range(2)
        ]
        for j, role in enumerate(db.roles):
            add(
                "profiles",
                name=role,
                subject=db.uid(),
                role=role,
                doctor=doc if j == 3 else None,
                patient=None,
            )
        sessions.provision(c)
    client = TestClient(main.app, base_url="http://testserver/api/v1/")
    tokens = {}

    def login(name):
        if name not in tokens:
            tokens[name] = client.post(
                "login", json=dict(login=name, password="Meridian!26-" + name)
            ).json()["token"]
        client.headers["Authorization"] = "Bearer " + tokens[name]

    def data():
        r = client.get("workspace")
        assert r.status_code == 200, r.text
        return r.json()["data"]

    def run(action, code=200, **kw):
        res = client.post("actions/" + action, json=kw)
        assert res.status_code == code, (action, res.text)
        return res.json().get("id")

    assert (
        client.post("login", json=dict(login="admin", password="bad")).status_code
        == 401
    )
    login("admin")
    assert not data()["appointments"]
    run("department", id=dep, name="Outpatient", status="Active", head=doc)
    dept2 = run("department", name="New", status="Active")
    doctor_fields = dict(
        name="Second",
        specialty="General",
        opening="9",
        closing="12",
        weekdays="0123456",
        fee="200",
        capacity="1",
        department=dept2,
    )
    doc2 = run("doctor", **doctor_fields)
    run("doctor", id=doc2, **{**doctor_fields, "specialty": "Updated"})
    assert (
        len(client.get("slots", params=dict(doctor=doc2, day="2026-12-24")).json()) == 6
    )
    run("department", id=dept2, name="New", status="Inactive")
    assert not client.get("slots", params=dict(doctor=doc2, day="2026-12-24")).json()
    run("department", id=dept2, name="New", status="Active")
    leave = run("leave", doctor=doc, day="2026-12-25")
    assert client.get("slots", params=dict(doctor=doc, day="2026-12-25")).json() == []
    run("restore", id=leave)
    supplier = run("supplier", name="S", phone="123")
    m = run(
        "batch",
        name="Test",
        category="A",
        generic="Test",
        manufacturer="M",
        supplier=supplier,
        batch="B",
        unit="box",
        price="100",
        cost="50",
        threshold="1",
        expiry="2027-01-01",
    )
    run("purchase", id=m, quantity="5")
    run("threshold", id=m, threshold="2")
    run("withdraw", id=m, quantity="1")
    run("purchase", id=m, quantity="1")
    run("bed", bed=beds[0], status="Maintenance")
    run("bed", bed=beds[0], status="Reserved")
    login("reception")

    def register(name):
        return client.post(
            "patients", json=dict(name=name, dob="2000-01-01", phone="0123456789")
        ).json()["id"]

    p = register("P")
    other = register("Other")
    run(
        "patient",
        id=p,
        name="Patient",
        phone="1234567890",
        dob="1999-10-10",
        archived="0",
    )
    a = client.post(
        "appointments",
        json=dict(patient=p, doctor=doc, day="2026-12-24", slot="2026-12-24T09:00"),
    ).json()["id"]
    assert client.post("appointments/" + a + "/check-in").is_success
    q = data()["queue_tokens"][0]["id"]
    run("transfer", id=q, doctor=doc2)
    assert not client.get("slots", params=dict(doctor=doc2, day="2026-12-24")).json()
    run("transfer", id=q, doctor=doc)
    run("prescribe", 403, id=q)
    assert "Patient" not in client.get("display").text
    login("doctor")
    assert [r["id"] for r in data()["patients"]] == [p]
    run("document", 404, patient=other)
    import io, base64
    from reportlab.pdfgen.canvas import Canvas

    out = io.BytesIO()
    page = Canvas(out)
    page.drawString(10, 10, "test")
    page.save()
    encoded = base64.b64encode(out.getvalue()).decode()
    run("document", 422, patient=p, name="bad", content="JVBERi0xLjQK")
    document = run("document", patient=p, name="Test", content=encoded)
    assert client.get("documents/" + document).json() == encoded
    assert (
        client.post(
            "appointments",
            json=dict(patient=p, doctor=doc, day="2026-12-25", slot="2026-12-25T09:00"),
        ).status_code
        == 201
    )
    for action in ["call", "skip", "recall", "start"]:
        run(action, id=q)
    rx = run(
        "prescribe",
        id=q,
        medicine=m,
        dosage="test",
        duration="test",
        frequency="test",
        instructions="test",
    )
    run("complete", id=q, notes="test", observations="test", readings="test")
    login("pharmacy")
    assert "patients" not in data()
    assert client.get("documents/" + document).status_code == 403
    with e.begin() as c:
        c.execute(db.T["medicines"].update().values(expiry="2025-01-01"))
    run("dispense", 422, id=rx, quantity="1")
    with e.begin() as c:
        c.execute(db.T["medicines"].update().values(expiry="2027-01-01"))
    run("dispense", 409, id=rx, quantity="6")
    run("dispense", id=rx, quantity="2")
    run("dispense", 409, id=rx, quantity="1")
    assert data()["medicines"][0]["quantity"] == 3
    login("reception")
    for bill in data()["invoices"]:
        run("pay", id=bill["id"], amount=str(bill["amount"]), method="Cash")
    login("admin")
    assert sum(r["amount"] for r in data()["payments"]) == 60200
    admission = run("admit", patient=p, bed=beds[0])
    run("admit", 409, patient=other, bed=beds[0])
    run("admit", 409, patient=p, bed=beds[1])
    login("nurse")
    assert len(data()["admissions"]) == 1
    run("move", id=admission, bed=beds[1])
    run(
        "discharge",
        id=admission,
        notes="test",
        department=dep,
        admissionFee="500",
        bedFee="1000",
    )
    login("super")
    assert all(b["status"] == "Cleaning" for b in data()["beds"])
    bill = run(
        "invoice",
        patient=p,
        department=dep,
        service="Service",
        amount="100",
        discount="15",
    )
    run("pay", id=bill, amount="50", method="Cash")
    run("pay", 409, id=bill, amount="36", method="Cash")
    run("pay", id=bill, amount="35", method="Cash")
    assert sum(b["amount"] - b["paid"] for b in data()["invoices"]) == 1500
    assert sum(b["paid"] for b in data()["invoices"]) == sum(
        r["amount"] for r in data()["payments"]
    )
    client.post("logout")
    assert client.get("workspace").status_code == 401
    with e.begin() as c:
        t = db.T["profiles"]
        c.execute(t.update().where(t.c.role == "Patient").values(patient=p))
    login("patient")
    personal = data()
    assert [r["id"] for r in personal["patients"]] == [p]
    assert len(personal["admissions"]) == 1
    assert "beds" not in personal
    run("patient", 403, id=other)
    with e.begin() as c:
        c.execute(db.T["sessions"].update().values(expires=0))
    assert client.get("workspace").status_code == 401
    e.dispose()
