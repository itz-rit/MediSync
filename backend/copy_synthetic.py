"""Transactional, staging-only synthetic import. Run from backend/."""

from pathlib import Path
from uuid import UUID
import json
from app import db
from app.db import T, s, env


def mapping():
    values = json.loads(env("SUPABASE_ROLE_MAP", "{}"))
    if set(values) != set(db.roles):
        raise ValueError("Map all seven roles in SUPABASE_ROLE_MAP")
    result = {role: str(UUID(value)) for role, value in values.items()}
    if len(set(result.values())) != 7:
        raise ValueError("Expected seven distinct Auth user IDs")
    return result


def migrate():
    if (
        db.demo
        or env("APP_ENV") != "staging"
        or env("IMPORT_SYNTHETIC") != "yes"
        or db.engine.dialect.name != "postgresql"
    ):
        raise RuntimeError("Explicit PostgreSQL staging import only")
    users = mapping()
    path = Path("medisync_demo.db").resolve(strict=True)
    local = s.create_engine("sqlite:///file:" + path.as_posix() + "?mode=ro&uri=true")
    counts = {}
    with local.connect() as src, db.engine.begin() as dst:
        src.exec_driver_sql("BEGIN")
        if src.exec_driver_sql("pragma foreign_key_check").first():
            raise RuntimeError("Source integrity check failed")
        if (
            dst.exec_driver_sql("SELECT version_num FROM alembic_version").scalar_one()
            != "005"
        ):
            raise RuntimeError("Migrate target first")
        dst.execute(s.text("SELECT pg_advisory_xact_lock(785132)"))
        if src.scalar(T["patient_documents"].select()):
            raise RuntimeError(
                "Move PDF files to private Storage before importing document-bearing datasets"
            )
        if sorted(src.scalars(s.select(T["profiles"].c.role))) != sorted(db.roles):
            raise RuntimeError("Expected one synthetic profile per role")
        for table in db.meta.sorted_tables:
            if dst.scalar(table.select().limit(1)):
                raise RuntimeError("Target must be empty: " + table.name)
            if table.name in ("sessions", "credentials"):
                continue
            count = 0
            for batch in src.execute(table.select()).mappings().partitions(250):
                items = [dict(r) for r in batch]
                if table.name == "profiles":
                    for item in items:
                        item["subject"] = users[item["role"]]
                if table.name == "automation_events" and any(
                    i["status"] in ("Pending", "Sending") for i in items
                ):
                    raise RuntimeError(
                        "Resolve pending events before transfer to avoid unintended delivery"
                    )
                dst.execute(table.insert(), items)
                count += len(items)
            if count != dst.scalar(s.select(s.func.count()).select_from(table)):
                raise RuntimeError("Count mismatch: " + table.name)
            counts[table.name] = count
    return counts


if __name__ == "__main__":
    print(json.dumps(migrate(), indent=2))
