"""Fit small, explainable regression tables once on the immutable demo sample."""

from collections import defaultdict
from datetime import datetime
from statistics import mean

from . import db


def train(c):
    a, d, q = (db.T[k] for k in ("appointments", "doctors", "queue_tokens"))
    rows = c.execute(
        db.s.select(a.c.slot, a.c.status, d.c.department, q.c.start, q.c.created)
        .select_from(a.join(d, a.c.doctor == d.c.id).outerjoin(q))
        .where(a.c.status.in_(["Completed", "No Show"]))
        .order_by(a.c.slot)
    ).all()
    metrics, models = {}, {}
    for kind in ("waiting", "no-show"):
        pairs = []
        for r in rows:
            if kind == "waiting":
                if not r.start:
                    continue
                y = (
                    datetime.fromisoformat(r.start) - datetime.fromisoformat(r.created)
                ).total_seconds() / 60
            else:
                y = int(r.status == "No Show")
            pairs.append(((r.department, int(r.slot[11:13]) // 4), y))
        split = int(len(pairs) * 0.8)
        bins = defaultdict(list)
        for features, y in pairs[:split]:
            bins[features].append(y)
        estimates = {k: mean(v) for k, v in bins.items()}
        average = mean(y for _, y in pairs[:split])
        models[kind] = estimates, average
        holdout = [(y, estimates.get(k, average)) for k, y in pairs[split:]]
        score = (
            {"MAE (minutes)": round(mean(abs(y - p) for y, p in holdout), 2)}
            if kind == "waiting"
            else {"Brier score": round(mean((y - p) ** 2 for y, p in holdout), 4)}
        )
        metrics[kind] = {
            "selected": "Grouped mean",
            "validation": len(holdout),
            "scores": {"Grouped mean": score},
            "importance": {},
            "sample": [
                {"name": str(i + 1), "actual": y, "predicted": round(p, 3)}
                for i, (y, p) in enumerate(holdout[:10])
            ],
        }
    return models, metrics
