from fastapi import APIRouter, Depends
from . import db
from .db import T, s, insert
from .controls import admin, check
from .automation import emit
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1")


@router.get("/health")
def health():
    with db.engine.connect() as c:
        c.execute(s.text("SELECT 1"))
    return {"status": "ok"}


def superuser(u=Depends(admin)):
    check(u.role == db.roles[0], "Super administrator required", 403)
    return u


@router.get("/system")
def system(u=Depends(superuser)):
    p, t, a = T["profiles"].c, T["disabled_users"].c, T["audit_logs"]
    with db.engine.connect() as c:
        return dict(
            kpis=dict(
                database=c.dialect.name,
                mode="Private demo" if db.portfolio else "Local demo" if db.demo else "Supabase",
                health="Connected",
            ),
            users=c.execute(
                s.select(p.id, p.name, p.role, t.id.is_(None).label("enabled"))
                .select_from(
                    T["profiles"].outerjoin(T["disabled_users"], p.id == t.profile)
                )
                .where(p.hospital == u.hospital)
            )
            .mappings()
            .all(),
            tables={
                "Recent audit log": c.execute(
                    a.select()
                    .where(a.c.hospital == u.hospital)
                    .order_by(a.c.created.desc())
                    .limit(100)
                )
                .mappings()
                .all()
            },
        )


@router.post("/system/users/{id}/toggle")
def toggle(id: str, u=Depends(superuser)):
    p, t, sessions = T["profiles"], T["disabled_users"], T["sessions"]
    with db.engine.begin() as c:
        check(
            id != u.id
            and c.scalar(p.select().where(p.c.id == id, p.c.hospital == u.hospital)),
            "Cannot change user",
        )
        if not c.execute(t.delete().where(t.c.profile == id)).rowcount:
            insert(c, u.hospital, "disabled_users", profile=id)
            c.execute(sessions.delete().where(sessions.c.profile == id))
        insert(
            c, u.hospital, "audit_logs", actor=u.id, action="Account toggle", record=id
        )
    return {"result": "Account updated"}


class Settings(BaseModel):
    message: str = Field(min_length=1, max_length=200)


@router.post("/system/notice")
def notice(body: Settings, u=Depends(superuser)):
    with db.engine.begin() as c:
        notice_id = insert(c, u.hospital, "notifications", patient=None, message=body.message)
        emit(c, u.hospital, "admin.notice", notice_id)
        insert(
            c,
            u.hospital,
            "audit_logs",
            actor=u.id,
            action="Staff notice",
            record=u.hospital,
        )
    return {"result": "Staff notice published"}
