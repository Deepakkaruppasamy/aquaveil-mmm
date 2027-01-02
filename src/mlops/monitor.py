"""Watch the live model: is its forecast still good, do the inputs look like the data it learnt from, is it time to retrain?

    python src/mlops/monitor.py            writes docs/mlops/monitoring.json and monitoring.md
    python src/mlops/monitor.py --strict   also ends with exit code 1 when the answer is "Retrain"

New weeks = the weeks after the training weeks for which real sales are known. In this project the data ends on 19 May 2024,
so the 12 test weeks play the part of the new weeks. When newer weeks are added to the dataset, they are used the same way.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.stats import ks_2samp

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "model")]
from mmm_config import LABEL, OFFLINE, ROOT  # noqa: E402
from registry import DOCS, FEATURES, live  # noqa: E402

OUT = ROOT / "docs" / "mlops"
INPUTS = {**{f"spend_{m}": f"{name} spend" for m, name in LABEL.items()}, "discount_rate": "Discount", "distribution_pct": "Distribution*",
          "stockout_days": "Empty shelves*", "competitor_ad_spend": "Competitor ads*"}
SYNTHETIC = {*(f"spend_{m}" for m in OFFLINE), "distribution_pct", "stockout_days", "competitor_ad_spend"}
LIMITS = {"mape": 10.0, "coverage": 75.0, "bias": 7.5, "weeks": 13, "p": 0.01}
OK, WATCH, RETRAIN = "OK", "Watch", "Retrain"


def error_checks(f: pd.DataFrame) -> list[dict]:
    """Forecast against real sales. f: actual_cr, predicted_cr, low_90_cr, high_90_cr, one row for each new week."""
    miss = (f["predicted_cr"] / f["actual_cr"] - 1) * 100
    mape, last, bias = miss.abs().mean(), miss.abs().tail(4).mean(), miss.mean()
    inside = f["actual_cr"].between(f["low_90_cr"], f["high_90_cr"]).mean() * 100
    side = "too low" if bias < 0 else "too high"
    return [
        {"name": "Forecast error (MAPE), all new weeks", "value": f"{mape:.1f}%", "limit": "10% or less", "status": OK if mape <= LIMITS["mape"] else RETRAIN},
        {"name": "Forecast error, last 4 weeks", "value": f"{last:.1f}%", "limit": "10% or less", "status": OK if last <= LIMITS["mape"] else WATCH},
        {"name": "Forecast always too high or too low (bias)", "value": f"{abs(bias):.1f}% {side}", "limit": "7.5% or less", "status": OK if abs(bias) <= LIMITS["bias"] else WATCH},
        {"name": "Weeks inside the 90% range", "value": f"{inside:.0f}%", "limit": "75% or more", "status": OK if inside >= LIMITS["coverage"] else WATCH}]


def drift(train: pd.DataFrame, new: pd.DataFrame, names: dict | None = None) -> list[dict]:
    """Do the inputs of the new weeks look like the training weeks?

    1. Weeks above the highest (or below the lowest) value of all training weeks: there the model has to guess.
    2. Kolmogorov-Smirnov test against the last 52 training weeks: has the usual level changed? With about 12 weeks this
       test sees only large changes. The well-known PSI is not used, because it gives false alarms with so few weeks."""
    rows = []
    for column, name in (names or INPUTS).items():
        a, b = train[column], new[column]
        outside = int(((b > a.max() * 1.0001) | (b < a.min() * 0.9999)).sum())
        p = float(ks_2samp(a.tail(52), b).pvalue)
        before = float(a.tail(52).mean())
        rows.append({"input": name, "synthetic": column in SYNTHETIC, "change_pct": round((float(b.mean()) / before - 1) * 100, 1) if before else None,
                     "weeks_outside": outside, "p_value": round(p, 4), "status": WATCH if outside or p < LIMITS["p"] else OK})
    return rows


def decide(checks: list[dict], inputs: list[dict]) -> tuple[str, str]:
    bad = [c["name"] for c in checks if c["status"] == RETRAIN]
    if bad:
        return RETRAIN, "Train the model again: " + "; ".join(bad).lower() + "."
    real = [r["input"] for r in inputs if r["status"] == WATCH and not r["synthetic"]]
    watch = [c["name"].lower() for c in checks if c["status"] == WATCH]
    if real or watch:
        parts = ([f"changed inputs: {', '.join(real)}"] if real else []) + watch
        return WATCH, "The model can be used. Keep an eye on " + "; ".join(parts) + "."
    return OK, "The model can be used."


def report(features: pd.DataFrame, forecast: pd.DataFrame, model: dict) -> dict:
    n = model["data"]["training_weeks"]
    train, new = features.iloc[:n], features.iloc[n:]
    f = forecast.merge(new[["week_start_date"]], on="week_start_date")
    checks = error_checks(f)
    checks.append({"name": "New weeks since the training", "value": str(len(new)), "limit": f"fewer than {LIMITS['weeks']} (one quarter)", "status": OK if len(new) < LIMITS["weeks"] else RETRAIN})
    inputs = drift(train, new)
    status, text = decide(checks, inputs)
    parts = [c for c, name in INPUTS.items() if "google_shopping" in c or "google_pmax" in c or "google_search" in c]     # one channel on the dashboard
    google = drift(*(d.assign(google=d[parts].sum(axis=1)) for d in (train, new)), {"google": "Google Ads spend"})
    channels = google + [r for r, c in zip(inputs, INPUTS) if c not in parts]
    return {"model_version": model["version"], "status": status, "summary": text, "trained_until": model["data"]["trained_until"],
            "new_weeks": {"count": len(new), "from": new["week_start_date"].iloc[0], "to": new["week_start_date"].iloc[-1]}, "checks": checks, "inputs": inputs, "channels": channels,
            "weeks": [{"week": r.week_start_date, "actual_cr": round(r.actual_cr, 2), "predicted_cr": round(r.predicted_cr, 2), "error_pct": round((r.predicted_cr / r.actual_cr - 1) * 100, 1)} for r in f.itertuples()]}


def markdown(r: dict) -> str:
    table = lambda head, rows: ["| " + " | ".join(head) + " |", "|" + "---|" * len(head), *("| " + " | ".join(map(str, x)) + " |" for x in rows), ""]
    return "\n".join([
        "# Monitoring report", "", "Written by `python src/mlops/monitor.py` (`make monitor`).", "",
        f"**{r['status']}** for model {r['model_version']}, trained until {r['trained_until']}. {r['summary']}", "",
        f"New weeks: {r['new_weeks']['count']} ({r['new_weeks']['from']} to {r['new_weeks']['to']}). The data of this project ends there, so the 12 test weeks are used as the new weeks.", "",
        "## Is the forecast still good?", "", *table(["Check", "Now", "Limit", "Result"], [[c["name"], c["value"], c["limit"], c["status"]] for c in r["checks"]]),
        "## Do the inputs still look the same?", "", "Compared with the last 52 training weeks. * = synthetic data.", "",
        *table(["Input", "Change of the average", "Weeks outside the known range", "p-value (KS test)", "Result"],
               [[i["input"], "" if i["change_pct"] is None else f"{i['change_pct']:+.0f}%", i["weeks_outside"], f"{i['p_value']:.3f}", i["status"]] for i in r["inputs"]]),
        "**Watch** does not mean that something is wrong. These 12 weeks are from February to May, and a year also has the Diwali season, so some change is normal.", ""])


def main() -> None:
    r = report(pd.read_csv(FEATURES), pd.read_csv(DOCS / "holdout_forecast.csv"), live())
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "monitoring.json").write_text(json.dumps(r, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    (OUT / "monitoring.md").write_text(markdown(r), encoding="utf-8", newline="\n")
    print(f"{r['status']}: {r['summary']}")
    for x in [*r["checks"], *(i for i in r["inputs"] if i["status"] != OK)]:
        print(f"  {x['status']:8}{x.get('name') or x['input']}: {x.get('value') or str(x['change_pct']) + '%, outside ' + str(x['weeks_outside']) + ', p ' + str(x['p_value'])}")
    if "--strict" in sys.argv and r["status"] == RETRAIN:
        sys.exit(1)


if __name__ == "__main__":
    main()
