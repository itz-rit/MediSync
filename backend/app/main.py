from contextlib import contextmanager
from datetime import date
from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from .sessions import router
from .access import auth, check, get, query, slots
from .db import T, engine, env, insert, now, roles, s

from . import db

app = FastAPI()
if db.portfolio:
    from . import portfolio

    portfolio.install(app)
    engine = db.engine
from .automation import router as automation_router, emit
from .mail_bridge import router as mail_router
from .predictions import router as ml_router
from . import system, analytics, assistant, reports

for module in (system, analytics, assistant, reports):
    app.include_router(module.router)
app.include_router(ml_router)
app.include_router(automation_router)
app.include_router(mail_router)
app.include_router(router)


@app.middleware("http")
async def headers(request, call_next):
    from fastapi.responses import JSONResponse

    if (
        request.headers.get("content-length", "0").isdigit()
        and int(request.headers.get("content-length", "0")) > 3100000
    ):
        return JSONResponse({"detail": "Upload too large"}, 413)
    try:
        response = await call_next(request)
    except Exception as exc:
        import logging

        logging.getLogger(__name__).error(
            "Request failed method=%s error=%s", request.method, type(exc).__name__
        )
        response = JSONResponse({"detail": "Service temporarily unavailable"}, 500)
    response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


app.add_middleware(
    CORSMiddleware,
    allow_origins=[env("FRONTEND_URL", "http://localhost:5173")],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)


def booking_user(user=Depends(auth)):
    check(user.role in roles[:4] + [roles[6]], "Access denied", 403)
    return user


def reception(user=Depends(auth)):
    check(user.role in roles[:3], "Reception access required", 403)
    return user


@contextmanager
def transaction():
    try:
        with engine.begin() as c:
            if c.dialect.name == "sqlite":
                c.exec_driver_sql("BEGIN IMMEDIATE")
            else:
                c.execute(s.text("SELECT pg_advisory_xact_lock(785132)"))
            yield c
    except s.exc.IntegrityError:
        check(False, "Booking or queue conflict. Refresh and try again.", 409)


def audit(c, u, action, record):
    insert(c, u.hospital, "audit_logs", actor=u.id, action=action, record=record)
    return {"id": record}


@app.get("/api/v1/schedule")
def schedule(day: date, u=Depends(reception)):
    with engine.connect() as c:

        def rows(key, *fields):
            t = T[key].c
            return (
                c.execute(
                    query(key, u).with_only_columns(t.id, *(t[f] for f in fields))
                )
                .mappings()
                .all()
            )

        a = T["appointments"]
        q = T["queue_tokens"]
        stmt = (
            s.select(a.c.id, a.c.patient, a.c.doctor, a.c.slot, a.c.status, q.c.number)
            .outerjoin(q, (q.c.appointment == a.c.id) & (q.c.hospital == u.hospital))
            .where(a.c.hospital == u.hospital, a.c.slot.startswith(day.isoformat()))
            .order_by(a.c.slot)
        )
        return dict(
            today=now()[:10],
            patients=rows("patients", "name", "phone", "archived"),
            doctors=rows("doctors", "name", "department"),
            departments=rows("departments", "name"),
            appointments=c.execute(stmt).mappings().all(),
        )


class Patient(BaseModel):
    name: str = Field(max_length=120)
    phone: str = Field(pattern=r"^[0-9]{10}$")
    dob: date


@app.post("/api/v1/patients", status_code=201)
def register(data: Patient, u=Depends(reception)):
    check(data.name.strip() and data.dob.isoformat() <= now()[:10])
    with transaction() as c:
        pid = insert(
            c,
            u.hospital,
            "patients",
            name=data.name.strip(),
            phone=data.phone,
            dob=data.dob.isoformat(),
            archived=0,
            gender="Unspecified",
            email="",
            address="",
            history="",
            blood="",
            allergies="",
            emergency="",
        )
        return audit(c, u, "Registered patient", pid)


def available(c, u, doctor, day):
    return [
        v
        for v in slots(c, u.hospital, get(c, "doctors", doctor, u), day.isoformat())
        if v >= now()[:16]
    ]


@app.get("/api/v1/slots")
def openings(doctor: str, day: date, u=Depends(booking_user)):
    with engine.connect() as c:
        return available(c, u, doctor, day)


class Booking(BaseModel):
    patient: str
    doctor: str
    day: date
    slot: str


def status(c, u, aid, value):
    insert(c, u.hospital, "appointment_status_history", appointment=aid, status=value)
    if value == "Confirmed":
        emit(c, u.hospital, "appointment.created", aid)
    if value in ["Confirmed", "Completed", "Cancelled", "No Show", "Rescheduled"]:
        emit(
            c,
            u.hospital,
            "appointment." + value.lower().replace(" ", "_"),
            aid,
            aid + now() if value == "Rescheduled" else aid,
        )
    return audit(c, u, value, aid)


@app.post("/api/v1/appointments", status_code=201)
def book(data: Booking, u=Depends(booking_user)):
    check(u.role != roles[3] or u.doctor == data.doctor, "Assigned doctor only", 403)
    with transaction() as c:
        check(not get(c, "patients", data.patient, u).archived, "Patient archived")
        check(
            data.slot in available(c, u, data.doctor, data.day), "Slot unavailable", 409
        )
        aid = insert(
            c,
            u.hospital,
            "appointments",
            patient=data.patient,
            doctor=data.doctor,
            slot=data.slot,
            status="Confirmed",
        )
        return status(c, u, aid, "Confirmed")


@app.post("/api/v1/appointments/{aid}/{action}")
def change(aid: str, action: str, u=Depends(reception)):
    check(action in ("cancel", "check-in", "no-show"))
    value = "Cancelled" if action == "cancel" else "Waiting"
    with transaction() as c:
        row = get(c, "appointments", aid, u)
        if action == "no-show":
            check(row.slot <= now()[:16])
            value = "No Show"
        if action == "check-in":
            check(
                row.slot[:10] == now()[:10],
                "Check-in is available on the appointment date",
            )
        a = T["appointments"]
        result = c.execute(
            a.update()
            .where(a.c.id == aid, a.c.hospital == u.hospital, a.c.status == "Confirmed")
            .values(status=value)
        )
        check(result.rowcount == 1, "Appointment already processed", 409)
        if action == "check-in":
            q = T["queue_tokens"].c
            number = (
                c.scalar(s.select(s.func.max(q.number)).where(q.hospital == u.hospital))
                or 0
            ) + 1
            insert(
                c,
                u.hospital,
                "queue_tokens",
                appointment=aid,
                number=number,
                status=value,
                priority=0,
                start="",
                end="",
            )
        return status(c, u, aid, value)


@app.post("/api/v1/visits/{aid}/reschedule")
def reschedule(aid: str, data: Booking, u=Depends(reception)):
    with transaction() as c:
        a = get(c, "appointments", aid, u)
        check(
            a.status == "Confirmed"
            and a.patient == data.patient
            and data.slot in available(c, u, data.doctor, data.day),
            "Cannot reschedule",
            409,
        )
        c.execute(
            T["appointments"]
            .update()
            .where(T["appointments"].c.id == aid)
            .values(doctor=data.doctor, slot=data.slot)
        )
        return status(c, u, aid, "Rescheduled")


from .operations import install

install(app, transaction, audit, status)
