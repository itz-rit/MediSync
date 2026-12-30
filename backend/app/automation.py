import json
import secrets
from datetime import datetime, timedelta
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends

from . import db
from .access import check
from .controls import admin
from .db import T, env, insert, now, s

router = APIRouter(prefix="/api/v1/automation")
require_admin = Depends(admin)
E, D, L = T["automation_events"], T["delivery"], T["automation_execution_logs"]


def target(name):
    return (
        "DAILY_REPORT"
        if name == "report.daily"
        else "APPOINTMENT"
        if name.startswith("appointment.")
        else "NOTIFICATION"
    )


def config(group):
    url = env("N8N_" + group + "_WEBHOOK_URL", "")
    if env("N8N_ENABLED", "false").lower() != "true":
        return ""
    if not db.demo and not url:
        raise ValueError("Live channel URL missing")
    return url


def emit(c, h, name, record, key=None):
    dedup = name + ":" + (key or record)
    existing = c.scalar(
        s.select(D.c.event).where(D.c.hospital == h, D.c.dedup == dedup)
    )
    if existing:
        return existing
    eid = insert(
        c,
        h,
        "automation_events",
        name=name,
        payload=json.dumps({"record": record}),
        status="Pending",
        attempts=0,
        due=now(),
    )
    insert(c, h, "delivery", event=eid, dedup=dedup, state="Pending")
    return eid


def send(row):
    url = config(target(row.name))
    if not url:
        return "Simulated"
    secret = env("N8N_WEBHOOK_SECRET", "")
    endpoint = urlsplit(url)
    # Only the local staging instance may use plain HTTP. Never follow redirects.
    route = {
        "APPOINTMENT": "appointments",
        "NOTIFICATION": "notifications",
        "DAILY_REPORT": "daily-reports",
    }[target(row.name)]
    local = env("APP_ENV") == "staging" and url in {
        f"http://{host}:5678/{prefix}/medisync/{route}"
        for host in ("127.0.0.1", "localhost")
        for prefix in ("webhook", "webhook-test")
    }
    if (
        not local
        and (
            endpoint.scheme != "https"
            or not endpoint.hostname
            or endpoint.username is not None
            or endpoint.password is not None
        )
        or len(secret) < 32
    ):
        raise ValueError("Invalid webhook settings")
    payload = json.loads(row.payload)
    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("record"), str)
        or not payload["record"]
    ):
        raise ValueError("Missing event reference")
    response = httpx.post(
        url,
        json={
            "id": row.id,
            "event": row.name,
            "created": row.created,
            "record": payload["record"],
        },
        headers={"X-MediSync-Secret": secret, "Idempotency-Key": row.id},
        timeout=min(30, max(1, int(env("N8N_TIMEOUT", "8")))),
        follow_redirects=False,
        trust_env=False,
    )
    response.raise_for_status()
    result = {}
    if response.content:
        try:
            result = response.json()
        except ValueError:
            result = {}
        if isinstance(result, dict) and result.get("status") in (
            "preview",
            "ignored",
            "stale",
        ):
            return "Simulated"
    if (
        response.status_code != 200
        or not isinstance(result, dict)
        or result.get("status") not in ("sent", "duplicate")
    ):
        raise ValueError("Missing MediSync acknowledgement")
    return "Delivered"


def process(eid):
    with db.engine.begin() as c:
        lease = (datetime.fromisoformat(now()) + timedelta(minutes=5)).isoformat()
        claimed = c.execute(
            E.update()
            .where(
                E.c.id == eid, E.c.status.in_(["Pending", "Sending"]), E.c.due <= now()
            )
            .values(status="Sending", due=lease, attempts=E.c.attempts + 1)
        )
        if not claimed.rowcount:
            return
        row = c.execute(E.select().where(E.c.id == eid)).mappings().one()
    try:
        state = send(row)
    except (httpx.HTTPError, ValueError):
        state = "Failed" if row.attempts >= 4 else "Pending"
    with db.engine.begin() as c:
        due = (
            datetime.fromisoformat(now()) + timedelta(seconds=30 * 2**row.attempts)
        ).isoformat()
        c.execute(E.update().where(E.c.id == eid).values(status=state, due=due))
        c.execute(D.update().where(D.c.event == eid).values(state=state))
        insert(
            c,
            row.hospital,
            "automation_execution_logs",
            event=eid,
            status="Retry" if state == "Pending" else state,
        )
    return state


def tick():
    day = datetime.fromisoformat(now()).date()
    with db.engine.begin() as c:
        for h in c.scalars(s.select(T["hospitals"].c.id)).all():

            def due(name, id, h=h):
                emit(c, h, name, id, id + str(day))

            a, m = T["appointments"].c, T["medicines"].c
            for aid in c.scalars(
                s.select(a.id).where(
                    a.hospital == h,
                    a.status == "Confirmed",
                    a.slot.startswith(str(day + timedelta(days=1))),
                )
            ):
                due("appointment.reminder", aid)
            for r in c.execute(s.select(m).where(m.hospital == h)).mappings():
                if r.quantity <= r.threshold:
                    due("inventory.low_stock", r.id)
                if str(day) <= r.expiry <= str(day + timedelta(days=30)):
                    due("inventory.expiring", r.id)
            if now()[11:16] >= env("DAILY_REPORT_TIME", "18:00"):
                from .reports import daily

                daily(c, h, str(day))
        ids = c.scalars(
            s.select(E.c.id)
            .where(E.c.status.in_(["Pending", "Sending"]), E.c.due <= now())
            .order_by(E.c.created)
            .limit(100)
        ).all()
    for eid in ids:
        process(eid)


@router.get("/workflows")
def workflows(u=require_admin):
    with db.engine.connect() as c:
        counts = dict(
            c.execute(
                s.select(E.c.status, s.func.count())
                .where(E.c.hospital == u.hospital)
                .group_by(E.c.status)
            ).all()
        )
        executions = dict(
            c.execute(
                s.select(L.c.status, s.func.count())
                .where(L.c.hospital == u.hospital)
                .group_by(L.c.status)
            ).all()
        )
        extra = {}
        if db.portfolio:
            from .portfolio import previews
            extra["previews"] = previews(c, u.hospital)
        return {
            **extra,
            "channels": {
                g: (
                    "Live configured"
                    if env("N8N_" + g + "_WEBHOOK_URL")
                    else ("Simulation" if db.demo else "Missing URL")
                )
                if env("N8N_ENABLED", "false").lower() == "true"
                else "Simulation"
                for g in ["APPOINTMENT", "NOTIFICATION", "DAILY_REPORT"]
            },
            "events": counts,
            "executions": executions,
            "total": sum(executions.values()),
            "last": c.scalar(
                s.select(s.func.max(L.c.created)).where(L.c.hospital == u.hospital)
            ),
        }


@router.get("/executions")
def executions(u=require_admin):
    with db.engine.connect() as c:
        return (
            c.execute(
                s.select(
                    E.c.id,
                    E.c.name,
                    E.c.status,
                    E.c.attempts,
                    L.c.created,
                    L.c.status.label("result"),
                )
                .outerjoin(L, L.c.event == E.c.id)
                .where(E.c.hospital == u.hospital)
                .order_by(L.c.created.desc())
                .limit(300)
            )
            .mappings()
            .all()
        )


@router.post("/test")
def test(u=require_admin):
    with db.engine.begin() as c:
        eid = emit(c, u.hospital, "connection.test", secrets.token_hex(8))
    return {"result": process(eid)}


@router.post("/events/{id}/retry")
def retry(id: str, u=require_admin):
    with db.engine.begin() as c:
        check(
            c.execute(
                E.update()
                .where(E.c.id == id, E.c.hospital == u.hospital, E.c.status == "Failed")
                .values(status="Pending", due=now(), attempts=0)
            ).rowcount,
            "Not a failed event",
            409,
        )
    return {"result": process(id)}
