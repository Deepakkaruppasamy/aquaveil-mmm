"""Test each feature group with the screening forecast (not the final Bayesian model).

Same method as scripts/test_india_dataset.py: log sales, ridge regression, media with carry-over
(adstock) and saturation; settings chosen on two earlier 12-week windows inside the training
weeks, then the last 12 weeks (holdout) forecast once. Groups are added one at a time.

Shopping and PMax are summed here, although they are two inputs of the Bayesian model: most brands moved their money
from Shopping to PMax, and a ridge regression without priors cannot separate the two (last row of the table: the
same use-case set with two inputs). The test only chooses the other features.

Usage (after make features): make evaluate-features -> docs/features/feature_selection_mape.csv
"""
import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_features import HOLDOUT, OUT  # noqa: E402
from transforms import geometric_adstock, hill_saturation  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REPORT = ROOT / "docs" / "features" / "feature_selection_mape.csv"
GRID = list(itertools.product([0.2, 0.4, 0.6], [0.5, 1, 2], [0.1, 1, 3, 10]))
ONLINE = ["google_shopping_pmax", "meta_facebook", "meta_instagram", "google_search", "google_display_video"]
OFFLINE = ["tv", "outdoor", "sampling"]
SEPARATE = ["google_shopping", "google_pmax"]     # the two inputs behind google_shopping_pmax
SEASON = ["season_sin_1", "season_cos_1", "season_sin_2", "season_cos_2"]   # third wave is a tested step

# Cumulative steps: (name, extra columns, media channels)
STEPS = [
    ("1 base: trend, season, discount, online media", [], ONLINE),
    ("2 + pre-Diwali and Diwali week", ["pre_diwali_week", "diwali_week"], ONLINE),
    ("3 + festive build-up", ["festive_buildup"], ONLINE),
    ("4 + third yearly season wave", ["season_sin_3", "season_cos_3"], ONLINE),
]
TESTS = [   # each tested on top of step 4
    ("5a + small festival weeks", ["small_festival_week"], ONLINE),
    ("5b + Christmas week", ["christmas_week"], ONLINE),
    ("5c + brand 3ddd8315 joining", ["brand_3ddd8315_active"], ONLINE),
    ("5d + promotion type (one-hot)", ["promo_percent_off", "promo_bundle", "promo_seasonal_sale", "promo_free_shipping"], ONLINE),
    ("5e + COVID stringency", ["z_covid_stringency"], ONLINE),
    ("5f + distribution, stock-outs, competitors", ["z_distribution_pct", "z_stockout_days", "z_competitor_ad_spend"], ONLINE),
    ("5g + offline media (TV, outdoor, sampling)", [], ONLINE + OFFLINE),
]

# Kept after the tests above (they lower the validation MAPE)
SELECTED = ["small_festival_week", "promo_percent_off", "promo_bundle", "promo_seasonal_sale", "promo_free_shipping"]
# Required by the use case (distribution, competitor activity); kept in the Bayesian model with weak priors
USE_CASE_CONTROLS = ["z_distribution_pct", "z_stockout_days", "z_competitor_ad_spend"]


def ridge(X, y, lam):
    return np.linalg.solve(X.T @ X + lam * np.diag([0] + [1] * (X.shape[1] - 1)), X.T @ y)


def mape(pred, actual):
    return float(np.mean(np.abs(pred - actual) / actual) * 100)


def evaluate(f: pd.DataFrame, extra: list, channels: list) -> tuple:
    n = len(f)
    y, actual = np.log(f["net_sales"].to_numpy()), f["net_sales"].to_numpy()
    t = f["trend"].to_numpy()

    def design(decay, half):
        cols = [np.ones(n), t, t ** 2] + [f[c].to_numpy() for c in SEASON] + [f["z_discount_rate"].to_numpy()]
        cols += [f[c].to_numpy(float) for c in extra]
        for c in channels:
            x = f[f"x_{c}"].to_numpy()
            mean = x[: n - HOLDOUT].mean()
            cols.append(hill_saturation(geometric_adstock(x, decay), half * max(mean, 1e-9)))
        return np.column_stack(cols)

    best = None
    for decay, half, lam in GRID:
        X = design(decay, half)
        errs = []
        for cut in (n - HOLDOUT - 24, n - HOLDOUT - 12):
            b = ridge(X[:cut], y[:cut], lam)
            errs.append(mape(np.exp(X[cut:cut + HOLDOUT] @ b), actual[cut:cut + HOLDOUT]))
        if best is None or np.mean(errs) < best[0]:
            best = (float(np.mean(errs)), decay, half, lam)
    score, decay, half, lam = best
    X = design(decay, half)
    b = ridge(X[: n - HOLDOUT], y[: n - HOLDOUT], lam)
    pred = np.exp(X @ b)
    train_fit = mape(pred[: n - HOLDOUT], actual[: n - HOLDOUT])
    peak = f["pre_diwali_week"].to_numpy()[: n - HOLDOUT] == 1
    peak_err = mape(pred[: n - HOLDOUT][peak], actual[: n - HOLDOUT][peak])
    return round(score, 1), round(mape(pred[n - HOLDOUT:], actual[n - HOLDOUT:]), 1), round(train_fit, 1), \
        round(peak_err, 1), decay, half, lam


def main() -> None:
    f = pd.read_csv(OUT / "features.csv")
    total = f[[f"spend_{c}" for c in SEPARATE]].sum(axis=1)
    f["x_google_shopping_pmax"] = total / total[f["split"] == "train"].max()
    rows, extra = [], []
    for name, cols, ch in STEPS:
        extra = extra + cols
        rows.append([name, *evaluate(f, extra, ch)])
    base = list(extra)
    for name, cols, ch in TESTS:
        rows.append([name, *evaluate(f, base + cols, ch)])
    final = base + SELECTED
    rows.append(["6 selected set: 4 + small festivals + promotion type", *evaluate(f, final, ONLINE)])
    rows.append(["7 use-case set: 6 + distribution, stock-outs, competitors, offline media",
                 *evaluate(f, final + USE_CASE_CONTROLS, ONLINE + OFFLINE)])
    rows.append(["8 use-case set with Shopping and PMax as two inputs",
                 *evaluate(f, final + USE_CASE_CONTROLS, SEPARATE + ONLINE[1:] + OFFLINE)])
    table = pd.DataFrame(rows, columns=["features", "validation_mape", "holdout_mape", "train_fit_mape",
                                        "pre_diwali_week_error", "decay", "half", "ridge"])
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(REPORT, index=False)
    print(table.to_string(index=False))
    print(f"written {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
