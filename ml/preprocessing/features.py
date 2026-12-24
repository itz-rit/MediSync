import pandas as pd
import numpy as np


def visits(a, q, docs):
    a = a.merge(
        docs[["id", "department"]], left_on="doctor", right_on="id", suffixes=("", "_d")
    ).merge(
        q[["appointment", "created", "start", "end"]],
        left_on="id",
        right_on="appointment",
        how="left",
        suffixes=("", "_q"),
    )
    for k in ["slot", "created", "created_q", "start", "end"]:
        a[k] = pd.to_datetime(a[k], errors="coerce", format="mixed")
    a = a.sort_values("slot")
    a["hour"] = a.slot.dt.hour
    a["weekday"] = a.slot.dt.weekday
    a["lead"] = ((a.slot - a.created).dt.total_seconds() / 3600).clip(lower=0)
    a["prior"] = a.groupby("patient").cumcount()
    a["miss"] = a.status.eq("No Show").astype(int)
    a["missed"] = a.groupby("patient").miss.cumsum() - a.miss
    a["reminded"] = 0
    a["available"] = a.department.map(docs.department.value_counts())
    a["duration"] = (a.end - a.start).dt.total_seconds() / 60
    a["wait"] = (a.start - a.created_q).dt.total_seconds() / 60
    a["average"] = 17.0
    a["line"] = 0
    a["arrivals"] = 0
    for _, g in a.groupby("department"):
        arrivals = sorted(g.created_q.dropna())
        ends = sorted(zip(g.end.dropna(), g.loc[g.end.notna(), "duration"]))
        import bisect

        for r in g.itertuples():
            if pd.isna(r.created_q):
                continue
            i = bisect.bisect_left(arrivals, r.created_q)
            j = bisect.bisect_left(ends, (r.created_q,))
            a.at[r.Index, "line"] = max(0, i - j)
            a.at[r.Index, "arrivals"] = i - bisect.bisect_left(
                arrivals, r.created_q - pd.Timedelta(hours=1)
            )
            if j:
                a.at[r.Index, "average"] = np.mean(
                    [x[1] for x in ends[max(0, j - 30) : j]]
                )
    return a


def series(stock, admissions, beds, today):
    dates = pd.date_range(today - pd.Timedelta(days=365), today)
    frames = []
    for key, g in stock.groupby("medicine"):
        t = g.groupby(g.created.str[:10]).delta.sum()
        t.index = pd.to_datetime(t.index)
        delta = t.reindex(dates, fill_value=0)
        frames.append(
            pd.DataFrame(
                dict(
                    key=key,
                    day=dates,
                    demand=-delta.clip(upper=0),
                    stock=delta.cumsum(),
                    lead=7,
                )
            )
        )
    inventory = pd.concat(frames)
    wards = []
    for key, g in admissions.merge(
        beds[["id", "ward"]], left_on="bed", right_on="id"
    ).groupby("ward"):

        def events(col):
            t = pd.to_datetime(g[col].str[:10], errors="coerce").value_counts()
            return t.reindex(dates, fill_value=0)

        incoming, out = events("created"), events("released")
        wards.append(
            pd.DataFrame(
                dict(
                    key=key,
                    day=dates,
                    incoming=incoming,
                    out=out,
                    occupied=(incoming - out).cumsum(),
                )
            )
        )
    return inventory, pd.concat(wards)


def windows(frame, target, horizon):
    f = frame.copy()
    f["weekday"] = f.day.dt.weekday
    f["month"] = f.day.dt.month
    g = f.groupby("key")[target]
    for n in [7, 30, 60]:
        f["roll" + str(n)] = g.transform(lambda x: x.rolling(n).mean())
    f["future"] = g.transform(lambda x: x.rolling(horizon).sum().shift(-horizon))
    return f.reset_index(drop=True)
