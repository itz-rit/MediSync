from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from statistics import mean
from fastapi import APIRouter, Depends
from . import db
from .db import T, now
from .controls import admin, check

router = APIRouter(prefix="/api/v1/analytics")


def avg(items):
    return round(mean(items), 2) if items else None


def pct(n, d):
    return round(n * 100 / d, 2) if d else None


def summary(c, h, start, end, department):
    check(0 <= (end - start).days <= 730, "Select a period of up to two years")

    def read(key, *cols):
        t = T[key]
        return (
            c.execute(
                db.s.select(t.c.id, *[t.c[col] for col in cols]).where(
                    t.c.hospital == h
                )
            )
            .mappings()
            .all()
        )

    def period(v):
        return str(start) <= v[:10] <= str(end)

    def delta(a, b):
        return (
            datetime.fromisoformat(a) - datetime.fromisoformat(b)
        ).total_seconds() / 60

    deps = {
        r.id: r.name
        for r in read("departments", "name")
        if not department or r.id == department
    }
    check(deps or not department, "Department unavailable", 404)
    docs = {
        r.id: r
        for r in read("doctors", "department", "name", "opening", "closing", "weekdays")
        if r.department in deps
    }
    visits = [
        a
        for a in read("appointments", "doctor", "slot", "status")
        if period(a.slot) and a.doctor in docs
    ]
    queue = {
        r.appointment: r
        for r in read("queue_tokens", "appointment", "created", "start", "end")
    }

    def performance(items):
        status = Counter(a.status for a in items)
        started = [queue[a.id] for a in items if a.id in queue and queue[a.id].start]
        return dict(
            bookings=len(items),
            visits=sum(a.id in queue or a.status == "Completed" for a in items),
            completion_pct=pct(status["Completed"], len(items)),
            cancellation_pct=pct(status["Cancelled"], len(items)),
            no_show_pct=pct(status["No Show"], len(items)),
            wait_minutes=avg([delta(t.start, t.created) for t in started]),
            consultation_minutes=avg([delta(t.end, t.start) for t in started if t.end]),
        )

    days = [str(start + timedelta(days=i)) for i in range((end - start).days + 1)]
    daily = defaultdict(list)
    by_doc = defaultdict(list)
    by_dep = defaultdict(list)
    hours = Counter()
    for a in visits:
        daily[a.slot[:10]].append(a)
        by_doc[a.doctor].append(a)
        by_dep[docs[a.doctor].department].append(a)
        if a.id in queue:
            hours[queue[a.id].created[11:13]] += 1
    bills = {
        r.id: r
        for r in read("invoices", "department", "amount", "paid", "created")
        if r.department in deps
    }
    issued = [r for r in bills.values() if period(r.created)]
    paid = sum(r.paid for r in issued)
    total = sum(r.amount for r in issued)
    daily_rev, dep_rev, monthly = Counter(), Counter(), Counter()
    for r in read("payments", "invoice", "amount", "created"):
        if r.invoice in bills and period(r.created):
            daily_rev[r.created[:10]] += r.amount
            monthly[r.created[:7]] += r.amount
            dep_rev[bills[r.invoice].department] += r.amount
    admissions = read("admissions", "created", "released")
    beds = read("beds", "status")
    meds = read("medicines", "name", "quantity", "threshold", "expiry")
    stock = Counter()
    opening = closing = 0
    for t in read("stock_transactions", "delta", "medicine", "created"):
        if t.created[:10] < str(start):
            opening += t.delta
        if t.created[:10] <= str(end):
            closing += t.delta
        if t.delta < 0 and period(t.created):
            stock[t.medicine] -= t.delta
    k = performance(visits)
    k.update(
        revenue_INR=sum(daily_rev.values()) / 100,
        outstanding_INR=(total - paid) / 100,
        collection_pct=pct(paid, total),
        occupancy_now_pct=pct(sum(b.status == "Occupied" for b in beds), len(beds)),
        stay_days=avg(
            [
                delta(a.released, a.created) / 1440
                for a in admissions
                if a.released and period(a.released)
            ]
        ),
        stockout_now_pct=pct(sum(m.quantity == 0 for m in meds), len(meds)),
    )
    k["inventory_turnover_units"] = (
        round(2 * sum(stock.values()) / (opening + closing), 3)
        if opening + closing > 0
        else None
    )
    units = sum(m.quantity for m in meds)
    k["consumption_to_current_stock"] = (
        round(sum(stock.values()) / units, 3) if units else None
    )
    doc_rows = []
    from .operations import options
    from .controls import hours as overrides

    leaves = {(r.doctor, r.day) for r in read("doctor_leaves", "doctor", "day")}
    for id, d in docs.items():
        shifts = overrides(options(c, h, id).get("overrides", ""))
        capacity = 0
        for day in days:
            w = str(date.fromisoformat(day).weekday())
            if w in d.weekdays and (id, day) not in leaves:
                a, b = map(int, shifts.get(w, f"{d.opening}-{d.closing}").split("-"))
                capacity += (b - a) * 2
        items = by_doc[id]
        doc_rows.append(
            dict(
                name=d.name,
                bookings=len(items),
                utilisation_pct=pct(
                    sum(a.status != "Cancelled" for a in items), capacity
                ),
            )
        )
    tables = {
        "Visits": [dict(day=d, **performance(daily[d])) for d in days],
        "Departments": [
            dict(name=name, **performance(by_dep[id]), revenue_INR=dep_rev[id] / 100)
            for id, name in deps.items()
        ],
        "Doctors": doc_rows,
        "Statuses": [
            dict(name=k, count=v) for k, v in Counter(a.status for a in visits).items()
        ],
        "Arrivals": [dict(name=k, count=v) for k, v in sorted(hours.items())],
        "Revenue": [dict(day=d, INR=daily_rev[d] / 100) for d in days],
        "Monthly": [dict(day=k, INR=v / 100) for k, v in sorted(monthly.items())],
        "Occupancy": [
            dict(
                day=d,
                occupied=sum(
                    a.created[:10] <= d and (not a.released or a.released[:10] > d)
                    for a in admissions
                ),
                capacity=len(beds),
            )
            for d in days
            if d <= now()[:10]
        ],
        "Inventory": [
            dict(
                name=m.name,
                consumption=stock[m.id],
                stock=m.quantity,
                expiry=m.expiry,
                threshold=m.threshold,
            )
            for m in meds
        ],
    }
    return dict(kpis=k, tables=tables)


def endpoint(keys):
    def read(
        start: date | None = None,
        end: date | None = None,
        department: str = "",
        u=Depends(admin),
    ):
        end = end or date.fromisoformat(now()[:10])
        with db.engine.connect() as c:
            result = summary(
                c, u.hospital, start or end.replace(day=1), end, department
            )
        if keys:
            result["tables"] = {k: result["tables"][k] for k in keys}
        return result

    return read


for name, keys in {
    "overview": [],
    "appointments": ["Visits", "Statuses", "Arrivals"],
    "departments": ["Departments", "Doctors"],
    "revenue": ["Revenue", "Monthly", "Departments"],
    "occupancy": ["Occupancy"],
    "inventory": ["Inventory"],
}.items():
    router.add_api_route("/" + name, endpoint(keys), methods=["GET"], name=name)
