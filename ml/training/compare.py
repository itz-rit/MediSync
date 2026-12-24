from sklearn.linear_model import LinearRegression, LogisticRegression
from sklearn.ensemble import (
    RandomForestRegressor,
    GradientBoostingRegressor,
    RandomForestClassifier,
)
import pandas as pd
import numpy as np
from evaluation.score import evaluate


def compare(frame, features, target, baseline, classification=False, gap=0):
    dates = sorted(frame.day.unique())
    split = dates[int(len(dates) * 0.8)]
    train = frame.day < split - pd.Timedelta(days=gap)
    test = frame.day >= split
    X = pd.get_dummies(frame[features].fillna(0), dtype=float)
    y = frame[target]
    models = (
        {
            "logistic": LogisticRegression(max_iter=500, class_weight="balanced"),
            "forest": RandomForestClassifier(
                n_estimators=40,
                min_samples_leaf=15,
                random_state=42,
                class_weight="balanced",
            ),
        }
        if classification
        else {
            "forest": RandomForestRegressor(
                n_estimators=20, max_depth=7, random_state=42
            ),
            "boost": GradientBoostingRegressor(n_estimators=30, random_state=42),
        }
    )
    if not gap and not classification:
        models["linear"] = LinearRegression()
    preds = {"baseline": np.array(baseline[test])}
    for k, m in models.items():
        m.fit(X[train], y[train])
        preds[k] = (
            m.predict_proba(X[test])[:, 1]
            if classification
            else np.maximum(0, m.predict(X[test]))
        )
    scores = {k: evaluate(y[test], p, classification) for k, p in preds.items()}
    best = max(
        scores, key=lambda k: scores[k]["auc"] if classification else -scores[k]["mae"]
    )
    model = models.get(best)
    importance = getattr(model, "feature_importances_", None)
    if importance is None and hasattr(model, "coef_"):
        importance = np.abs(model.coef_).flatten()
    report = dict(
        selected=best,
        validation=len(y[test]),
        cutoff=str(split)[:10],
        scores=scores,
        importance=dict(zip(X.columns, importance.tolist()))
        if importance is not None
        else {},
        sample=[
            dict(day=str(d)[:10], actual=float(v), predicted=float(p))
            for d, v, p in zip(
                frame.day[test].iloc[:50], y[test].iloc[:50], preds[best][:50]
            )
        ],
    )
    print(target, gap, best, scores[best], flush=True)
    return model, list(X.columns), report
