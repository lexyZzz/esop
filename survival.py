"""Offline training. Run python survival.py history.csv 2026-03-31 model.json."""

import csv
import json
import math
import random
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.model_selection import StratifiedGroupKFold
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sksurv.ensemble import RandomSurvivalForest
from sksurv.linear_model import CoxPHSurvivalAnalysis
from sksurv.metrics import concordance_index_censored
from sksurv.nonparametric import kaplan_meier_estimator
from sksurv.util import Surv

from engine import shift


def sample(path):
    r = random.Random(78)
    with open(path, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "employee",
                "grant",
                "start",
                "vest",
                "cliff",
                "tenure",
                "grade",
                "department",
                "units",
                "salary",
                "spot",
                "strike",
                "prior",
                "forfeited",
            ]
        )
        for i in range(360):
            tenure = r.randrange(60)
            grade = r.choice(["L1", "L2", "L3"])
            dep = r.choice(["Product", "Sales", "Engineering"])
            start = shift(date(2026, 3, 31), -r.randint(9, 72))
            exit_month = math.ceil(
                r.expovariate(
                    0.005
                    + 0.012 * (tenure < 14)
                    + 0.007 * (grade == "L1")
                    + 0.006 * (dep == "Sales")
                )
            )
            w.writerow(
                [
                    i,
                    i,
                    start,
                    48,
                    12,
                    tenure,
                    grade,
                    dep,
                    r.randrange(500, 8000),
                    r.randrange(600000, 3000000),
                    400,
                    r.randrange(200, 500),
                    r.randrange(4),
                    shift(start, exit_month) if exit_month < 48 else "",
                ]
            )


def assemble(path, cutoff):
    df = pd.read_csv(path, dtype={"grade": str, "department": str})
    if len(df) < 100 or df.duplicated(["employee", "grant"]).any():
        raise ValueError("Need at least 100 unique employee-grant observations.")
    if (
        df.drop(columns=["forfeited"]).isna().any().any()
        or (df[["salary", "units", "strike", "spot", "vest"]] <= 0).any().any()
    ):
        raise ValueError("Missing or non-positive data.")
    events = []
    times = []
    for row in df.itertuples():
        start = date.fromisoformat(row.start)
        end = shift(start, int(row.vest))
        leave = (
            date.fromisoformat(row.forfeited) if pd.notna(row.forfeited) else date.max
        )
        events.append(leave < end and leave <= cutoff)
        times.append((min(leave, end, cutoff) - start).days * 12 / 365.25)
    if min(times) <= 0 or min(sum(events), len(events) - sum(events)) < 15:
        raise ValueError(
            "Check dates and supply at least 15 events and 15 censored records."
        )
    df["size"] = np.log1p(df.units)
    df["relative"] = df.units * df.spot / df.salary
    df["moneyness"] = df.spot / df.strike
    band = np.where(df.tenure < 12, "0–11", np.where(df.tenure < 36, "12–35", "36+"))
    df["group"] = df.grade + " / " + band
    df["cohort"] = df.group + " / " + df.department
    return df, Surv.from_arrays(events, times)


def encode(df):
    return ColumnTransformer(
        [
            (
                "cat",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
                ["grade", "department"],
            ),
            (
                "num",
                StandardScaler(),
                ["tenure", "vest", "cliff", "prior", "size", "relative", "moneyness"],
            ),
        ],
        verbose_feature_names_out=False,
    ).fit(df)


def forest(f):
    return RandomSurvivalForest(
        n_estimators=200, min_samples_leaf=12, max_features=f, random_state=14, n_jobs=2
    )


def score(y, model, x):
    return float(concordance_index_censored(y["event"], y["time"], model.predict(x))[0])


def folds(df, y, n):
    return StratifiedGroupKFold(n, shuffle=True, random_state=51).split(
        df, y["event"], df.employee
    )


def tune(df, y):
    results = {f: [] for f in [0.5, 1.0]}
    for a, b in folds(df, y, 3):
        enc = encode(df.iloc[a])
        x = enc.transform(df)
        for f, vals in results.items():
            vals.append(score(y[b], forest(f).fit(x[a], y[a]), x[b]))
    return max(results, key=lambda f: np.mean(results[f]))


def train(path, cutoff, demo):
    df, y = assemble(path, cutoff)
    scores = {"Cox PH": [], "RSF": []}
    pred = {k: np.zeros(len(df)) for k in scores}
    for train, test in folds(df, y, 5):
        sub = df.iloc[train]
        x = encode(sub).transform(df)
        base = CoxPHSurvivalAnalysis(alpha=0.1).fit(x[train], y[train])
        rsf = forest(tune(sub, y[train])).fit(x[train], y[train])
        for name, model in zip(scores, [base, rsf]):
            scores[name].append(score(y[test], model, x[test]))
            pred[name][test] = [
                1 - s(12) for s in model.predict_survival_function(x[test])
            ]
    calibration = []
    for key, ix in df.groupby("group").groups.items():
        if (y["time"][ix] >= 12).sum() < 5:
            continue
        t, s = kaplan_meier_estimator(y["event"][ix], y["time"][ix])
        observed = float(1 - s[t <= 12][-1]) if any(t <= 12) else 0.0
        calibration.append(
            dict(
                group=key,
                n=len(ix),
                actual=observed,
                **{k: float(p[ix].mean()) for k, p in pred.items()},
            )
        )
    if not calibration:
        raise ValueError("Insufficient observations at month 12 for calibration.")
    metrics = {
        k: {
            "c": float(np.mean(v)),
            "folds": v,
            "mae": float(
                np.average(
                    [abs(d[k] - d["actual"]) for d in calibration],
                    weights=[d["n"] for d in calibration],
                )
            ),
        }
        for k, v in scores.items()
    }
    a, b = metrics.values()
    selected = "RSF" if b["c"] > a["c"] and b["mae"] < a["mae"] else "Cox PH"
    enc = encode(df)
    x = enc.transform(df)
    cox = CoxPHSurvivalAnalysis(alpha=0.1).fit(x, y)
    best = tune(df, y)
    final = forest(best).fit(x, y) if selected == "RSF" else cox
    horizon = min(120, round(max(y["time"])))
    months = np.minimum(np.arange(horizon + 1), max(y["time"]))
    curves = {
        k: np.mean([s(months) for s in final.predict_survival_function(x[ix])], axis=0)
        .round(7)
        .tolist()
        for k, ix in df.groupby("cohort").groups.items()
    }
    return {
        "demo": demo,
        "records": len(df),
        "events": int(y["event"].sum()),
        "cutoff": str(cutoff),
        "selected": selected,
        "metrics": metrics,
        "max_features": best,
        "calibration": calibration,
        "curves": curves,
        "hazard": dict(zip(enc.get_feature_names_out(), np.exp(cox.coef_).tolist())),
    }


if __name__ == "__main__":
    demo = len(sys.argv) == 1
    if demo:
        path, cutoff, out = "example_history.csv", "2026-03-31", "sample_model.json"
        sample(path)
    else:
        path, cutoff, out = sys.argv[1:]
    report = train(path, date.fromisoformat(cutoff), demo)
    Path(out).write_text(
        json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    print(report["metrics"], report["selected"])
