"""Repeatable audit with untouched test dates. Does not modify deployed artifacts."""

from pathlib import Path
import sys, os, json

root = Path(__file__).resolve().parents[1]
os.chdir(root / "backend")
sys.path.insert(0, str(root / "backend"))
from app import db

if not db.demo:
    raise RuntimeError("Use a synthetic database")
import pandas as pd
from sklearn.dummy import DummyRegressor, DummyClassifier
from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.ensemble import (
    RandomForestClassifier,
    RandomForestRegressor,
    GradientBoostingRegressor,
)
from evaluation.score import evaluate
from preprocessing.features import visits, series, windows

with db.engine.connect() as c:
    h = c.scalar(db.T["hospitals"].select())

    def read(k):
        return pd.read_sql(db.T[k].select().where(db.T[k].c.hospital == h), c)

    a = visits(read("appointments"), read("queue_tokens"), read("doctors"))
    stock = read("stock_transactions")
    admissions = read("admissions")
    beds = read("beds")
# Use the original seed's observation cutoff, independent of the machine clock.
today = pd.Timestamp(os.getenv("REVIEW_AS_OF", db.now()[:10]))
a["day"] = a.slot.dt.normalize()
a = a[a.day < today]
reports = {}


def compare(key, f, cols, target, gap=0, classification=False):
    dates = sorted(f.day.unique())
    v, t = dates[int(0.65 * len(dates))], dates[int(0.85 * len(dates))]
    train = f.day < v - pd.Timedelta(days=gap)
    validate = (f.day >= v) & (f.day < t - pd.Timedelta(days=gap))
    test = f.day >= t

    def encode(mask):
        return pd.get_dummies(f.loc[mask, cols].fillna(0), dtype=float)

    X = encode(train)
    y = f[target]
    candidates = (
        {
            "prior": DummyClassifier(strategy="prior"),
            "logistic": LogisticRegression(max_iter=500),
            "forest": RandomForestClassifier(
                n_estimators=40, min_samples_leaf=15, random_state=42
            ),
        }
        if classification
        else {
            "median": DummyRegressor(strategy="median"),
            "forest": RandomForestRegressor(
                n_estimators=20, max_depth=7, random_state=42
            ),
            "boost": GradientBoostingRegressor(n_estimators=30, random_state=42),
        }
    )
    if not classification and not gap:
        candidates["linear"] = LinearRegression()
    scores = {}
    for name, m in candidates.items():
        m.fit(X, y[train])

        def score(mask):
            frame = encode(mask).reindex(columns=X.columns, fill_value=0)
            p = (
                m.predict_proba(frame)[:, 1]
                if classification
                else m.predict(frame).clip(min=0)
            )
            return evaluate(y[mask], p, classification)

        scores[name] = [score(mask) for mask in (train, validate, test)]
    if gap:
        base = f.occupied if key.startswith("occupancy") else f.roll30 * gap
        scores["persistence" if key.startswith("occupancy") else "rolling"] = [
            evaluate(y[mask], base[mask], False) for mask in (train, validate, test)
        ]
    best = max(
        scores,
        key=lambda k: scores[k][1]["auc"] if classification else -scores[k][1]["mae"],
    )
    reports[key] = dict(
        validation_start=str(v)[:10],
        test_start=str(t)[:10],
        test_rows=int(test.sum()),
        winner=best,
        scores_train_validation_test=scores,
    )
    print(key, best, scores[best][2], flush=True)


compare(
    "waiting",
    a.dropna(subset=["wait"]),
    ["department", "line", "available", "average", "hour", "weekday", "arrivals"],
    "wait",
)
risk = a[a.status.isin(["Completed", "No Show"])]
compare(
    "attendance",
    risk,
    ["hour", "weekday", "prior", "missed", "department"],
    "miss",
    classification=True,
)
inventory, wards = series(stock, admissions, beds, today)
for n in (7, 30):
    f = windows(inventory, "demand", n).dropna()
    compare(
        "demand" + str(n),
        f[f.day.dt.day_of_year % 3 == 0],
        ["stock", "demand", "weekday", "month", "roll7", "roll30", "roll60"],
        "future",
        n,
    )
    f = windows(wards, "incoming", n)
    f["future"] = f.groupby("key").occupied.shift(-n)
    compare(
        "occupancy" + str(n),
        f.dropna(),
        [
            "occupied",
            "incoming",
            "out",
            "weekday",
            "month",
            "roll7",
            "roll30",
            "roll60",
        ],
        "future",
        n,
    )
(root / "ml/evaluation/review.json").write_text(
    json.dumps(
        dict(as_of=str(today)[:10], miss_rate=float(risk.miss.mean()), tasks=reports),
        indent=2,
    )
)
