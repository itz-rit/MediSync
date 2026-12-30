import json, re, logging
from datetime import date, timedelta
from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from . import db
from .controls import admin, limit
from .db import env, now, insert
from .predictions import forecast

router = APIRouter(prefix="/api/v1/ai")

BRIEFINGS = {"summary", "weekly", "revenue", "inventory", "appointments", "occupancy"}
AGGREGATES = frozenset(
    "bookings visits completion_pct cancellation_pct no_show_pct wait_minutes "
    "consultation_minutes revenue_INR outstanding_INR collection_pct occupancy_now_pct "
    "stay_days stockout_now_pct inventory_turnover_units consumption_to_current_stock "
    "previous_week_same_days_INR previous_week_bookings previous_week_visits "
    "projected_demand_7d_units projected_shortage_batches occupied_beds total_beds".split()
)


class Chat(BaseModel):
    question: str = Field(min_length=2, max_length=300)


def arrange(topic, kpis):
    # Fail closed if future analytics add text, identifiers or unreviewed metrics.
    if topic not in BRIEFINGS or any(
        name not in AGGREGATES or (value is not None and type(value) not in (int, float))
        for name, value in kpis.items()
    ):
        return list(kpis), "Local fallback"
    key, model = env("GEMINI_API_KEY"), env("GEMINI_MODEL", "")
    if (
        env("GEMINI_ENABLED", "false").lower() != "true"
        or not key
        or not re.fullmatch("[a-zA-Z0-9._-]+", model)
    ):
        return list(kpis), "Local"
    if db.portfolio:
        from fastapi import HTTPException
        try:
            limit("portfolio-gemini", 3)
            limit("portfolio-gemini-day", 30, 86400)
        except HTTPException:
            return list(kpis), "Local fallback"
    try:
        prompt = (
            "Prioritize relevant hospital KPI keys for a "
            + topic
            + " briefing. Return a JSON array of up to six exact keys from this object. "
            + json.dumps(kpis, allow_nan=False)
        )
        from google import genai
        from google.genai import types

        options = types.HttpOptions(
            timeout=10000, retry_options=types.HttpRetryOptions(attempts=1)
        )
        with genai.Client(api_key=key, vertexai=False, http_options=options) as client:
            res = client.models.generate_content(
                model=model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    response_mime_type="application/json",
                    response_json_schema={
                        "type": "array",
                        "items": {"type": "string", "enum": list(kpis)},
                        "minItems": 1,
                        "maxItems": 6,
                    },
                    temperature=0,
                    max_output_tokens=512,
                ),
            )
        keys = json.loads(res.text or "[]")
        if (
            isinstance(keys, list)
            and 1 <= len(keys) <= 6
            and all(isinstance(k, str) and k in kpis for k in keys)
        ):
            return list(dict.fromkeys(keys + list(kpis))), "Gemini ordering"
        logging.getLogger(__name__).warning("Gemini returned an invalid KPI ranking")
    except Exception as exc:
        logging.getLogger(__name__).warning(
            "Gemini unavailable (%s)", type(exc).__name__
        )
    return list(kpis), "Local fallback"


def briefing(c, h, topic):
    from .analytics import summary

    end = date.fromisoformat(now()[:10])
    compare = topic in ("weekly", "revenue", "appointments")
    start = end - timedelta(days=end.weekday()) if compare else end
    current = summary(c, h, start, end, "")
    k = current["kpis"]
    notes = []
    if compare:
        prior = summary(c, h, start - timedelta(days=7), end - timedelta(days=7), "")
        k["previous_week_same_days_INR"] = prior["kpis"]["revenue_INR"]
        if topic in ("appointments", "weekly"):
            for metric in ("bookings", "visits"):
                previous = prior["kpis"][metric]
                k["previous_week_" + metric] = previous
                notes.append(
                    f"{metric.capitalize()} changed by {k[metric] - previous:+d} "
                    "compared with the same days last week."
                )
        if topic in ("revenue", "weekly"):
            delta = k["revenue_INR"] - k["previous_week_same_days_INR"]
            notes.append(
                f"Revenue changed by INR {delta:+.2f} versus the same days last week."
            )
    if topic == "occupancy":
        beds = db.T["beds"].c
        states = list(c.scalars(db.s.select(beds.status).where(beds.hospital == h)))
        k.update(occupied_beds=states.count("Occupied"), total_beds=len(states))
        notes.append(f"{k['occupied_beds']} of {len(states)} beds are occupied.")
    if topic in ("inventory", "summary", "weekly"):
        demand = forecast(c, h, True)
        low = [r["name"] for r in demand if r["shortage"]]
        if topic == "inventory":
            # PostgreSQL SUM(bigint) yields Decimal. Normalize just this
            # aggregate before applying the strict JSON number allowlist.
            k["projected_demand_7d_units"] = round(sum(float(r["week"]) for r in demand), 2)
            k["projected_shortage_batches"] = len(low)
        notes.append(
            "Review seven-day projected shortages for " + ", ".join(low[:10])
            if low
            else "No seven-day shortages flagged by the inventory estimate."
        )
    for field in ("wait_minutes", "cancellation_pct"):
        rows = [r for r in current["tables"]["Departments"] if r[field] is not None]
        if rows:
            top = max(rows, key=lambda r: r[field])
            notes.append(
                "Highest "
                + field.replace("_", " ")
                + " · "
                + top["name"]
                + " · "
                + str(top[field])
            )
    return dict(
        period=str(start) + " through " + str(end),
        kpis=k,
        notes=notes,
        sources=[
            "appointments",
            "queue_tokens",
            "payments",
            "invoices",
            "beds",
            "admissions",
            "medicines",
            "stock_transactions",
        ],
    )


@router.get("/insights")
def insights(u=Depends(admin)):
    with db.engine.connect() as c:
        r = briefing(c, u.hospital, "summary")
        return dict(
            kpis=r["kpis"],
            tables={"Operational insights": [{"review": n} for n in r["notes"]]},
        )


@router.post("/chat")
def chat(data: Chat, u=Depends(admin)):
    limit(("chat", u.id), 12)
    q = data.question.lower()
    topic = next(
        (
            key
            for key, terms in [
                ("revenue", ["revenue", "income"]),
                ("inventory", ["stock", "medicine", "inventory", "pharmacy", "demand"]),
                ("appointments", ["appointment", "booking trend"]),
                ("occupancy", ["occupancy", "bed"]),
                ("weekly", ["week"]),
                (
                    "summary",
                    [
                        "visit",
                        "wait",
                        "cancellation",
                        "operations",
                        "summary",
                        "operational",
                        "kpi",
                    ],
                ),
            ]
            if any(term in q for term in terms)
        ),
        None,
    )
    if not topic or re.search("treat|prescri|symptom|diagnos|dosage|advice", q):
        return dict(
            answer="I can report visits, queues, occupancy, stock and revenue only.",
            source="Local",
            sources=[],
            kpis={},
        )
    with db.engine.connect() as c:
        r = briefing(c, u.hospital, topic)
    keys, source = arrange(topic, r["kpis"])
    with db.engine.begin() as c:
        insert(c, u.hospital, "conversations", actor=u.id, topic=topic, source=source)
    return dict(
        **r,
        source=source,
        answer=" · ".join(
            [
                k.replace("_", " ")
                + " "
                + str(r["kpis"][k] if r["kpis"][k] is not None else "unavailable")
                for k in keys
            ]
            + r["notes"]
        ),
    )
