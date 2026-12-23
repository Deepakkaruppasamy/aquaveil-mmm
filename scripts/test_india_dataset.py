"""Quick forecast test of the built India modelling dataset (screening, not the final Bayesian model).

Same method as scripts/test_brand_zones.py: trend, three yearly season waves, festival weeks,
discount rate and each online channel group's spend with carry-over and saturation; settings
chosen on two earlier 12-week windows, then the last 12 weeks forecast once.

Festival features compared:
  india_festivals   Indian gazetted holidays from DIM_FESTIVAL (Christmas, Diwali weeks and all
                    other festival weeks)
  plus_december     the same, plus the December shopping weeks (weeks starting 3-21 December),
                    worked out from the week dates (a model feature, no new data)

Usage (after make dataset): python scripts/test_india_dataset.py  -> docs/data/india_dataset_mape.csv
"""
import itertools
import os
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATASET = os.environ.get("DATA_BRAND", "aquaveil_india")
P = ROOT / "data" / "processed" / DATASET
OUT = ROOT / "docs" / "data" / "india_dataset_mape.csv"
# Shopping and PMax are summed in this quick test (see src/features/evaluate_features.py)
ONLINE = ["google_search", "google_shopping_pmax", "google_display_video", "meta_facebook", "meta_instagram"]
GRID = list(itertools.product([0.2, 0.4, 0.6], [0.5, 1, 2], [0.1, 1, 3, 10]))
HOLDOUT = 12


def adstock(x, decay):
    out = np.zeros(len(x))
    for i, v in enumerate(x):
        out[i] = v + (decay * out[i - 1] if i else 0)
    return out


def main() -> None:
    m = pd.read_csv(P / "weekly_modelling_dataset.csv")
    m["spend_google_shopping_pmax"] = m["spend_google_shopping"] + m["spend_google_pmax"]
    weeks = pd.read_csv(P / "tables" / "dim_week.csv", parse_dates=["week_start_date"])
    fest = pd.read_csv(P / "tables" / "dim_festival.csv")
    m = m.merge(weeks[["week_id", "week_start_date", "week_of_year"]], on="week_id").sort_values("week_id")
    m = m.reset_index(drop=True)
    n = len(m)
    month, day = m["week_start_date"].dt.month.to_numpy(), m["week_start_date"].dt.day.to_numpy()

    def flag(names):
        return m["week_id"].isin(fest.loc[fest["festival_name"].isin(names), "week_id"]).to_numpy(float)

    festivals = [flag(["Christmas Day"]), flag(["Diwali"]), m["festival_flag"].to_numpy(float)]
    december = [((month == 12) & (day >= 3) & (day <= 21)).astype(float)]
    channels = [c for c in ONLINE if (m[f"spend_{c}"] > 0).mean() > 0.2]

    def design(decay, half, extra):
        t = np.arange(n) / n
        woy = m["week_of_year"].to_numpy(float)
        cols = [np.ones(n), t, t ** 2]
        for k in (1, 2, 3):
            cols += [np.sin(2 * np.pi * k * woy / 52.18), np.cos(2 * np.pi * k * woy / 52.18)]
        cols += festivals + extra + [m["discount_rate"].to_numpy()]
        for c in channels:
            s = adstock(m[f"spend_{c}"].to_numpy(), decay)
            cols.append(s / (s + half * max(m[f"spend_{c}"].mean(), 1)))
        return np.column_stack(cols)

    def ridge(X, y, lam):
        return np.linalg.solve(X.T @ X + lam * np.diag([0] + [1] * (X.shape[1] - 1)), X.T @ y)

    def mape(pred, actual):
        return float(np.mean(np.abs(pred - actual) / actual) * 100)

    y, actual = np.log(m["net_sales"].to_numpy()), m["net_sales"].to_numpy()
    rows = []
    for name, extra in [("india_festivals", []), ("plus_december", december)]:
        best = None
        for decay, half, lam in GRID:
            X = design(decay, half, extra)
            errs = []
            for cut in (n - HOLDOUT - 24, n - HOLDOUT - 12):
                b = ridge(X[:cut], y[:cut], lam)
                errs.append(mape(np.exp(X[cut:cut + HOLDOUT] @ b), actual[cut:cut + HOLDOUT]))
            if best is None or np.mean(errs) < best[0]:
                best = (float(np.mean(errs)), decay, half, lam)
        score, decay, half, lam = best
        X = design(decay, half, extra)
        b = ridge(X[:n - HOLDOUT], y[:n - HOLDOUT], lam)
        rows.append([DATASET, name, n, len(channels), round(score, 1),
                     round(mape(np.exp(X[n - HOLDOUT:] @ b), actual[n - HOLDOUT:]), 1)])
    table = pd.DataFrame(rows, columns=["dataset", "festival_features", "weeks", "channels",
                                        "validation_mape", "holdout_mape"])
    table.to_csv(OUT, index=False)
    print(table.to_string(index=False))
    print(f"written {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
