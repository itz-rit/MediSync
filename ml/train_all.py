from pathlib import Path
import sys, os, json

ROOT = Path(__file__).resolve().parents[1]
os.chdir(ROOT / "backend")
sys.path.insert(0, str(ROOT / "backend"))
from app import db

if not db.demo:
    raise RuntimeError("Synthetic demo only")
import pandas as pd
import joblib
from preprocessing.features import visits, series, windows
from training.compare import compare

with db.engine.connect() as c:
    h = c.scalar(db.T["hospitals"].select())

    def table(k):
        return pd.read_sql(db.T[k].select().where(db.T[k].c.hospital == h), c)

    doctors = table("doctors")
    stock = table("stock_transactions")
    beds = table("beds")
    meds = table("medicines")
    wards = table("wards")
    admissions = table("admissions")
    a = visits(table("appointments"), table("queue_tokens"), doctors)
today = pd.Timestamp(db.now()[:10])
a["day"] = a.slot.dt.normalize()
a = a[a.day < today]
version = db.now()
reports = {}
models = {}


def fit(key, frame, features, target, baseline, classification=False, gap=0):
    model, cols, report = compare(
        frame, features, target, baseline, classification, gap
    )
    reports[key] = report
    models[key] = (model, cols)
    return model, cols


wait = a.dropna(subset=["wait"])
fit(
    "waiting",
    wait,
    ["department", "line", "available", "average", "hour", "weekday", "arrivals"],
    "wait",
    wait.line * 15 / wait.available,
)
risk = a[a.status.isin(["Completed", "No Show"])]
fit(
    "no-show",
    risk,
    ["lead", "hour", "weekday", "prior", "missed", "department", "reminded"],
    "miss",
    (risk.missed + 1) / (risk.prior + 8),
    True,
)
inventory, capacity = series(stock, admissions, beds, today)
outputs = {}
for target, series_data, features in [
    ("demand", inventory, ["stock", "lead"]),
    ("incoming", capacity, ["occupied", "out"]),
    ("out", capacity, ["occupied", "incoming"]),
]:
    for n in [7, 30]:
        f = windows(series_data, target, n)
        cols = features + [target, "weekday", "month", "roll7", "roll30", "roll60"]
        train = f.dropna().copy()
        if target == "demand":
            train = train[train.day.dt.dayofyear % 3 == 0]
        key = target + str(n)
        model, columns = fit(key, train, cols, "future", train.roll30 * n, gap=n)
        future = f[f.day == today]
        outputs[key] = dict(
            zip(
                future.key,
                (
                    model.predict(future[columns]).clip(min=0)
                    if model
                    else future.roll30 * n
                ).tolist(),
            )
        )
directory = ROOT / "ml" / "artifacts"
directory.mkdir(exist_ok=True)
path = directory / (version.replace(":", "-") + ".joblib")
joblib.dump(dict(models=models, version=version, hospital=h, forecasts=outputs), path)
(directory / "current.txt").write_text(path.name)
payload = dict(synthetic=True, version=version, metrics=reports)
(ROOT / "ml" / "evaluation" / "results.json").write_text(json.dumps(payload, indent=2))
with db.engine.begin() as c:
    db.insert(c, h, "ml_models", name=version, metrics=json.dumps(payload))
    for name, report in reports.items():
        for r in report["sample"]:
            db.insert(
                c,
                h,
                "forecast_results",
                kind=name,
                category=report["selected"],
                period=r["day"],
                actual=str(r["actual"]),
                predicted=str(r["predicted"]),
            )
