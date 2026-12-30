"""One disposable synthetic hospital per bearer token, on a single API worker."""

import secrets
import shutil
import tempfile
import time
from contextvars import ContextVar
from pathlib import Path
from threading import Lock

import httpx
from fastapi import HTTPException
from fastapi.responses import JSONResponse
from starlette.middleware.gzip import GZipMiddleware

from . import db

root = tempfile.TemporaryDirectory(prefix="medisync-")
base = Path(root.name) / "hospital.db"
current = ContextVar("visitor")
sessions = {}
lock = Lock()
lifetime = 1800


def prices():
    """Only bounded integer department fees may enter the local generator."""
    import re

    url = db.env("DEMO_CATALOG_URL", "")
    key = db.env("DEMO_CATALOG_KEY", "")
    if not re.fullmatch(r"https://[a-z0-9]+\.supabase\.co", url) or not key.startswith(
        "sb_publishable_"
    ):
        return {}
    try:
        res = httpx.get(
            url + "/rest/v1/demo_fees?select=department,paise&limit=10",
            headers={"apikey": key},
            timeout=4,
            trust_env=False,
        )
        res.raise_for_status()
        return {
            r["department"]: r["paise"]
            for r in res.json()
            if type(r["department"]) is int
            and type(r["paise"]) is int
            and 0 <= r["department"] < 10
            and 10000 <= r["paise"] <= 500000
        }
    except (httpx.HTTPError, ValueError, TypeError, KeyError):
        return {}


def database(path):
    engine = db.s.create_engine(
        "sqlite:///" + path.as_posix(),
        poolclass=db.s.pool.NullPool,
        hide_parameters=True,
    )
    db.s.event.listen(engine, "connect", db.config)
    return engine


class Router:
    def connect(self):
        return current.get().connect()

    def begin(self):
        return current.get().begin()


def cleanup(now):
    for key, item in list(sessions.items()):
        if item["expires"] <= now and not item["active"]:
            item["engine"].dispose()
            item["path"].unlink(missing_ok=True)
            del sessions[key]


def examples(c, hospital):
    from datetime import date, timedelta

    from .automation import emit
    from .reports import daily

    def add(table, **fields):
        return db.insert(c, hospital, table, **fields)

    p = db.T["profiles"].c
    doctor = c.scalar(db.s.select(p.doctor).where(p.role == db.roles[3]))
    patient = c.scalar(db.s.select(p.patient).where(p.role == db.roles[6]))
    today = db.now()[:10]
    tomorrow = str(date.fromisoformat(today) + timedelta(days=1))
    for day, clock, state in [
        (today, "09:15", "Waiting"),
        (tomorrow, "10:00", "Confirmed"),
        (tomorrow, "11:00", "Cancelled"),
    ]:
        visit = add(
            "appointments",
            doctor=doctor,
            patient=patient,
            slot=day + "T" + clock,
            status=state,
        )
        if state == "Waiting":
            add(
                "queue_tokens",
                appointment=visit,
                number=5061,
                priority=0,
                status=state,
                start="",
                end="",
            )
        else:
            emit(c, hospital, "appointment." + state.lower(), visit)
            if state == "Confirmed":
                emit(c, hospital, "appointment.reminder", visit)
    meds = db.T["medicines"].c
    add(
        "prescriptions",
        doctor=doctor,
        patient=patient,
        status="Issued",
        medicine=c.scalar(db.s.select(meds.id).where(meds.quantity > 30)),
        dosage="Example",
        frequency="Demo",
        duration="Demo",
        instructions="Fictional sample only",
    )
    emit(
        c,
        hospital,
        "inventory.low_stock",
        c.scalar(db.s.select(meds.id).where(meds.quantity <= meds.threshold)),
    )
    emit(
        c,
        hospital,
        "admin.notice",
        add(
            "notifications",
            patient=None,
            message="Demo shift handover is ready for review.",
        ),
    )
    daily(c, hospital, today)


def previews(c, hospital):
    import json

    from .mail_bridge import KINDS, details

    table = db.T["automation_events"]
    result = []
    for event in c.execute(
        table.select()
        .where(table.c.hospital == hospital, table.c.name.in_(KINDS))
        .limit(6)
    ):
        context = details(c, event, json.loads(event.payload)["record"])
        if context:
            result.append({"event": event.name, "fields": context[1]})
    return result


def install(app):
    from pydantic import BaseModel

    from seed import seed

    from .controls import limit
    from .sessions import accounts, key

    template = database(base)
    db.meta.create_all(template)
    with template.begin() as c:
        seed(c, prices())
        from . import predictions
        from .demo_model import train

        predictions.demo_models, metrics = train(c)
        import json

        hospital = c.scalar(db.s.select(db.T["hospitals"].c.id))
        examples(c, hospital)
        db.insert(
            c,
            hospital,
            "ml_models",
            name="Grouped mean",
            metrics=json.dumps(
                {
                    "version": "Synthetic history / chronological 80:20 split",
                    "metrics": metrics,
                }
            ),
        )
    db.engine = Router()
    # access was imported by sessions before the router was installed.
    from . import access

    access.engine = db.engine
    app.add_middleware(GZipMiddleware, minimum_size=1500, compresslevel=4)

    class Entry(BaseModel):
        role: str

    @app.post("/api/v1/demo")
    def enter(body: Entry):
        if body.role not in accounts:
            raise HTTPException(422, "Choose a demo role")
        limit("portfolio-login", 45)
        token = secrets.token_urlsafe(32)
        digest = key(token)
        with lock:
            cleanup(time.time())
            if len(sessions) >= 24:
                raise HTTPException(503, "All demo spaces are busy. Try again shortly.")
            path = base.with_name(digest + ".db")
            shutil.copyfile(base, path)
            engine = database(path)
            expires = int(time.time()) + lifetime
            with engine.begin() as c:
                p = db.T["profiles"]
                profile = c.execute(
                    p.select().where(p.c.role == db.roles[accounts.index(body.role)])
                ).one()
                db.insert(
                    c,
                    profile.hospital,
                    "sessions",
                    profile=profile.id,
                    token=digest,
                    expires=expires,
                )
            sessions[digest] = {
                "path": path,
                "engine": engine,
                "expires": expires,
                "active": 0,
                "writes": 0,
            }
        return {"token": token}

    @app.middleware("http")
    async def isolate(request, call_next):
        route = request.url.path
        if route in {"/api/v1/health", "/api/v1/demo"}:
            with lock:
                cleanup(time.time())
            marker = current.set(template)
            try:
                return await call_next(request)
            finally:
                current.reset(marker)
        digest = key(request.headers.get("authorization", "").removeprefix("Bearer "))
        with lock:
            cleanup(time.time())
            item = sessions.get(digest)
            if not item or item["expires"] <= time.time():
                return JSONResponse({"detail": "Start a fresh demo session"}, 401)
            if item["active"] >= 5:
                return JSONResponse(
                    {"detail": "Please wait for your previous request"}, 429
                )
            if request.method == "POST" and route != "/api/v1/logout":
                if item["writes"] >= 120:
                    return JSONResponse(
                        {"detail": "Demo limit reached. Switch roles to reset."}, 429
                    )
                item["writes"] += 1
            item["active"] += 1
        marker = current.set(item["engine"])
        try:
            return await call_next(request)
        finally:
            current.reset(marker)
            with lock:
                item["active"] -= 1
                if route == "/api/v1/logout" and request.method == "POST":
                    item["expires"] = 0
                cleanup(time.time())
