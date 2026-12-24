"""Run in backend with a disposable local PostgreSQL bin directory as argument."""

import os, sys, secrets, subprocess, tempfile, socket, json, uuid
from pathlib import Path
from contextlib import closing


def run():
    binaries = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(dir="../.checkpoints") as tmp:
        path = Path(tmp).resolve()
        pwd = secrets.token_hex(24)
        file = path / "password"
        file.write_text(pwd + "\n")
        data = path / "data"
        subprocess.run(
            [
                binaries / "initdb.exe",
                "-D",
                data,
                "-U",
                "postgres",
                "-A",
                "scram-sha-256",
                "--pwfile",
                file,
                "--locale=C",
                "-E",
                "UTF8",
            ],
            check=True,
        )
        file.unlink()
        with closing(socket.socket()) as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        ctl = [binaries / "pg_ctl.exe", "-D", data]
        subprocess.run(
            ctl
            + ["-o", f"-h 127.0.0.1 -p {port}", "-l", path / "pg.log", "-w", "start"],
            check=True,
        )
        try:
            os.environ.update(
                APP_ENV="staging",
                DEMO_MODE="false",
                IMPORT_SYNTHETIC="yes",
                SUPABASE_URL="https://example.invalid",
                SUPABASE_JWKS_URL="https://example.invalid/auth/v1/.well-known/jwks.json",
                FRONTEND_URL="https://example.invalid",
                DATABASE_URL=f"postgresql+psycopg://postgres:{pwd}@127.0.0.1:{port}/postgres",
            )
            from app import db
            from app.views import queries
            from alembic import command, config
            from copy_synthetic import migrate

            os.environ["SUPABASE_ROLE_MAP"] = json.dumps(
                {r: str(uuid.uuid4()) for r in db.roles}
            )
            with db.engine.begin() as c:
                for role in ["anon", "authenticated"]:
                    c.exec_driver_sql("CREATE ROLE " + role)
            command.upgrade(config.Config("alembic.ini"), "head")
            counts = migrate()
            print(
                "Imported",
                len(counts),
                "tables",
                sum(counts.values()),
                "rows",
                flush=True,
            )
            with db.engine.connect() as c:
                for name in queries("postgresql"):
                    c.exec_driver_sql("SELECT * FROM vw_" + name).fetchall()
                for role in ("anon", "authenticated"):
                    for name in list(db.T) + ["vw_" + k for k in queries("postgresql")]:
                        assert not c.scalar(
                            db.s.text(
                                "SELECT has_table_privilege(:role,:name,'SELECT')"
                            ),
                            {"role": role, "name": name},
                        )
                assert c.exec_driver_sql(
                    "SELECT count(*) FROM pg_class WHERE relrowsecurity"
                ).scalar() >= len(db.T)
                print("Views, RLS and revoked reads verified")
            try:
                migrate()
            except RuntimeError as e:
                assert "empty" in str(e)
            else:
                raise AssertionError("Nonempty target accepted")
            db.engine.dispose()
        finally:
            subprocess.run(ctl + ["-m", "fast", "-w", "stop"], check=True)


if __name__ == "__main__":
    run()
