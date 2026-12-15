"""Quick forecast test used to choose the main brand and zone.

For every Conjura brand that sells in two or more countries (zones with at
least 100 full weeks) and for the main brand df208255, fit the same simple
log-linear model and measure MAPE:

* features: trend, three yearly season waves, Black Friday and Christmas weeks,
  discount rate, and each channel group's spend with carry-over (adstock) and
  saturation;
* settings (carry-over, saturation, ridge penalty) are chosen on two earlier
  12-week windows (validation), never on the last 12 weeks;
* the last 12 weeks are then forecast once (holdout).

A zone is reliable only if it is good on both. This is a screening test, not
the final Bayesian model.

Usage: python scripts/test_brand_zones.py  (writes docs/data/brand_zone_mape.csv)
"""
import itertools
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw" / "conjura_mmm_data.csv"
OUT = ROOT / "docs" / "data" / "brand_zone_mape.csv"

GROUPS = {
    "GOOGLE_PAID_SEARCH_SPEND": "search",
    "GOOGLE_SHOPPING_SPEND": "shopping_pmax",
    "GOOGLE_PMAX_SPEND": "shopping_pmax",
    "GOOGLE_DISPLAY_SPEND": "display_video",
    "GOOGLE_VIDEO_SPEND": "display_video",
    "META_FACEBOOK_SPEND": "facebook",
    "META_OTHER_SPEND": "facebook",
    "META_INSTAGRAM_SPEND": "instagram",
}
# TikTok is left out: the main brand never used it.
CHANNELS = sorted(set(GROUPS.values()))
HOLDOUT = 12
MIN_WEEKS = 100
GRID = list(itertools.product([0.2, 0.4, 0.6], [0.5, 1, 2], [0.1, 1, 3, 10]))


def weekly(rows: pd.DataFrame) -> pd.DataFrame:
    """Sum one zone's daily rows into full Monday weeks."""
    rows = rows.copy()
    spend_cols = list(GROUPS)
    rows[spend_cols] = rows[spend_cols].fillna(0)
    rows["net"] = rows.ALL_PURCHASES_ORIGINAL_PRICE.fillna(0) - rows.ALL_PURCHASES_GROSS_DISCOUNT.fillna(0)
    agg = {"net": "sum", "DATE_DAY": "count", "ALL_PURCHASES_ORIGINAL_PRICE": "sum", "ALL_PURCHASES_GROSS_DISCOUNT": "sum"}
    agg.update({c: "sum" for c in spend_cols})
    w = rows.groupby("week").agg(agg)
    w = w[w.DATE_DAY == 7]
    out = pd.DataFrame(index=w.index)
    out["net"] = w.net
    for col, group in GROUPS.items():
        out[group] = out.get(group, 0) + w[col]
    out["discount_rate"] = (w.ALL_PURCHASES_GROSS_DISCOUNT / w.ALL_PURCHASES_ORIGINAL_PRICE).fillna(0)
    return out


def adstock(x: np.ndarray, decay: float) -> np.ndarray:
    out = np.zeros(len(x))
    for i, v in enumerate(x):
        out[i] = v + (decay * out[i - 1] if i else 0)
    return out


def design(w: pd.DataFrame, decay: float, half_sat: float, channels: list) -> np.ndarray:
    n = len(w)
    t = np.arange(n) / n
    woy = w.index.isocalendar().week.values.astype(float)
    month, day = w.index.month, w.index.day
    cols = [np.ones(n), t, t ** 2]
    for k in (1, 2, 3):
        cols += [np.sin(2 * np.pi * k * woy / 52.18), np.cos(2 * np.pi * k * woy / 52.18)]
    cols += [
        ((month == 11) & (day >= 19) & (day <= 25)).astype(float),
        (((month == 11) & (day >= 26)) | ((month == 12) & (day <= 2))).astype(float),
        ((month == 12) & (day >= 3) & (day <= 21)).astype(float),
        ((month == 12) & (day >= 22)).astype(float),
        w.discount_rate.values,
    ]
    for c in channels:
        s = adstock(w[c].values, decay)
        cols.append(s / (s + half_sat * max(w[c].mean(), 1)))
    return np.column_stack(cols)


def ridge(X: np.ndarray, y: np.ndarray, lam: float) -> np.ndarray:
    penalty = lam * np.diag([0] + [1] * (X.shape[1] - 1))
    return np.linalg.solve(X.T @ X + penalty, X.T @ y)


def mape(pred: np.ndarray, actual: np.ndarray) -> float:
    return float(np.mean(np.abs(pred - actual) / actual) * 100)


def test_zone(w: pd.DataFrame):
    """Return (validation MAPE, holdout MAPE, active channels) or None."""
    channels = [c for c in CHANNELS if (w[c] > 0).mean() > 0.2]
    if not channels or (w.net <= 0).any():
        return None
    y = np.log(w.net.values)
    n = len(w)
    best = None
    for decay, half_sat, lam in GRID:
        X = design(w, decay, half_sat, channels)
        errors = []
        for cut in (n - HOLDOUT - 24, n - HOLDOUT - 12):
            b = ridge(X[:cut], y[:cut], lam)
            errors.append(mape(np.exp(X[cut:cut + HOLDOUT] @ b), w.net.values[cut:cut + HOLDOUT]))
        score = float(np.mean(errors))
        if best is None or score < best[0]:
            best = (score, decay, half_sat, lam)
    score, decay, half_sat, lam = best
    X = design(w, decay, half_sat, channels)
    b = ridge(X[:n - HOLDOUT], y[:n - HOLDOUT], lam)
    holdout = mape(np.exp(X[n - HOLDOUT:] @ b), w.net.values[n - HOLDOUT:])
    return round(score, 1), round(holdout, 1), len(channels)


def main() -> None:
    raw = pd.read_csv(RAW)
    raw["brand"] = raw.ORGANISATION_ID.str[:8]
    raw["DATE_DAY"] = pd.to_datetime(raw.DATE_DAY)
    raw["week"] = raw.DATE_DAY - pd.to_timedelta(raw.DATE_DAY.dt.weekday, unit="D")

    results = []
    main_rows = raw[raw.brand == "df208255"]
    r = test_zone(weekly(main_rows))
    results.append(["df208255", "US (main)", main_rows.CURRENCY_CODE.iloc[0], len(weekly(main_rows)), *r])

    zones = raw[raw.TERRITORY_NAME != "All Territories"]
    multi = zones.groupby("brand").TERRITORY_NAME.nunique()
    for brand in sorted(multi[multi >= 2].index):
        for zone, rows in zones[zones.brand == brand].groupby("TERRITORY_NAME"):
            w = weekly(rows)
            if len(w) < MIN_WEEKS:
                continue
            r = test_zone(w)
            if r:
                results.append([brand, zone, rows.CURRENCY_CODE.iloc[0], len(w), *r])

    table = pd.DataFrame(results, columns=["brand", "zone", "currency", "weeks", "validation_mape", "holdout_mape", "channels"])
    table["reliable"] = (table.validation_mape <= 10) & (table.holdout_mape <= 10)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(OUT, index=False)
    print(table.to_string(index=False))
    print(f"\nwritten {OUT.relative_to(ROOT)}; reliable zones: {', '.join(table[table.reliable].brand + ' ' + table[table.reliable].zone)}")


if __name__ == "__main__":
    main()
