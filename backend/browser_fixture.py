"""Serve an isolated synthetic hospital for browser acceptance testing."""

from tempfile import TemporaryDirectory
from pathlib import Path
import os

if __name__ == "__main__":
    with TemporaryDirectory() as temp:
        os.environ["DATABASE_URL"] = (
            "sqlite:///" + (Path(temp) / "browser.db").as_posix()
        )
        import uvicorn
        from app import db, main, operations, sessions

        db.meta.create_all(db.engine)
        with db.engine.begin() as c:
            h = db.uid()
            c.execute(db.T["hospitals"].insert().values(id=h, name="Test"))

            def add(k, **values):
                return db.insert(c, h, k, **values)

            dep = add("departments", name="General")
            doctor = add(
                "doctors",
                name="Dr Test",
                department=dep,
                specialty="General",
                fee=60000,
                opening=8,
                closing=18,
                weekdays="0123456",
            )
            ward = add("wards", name="Test ward")
            for name in ["A", "B"]:
                add("beds", ward=ward, name=name, status="Available")
            for j, role in enumerate(db.roles):
                add(
                    "profiles",
                    name=role,
                    subject=db.uid(),
                    role=role,
                    doctor=doctor if j == 3 else None,
                    patient=None,
                )
            sessions.provision(c)
            supplier = add("suppliers", name="Test", phone="0000000000")
            add(
                "medicines",
                name="Synthetic",
                batch="TEST",
                generic="Test",
                manufacturer="Demo",
                category="Demo",
                unit="box",
                supplier=supplier,
                quantity=8,
                cost=100,
                price=200,
                threshold=2,
                expiry="2099-01-01",
            )
        main.now = operations.now = lambda: db.now()[:10] + "T08:00:00"

        @main.app.get("/fixture")
        def fixture():
            return "isolated"

        try:
            uvicorn.run(main.app, host="127.0.0.1", port=8019)
        finally:
            db.engine.dispose()
