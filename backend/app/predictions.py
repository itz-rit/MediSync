from pathlib import Path
from functools import lru_cache
from datetime import datetime, timedelta
import json
from pydantic import BaseModel, UUID4
from fastapi import APIRouter, Depends
from . import db
from .controls import admin
from .access import auth, get, check
from .db import T, s, now, insert, roles
from .automation import emit

router = APIRouter(prefix="/api/v1/ml")
folder = Path(__file__).resolve().parents[2] / "ml" / "artifacts"


@lru_cache(maxsize=1)
def load(path):
    import joblib

    return joblib.load(path)


demo_models = {}

def bundle(h):
    if db.portfolio:
        return {}
    if not db.demo:
        return {}
    try:
        path = folder / Path((folder / "current.txt").read_text().strip()).name
        if not path.is_file():
            return {}
        value = load(path)
        return value if value["hospital"] == h else {}
    except (OSError, EOFError, ValueError, ImportError, KeyError):
        return {}


class Request(BaseModel):
    appointment: UUID4


def predict(c, u, id, kind):
    h = u.hospital
    a = get(c, "appointments", id, u)
    d = get(c, "doctors", a.doctor, u)
    dt = datetime.fromisoformat(a.slot)
    x = {"hour": dt.hour, "weekday": dt.weekday(), "department_" + d.department: 1}
    data = bundle(h)
    model, columns = data.get("models", {}).get(kind, (None, []))
    ap, q, docs = T["appointments"], T["queue_tokens"], T["doctors"]
    clock = datetime.fromisoformat(now())
    if kind == "waiting":
        stmt = (
            s.select(
                q.c.status,
                q.c.created,
                q.c.start,
                q.c.end,
                q.c.number,
                ap.c.id,
                ap.c.doctor,
            )
            .select_from(q.join(ap).join(docs, docs.c.id == ap.c.doctor))
            .where(
                ap.c.hospital == h,
                docs.c.department == d.department,
                ap.c.slot.startswith(a.slot[:10]),
            )
        )
        line = c.execute(stmt.order_by(q.c.number)).all()
        current = next((r.number for r in line if r.id == id), 10**10)
        ahead = [
            r
            for r in line
            if r.number < current and r.status in ("Waiting", "Called", "Consulting")
        ]
        durations = [
            (
                datetime.fromisoformat(r.end) - datetime.fromisoformat(r.start)
            ).total_seconds()
            / 60
            for r in line
            if r.start and r.end
        ]
        x.update(
            line=len(ahead),
            available=c.scalar(
                s.select(s.func.count())
                .select_from(docs)
                .where(docs.c.department == d.department)
            ),
            average=sum(durations[-30:]) / len(durations[-30:]) if durations else 17,
            arrivals=sum(
                clock - timedelta(hours=1) <= datetime.fromisoformat(r.created) <= clock
                for r in line
            ),
        )
        fallback = 15 * sum(r.doctor == d.id for r in ahead)
    else:
        prior = c.scalars(
            s.select(ap.c.status).where(
                ap.c.patient == a.patient,
                ap.c.slot < min(now(), a.slot),
                ap.c.status.in_(["Completed", "No Show", "Cancelled"]),
            )
        ).all()
        x.update(
            lead=max(
                0, (dt - datetime.fromisoformat(a.created)).total_seconds() / 3600
            ),
            prior=len(prior),
            missed=prior.count("No Show"),
            reminded=0,
        )
        fallback = (x["missed"] + 1) / (len(prior) + 8)
    result = fallback
    if model is not None:
        import pandas as pd

        frame = pd.DataFrame([{k: x.get(k, 0) for k in columns}])
        result = float(
            model.predict(frame)[0]
            if kind == "waiting"
            else model.predict_proba(frame)[0, 1]
        )
    if db.portfolio:
        groups, average = demo_models[kind]
        result = groups.get((d.department, dt.hour // 4), average)
        data = {"version":"Demo grouped mean v1"}
    out = dict(
        appointment=id,
        department=d.department,
        timestamp=now(),
        version=data.get("version", "Deterministic fallback"),
        available=bool(data),
        method="Grouped mean" if db.portfolio else type(model).__name__ if model is not None else "Baseline",
    )
    if kind == "waiting":
        out["minutes"] = max(0, round(result))
    else:
        out.update(
            probability=round(result, 4),
            risk="High" if result >= 0.65 else "Medium" if result >= 0.35 else "Low",
        )
        if result >= 0.65 and a.status == "Confirmed" and a.slot >= now()[:16]:
            emit(c, h, "appointment.reminder", id, id + now()[:10])
    insert(c, h, "ml_predictions", name=kind, prediction=json.dumps(out))
    return out


@router.post("/waiting-time")
def waiting(req: Request, u=Depends(auth)):
    check(u.role in roles[:4], "Access denied", 403)
    with db.engine.begin() as c:
        return predict(c, u, str(req.appointment), "waiting")


@router.post("/no-show")
def risk(req: Request, u=Depends(auth)):
    check(u.role in roles[:3], "Access denied", 403)
    with db.engine.begin() as c:
        return predict(c, u, str(req.appointment), "no-show")


@router.get("/metrics")
def metrics(u=Depends(admin)):
    with db.engine.connect() as c:
        m, p = T["ml_models"].c, T["ml_predictions"].c
        raw = c.scalar(
            s.select(m.metrics)
            .where(m.hospital == u.hospital)
            .order_by(m.created.desc())
        )
        return {
            **json.loads(raw or "{}"),
            "available": bool(demo_models or bundle(u.hospital)),
            "history": [
                json.loads(v)
                for v in c.scalars(
                    s.select(p.prediction)
                    .where(p.hospital == u.hospital)
                    .order_by(p.created.desc())
                    .limit(40)
                )
            ],
        }


def forecast(c, h, inventory):
    data = bundle(h)
    outputs = data.get("forecasts", {})
    rows = []
    m, b, w, t = T["medicines"], T["beds"], T["wards"], T["stock_transactions"]
    today = datetime.fromisoformat(now()).date()
    if inventory:
        used = dict(
            c.execute(
                s.select(t.c.medicine, -s.func.sum(t.c.delta))
                .where(
                    t.c.hospital == h,
                    t.c.delta < 0,
                    t.c.created >= str(today - timedelta(days=30)),
                )
                .group_by(t.c.medicine)
            ).all()
        )
        for r in c.execute(m.select().where(m.c.hospital == h)).mappings():

            def demand(n):
                return round(
                    outputs.get("demand" + str(n), {}).get(
                        r.id, used.get(r.id, 0) * n / 30
                    ),
                    2,
                )

            daily = demand(30) / 30
            rows.append(
                dict(
                    name=r.name,
                    batch=r.batch,
                    stock=r.quantity,
                    week=demand(7),
                    month=demand(30),
                    stockout=str(today + timedelta(days=int(r.quantity / daily)))
                    if daily and r.quantity / daily < 30000
                    else "Unknown",
                    reorder=max(0, round(demand(30) + r.threshold - r.quantity)),
                    shortage=demand(7) > r.quantity,
                    asOf=data.get("version", "Rolling baseline"),
                )
            )
    else:
        for ward in c.execute(w.select().where(w.c.hospital == h)).mappings():
            states = c.scalars(s.select(b.c.status).where(b.c.ward == ward.id)).all()
            for n in [7, 30]:
                incoming, out = [
                    round(outputs.get(k + str(n), {}).get(ward.id, 0), 2)
                    for k in ("incoming", "out")
                ]
                occupied = max(0, round(states.count("Occupied") + incoming - out))
                capacity = len(states) - states.count("Maintenance")
                rows.append(
                    dict(
                        ward=ward.name,
                        days=n,
                        admissions=incoming,
                        discharges=out,
                        occupied=occupied,
                        capacity=capacity,
                        available=max(0, capacity - occupied),
                        shortage=max(0, occupied - capacity),
                        asOf=data.get("version", "Flat baseline"),
                    )
                )
    return rows


@router.get("/medicine-demand")
def medicines(u=Depends(auth)):
    check(u.role in roles[:2] + [roles[5]], "Access denied", 403)
    with db.engine.connect() as c:
        return forecast(c, u.hospital, True)


@router.get("/bed-occupancy")
def beds(u=Depends(auth)):
    check(u.role in roles[:3] + [roles[4]], "Access denied", 403)
    with db.engine.connect() as c:
        return forecast(c, u.hospital, False)
