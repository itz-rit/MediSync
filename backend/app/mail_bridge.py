"""Narrow n8n callback for synthetic staging. No Gmail credentials live here."""

import json
import re
import secrets
from datetime import date, timedelta
from uuid import UUID, uuid5

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, ConfigDict, StrictBool

from . import db
from .automation import target
from .db import T, env, s

router = APIRouter(prefix="/api/v1/automation/mail")
J = T["journals"]
KINDS = {
    "appointment.confirmed",
    "appointment.cancelled",
    "appointment.reminder",
    "inventory.low_stock",
    "admin.notice",
    "report.daily",
}
NAMESPACE = UUID("c7f16f6d-4e44-45eb-9ca4-7bb929c46a11")
ADDRESS = re.compile(
    r"[a-zA-Z0-9_+-]+(?:\.[a-zA-Z0-9_+-]+)*@[a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+"
)


def authorize(request: Request):
    secret = env("N8N_CALLBACK_SECRET", "")
    provided = request.headers.get("X-MediSync-Callback", "")
    local = request.client and request.client.host in {"127.0.0.1", "::1"}
    cloud = (
        env("N8N_CLOUD_CALLBACKS") == "true"
        and request.url.scheme == "https"
        and len(env("N8N_WEBHOOK_SECRET", "")) >= 32
    )
    if (
        env("APP_ENV") != "staging"
        or not (local or cloud)
        or len(request.headers.getlist("X-MediSync-Callback")) != 1
        or len(secret) < 32
        or secret == env("N8N_WEBHOOK_SECRET")
        or not secrets.compare_digest(secret.encode(), provided.encode())
    ):
        raise HTTPException(403, "Callback unavailable")


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid", str_max_length=80)
    id: UUID
    event: str
    record: str
    created: str
    channel: str
    dryRun: StrictBool


class Receipt(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: UUID
    claim: UUID


def row(c, table, hospital, key):
    t = T[table]
    result = (
        c.execute(t.select().where(t.c.hospital == hospital, t.c.id == key))
        .mappings()
        .first()
    )
    if not result:
        raise HTTPException(409, "Record unavailable")
    return result


def details(c, event, record):
    """Return a business key and only the fields needed for this template."""
    h, name = event.hospital, event.name
    today = db.now()[:10]
    if name.startswith("appointment."):
        visit = row(c, "appointments", h, record)
        if name == "appointment.cancelled":
            if visit.status != "Cancelled":
                return None
        elif visit.status != "Confirmed" or visit.slot < db.now()[:16]:
            return None
        if name == "appointment.reminder":
            tomorrow = (date.fromisoformat(today) + timedelta(days=1)).isoformat()
            if visit.slot[:10] not in (today, tomorrow):
                return None
        doctor = row(c, "doctors", h, visit.doctor)
        return record, {
            "doctor": doctor.name,
            "slot": visit.slot.replace("T", " "),
            "zone": env("HOSPITAL_TIMEZONE", "Asia/Kolkata"),
        }
    if name == "inventory.low_stock":
        m = row(c, "medicines", h, record)
        if m.quantity > m.threshold or m.expiry < today:
            return None
        return record + ":" + event.created[:10], {
            "item": m.name,
            "remaining": m.quantity,
            "threshold": m.threshold,
        }
    if name == "admin.notice":
        notice = row(c, "notifications", h, record)
        if notice.patient is not None:
            raise HTTPException(403, "Private notification")
        # Never place free-text notices in an external message.
        return record, {"issued": notice.created.replace("T", " ")}
    report = row(c, "reports", h, record)
    spec = json.loads(report.parameters)
    day = spec["start"]
    if (
        report.name != "Daily operations"
        or day != spec["end"]
        or day != event.created[:10]
        or spec.get("department")
    ):
        raise HTTPException(409, "Not a hospital daily report")
    a, p = T["appointments"].c, T["payments"].c
    count = c.scalar(
        s.select(s.func.count()).where(a.hospital == h, a.slot.startswith(day))
    )
    amount = c.scalar(
        s.select(s.func.sum(p.amount)).where(p.hospital == h, p.created.startswith(day))
    )
    return day, {
        "date": day,
        "bookings": count,
        "receipts": f"INR {(amount or 0) / 100:,.2f}",
    }


def approved_address(event_id):
    try:
        allowed = json.loads(env("N8N_TEST_RECIPIENTS", "[]"))
        approvals = json.loads(env("N8N_APPROVED_EVENTS", "{}"))
        address = approvals.get(event_id) if isinstance(approvals, dict) else None
    except ValueError:
        address = None
    if (
        not isinstance(address, str)
        or not isinstance(allowed, list)
        or address not in allowed
        or len(address) > 254
        or not ADDRESS.fullmatch(address)
        or len(address.split("@")[0]) > 64
        or any(
            len(label) > 63 or label.startswith("-") or label.endswith("-")
            for label in address.split("@")[1].split(".")
        )
    ):
        raise HTTPException(403, "Event recipient has no approval")
    return address


def existing(claim):
    if claim.kind == "mail.sent":
        return {"status": "duplicate"}
    # A crash between Gmail acceptance and our receipt must not cause a resend.
    raise HTTPException(409, "Reconcile previous mail claim")


@router.post("/claim", dependencies=[Depends(authorize)])
def claim(data: Envelope):
    eid = str(data.id)
    with db.engine.begin() as c:
        events = T["automation_events"]
        e = c.execute(events.select().where(events.c.id == eid)).mappings().first()
        if (
            not e
            or e.name != data.event
            or e.created != data.created
            or target(e.name) != data.channel
            or json.loads(e.payload) != {"record": data.record}
        ):
            raise HTTPException(409, "Outbox mismatch")
        if e.name not in KINDS:
            return {"status": "ignored"}
        if not data.dryRun:
            if env("N8N_ENABLED") != "true" or env("N8N_EMAIL_ENABLED") != "true":
                raise HTTPException(403, "Mail disabled")
            previous = (
                c.execute(
                    J.select().where(
                        J.c.hospital == e.hospital,
                        J.c.target == eid,
                        J.c.kind.in_(["mail.claimed", "mail.sent"]),
                    )
                )
                .mappings()
                .first()
            )
            if previous:
                return existing(previous)
            if e.status != "Sending" or e.due <= db.now():
                raise HTTPException(409, "No current outbox lease")
        context = details(c, e, data.record)
        if context is None:
            return {"status": "stale"}
        key, fields = context
        result = {"event": e.name, "fields": fields}
        if data.dryRun:
            return {**result, "status": "preview"}
        address = approved_address(eid)
        # One primary key across retries, parallel workers and equivalent events.
        cid = str(uuid5(NAMESPACE, json.dumps([e.hospital, e.name, key])))
        try:
            with c.begin_nested():
                c.execute(
                    J.insert().values(
                        hospital=e.hospital,
                        id=cid,
                        target=eid,
                        kind="mail.claimed",
                        data="{}",
                    )
                )
        except s.exc.IntegrityError:
            return existing(row(c, "journals", e.hospital, cid))
        return {
            **result,
            "status": "claimed",
            "recipient": address,
            "claim": cid,
            "id": eid,
        }


@router.post("/receipt", dependencies=[Depends(authorize)])
def receipt(data: Receipt):
    if env("N8N_ENABLED") != "true" or env("N8N_EMAIL_ENABLED") != "true":
        raise HTTPException(403, "Mail disabled")
    with db.engine.begin() as c:
        result = c.execute(
            J.update()
            .where(
                J.c.id == str(data.claim),
                J.c.target == str(data.id),
                J.c.kind.in_(["mail.claimed", "mail.sent"]),
            )
            .values(kind="mail.sent")
        )
        if result.rowcount != 1:
            raise HTTPException(409, "Unknown claim")
    return {"status": "sent"}
