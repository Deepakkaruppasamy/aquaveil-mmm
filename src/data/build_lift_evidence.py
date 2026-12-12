"""Lift evidence for the ROI check (success criterion: ROI agrees with available lift-test results).

Brand f7e5ba (Conjura) sells in the UK and the US. In mid-February 2023 its US
Meta spend went from almost nothing (about USD 0-400 a week, three weeks at 0)
to about USD 3,000 a week, while UK Meta spend stayed steady. This natural
experiment is measured with the UK as the control (difference in differences
on the US/UK sales ratio):

  baseline ratio  r = US net sales / UK net sales in the 4 baseline weeks
  expected US     = r x UK net sales in each test week
  weekly lift     = mean(actual US - expected US) over the 6 test weeks
  iROAS           = weekly lift / extra weekly US Meta spend

Uncertainty: the same calculation on every other 4+6-week window in which US
Meta spend did not change much (placebo windows) shows how large the "lift" is
by chance; the 90% range uses that spread.

Output: data/processed/lift_evidence.csv (shared by all brands)
"""
import numpy as np
import pandas as pd

from common import LIFT, RAW, ROOT

BRAND = "f7e5ba"
BASE = ("2023-01-16", "2023-02-06")      # Monday of the first and last baseline week
TEST = ("2023-02-13", "2023-03-20")      # Monday of the first and last test week
META = ["META_FACEBOOK_SPEND", "META_INSTAGRAM_SPEND", "META_OTHER_SPEND"]


def weekly() -> pd.DataFrame:
    d = pd.read_csv(RAW)
    d = d[d["ORGANISATION_ID"].astype(str).str.startswith(BRAND) & d["TERRITORY_NAME"].isin(["UK", "US"])].copy()
    d["DATE_DAY"] = pd.to_datetime(d["DATE_DAY"])
    d["week"] = d["DATE_DAY"] - pd.to_timedelta(d["DATE_DAY"].dt.weekday, unit="D")
    d["net"] = d["ALL_PURCHASES_ORIGINAL_PRICE"] - d["ALL_PURCHASES_GROSS_DISCOUNT"]
    d["meta"] = d[META].fillna(0).sum(axis=1)
    w = d.groupby(["TERRITORY_NAME", "week"]).agg(net=("net", "sum"), meta=("meta", "sum"),
                                                  days=("DATE_DAY", "nunique")).reset_index()
    w = w[w["days"] == 7].pivot(index="week", columns="TERRITORY_NAME", values=["net", "meta"]).dropna()
    w.columns = [f"{a}_{z.lower()}" for a, z in w.columns]
    return w


def did(w: pd.DataFrame, base: pd.DataFrame, test: pd.DataFrame) -> tuple:
    r = base["net_us"].sum() / base["net_uk"].sum()
    lift = (test["net_us"] - r * test["net_uk"]).mean()
    extra_spend = test["meta_us"].mean() - base["meta_us"].mean()
    return lift, extra_spend


def main() -> None:
    w = weekly()
    base, test = w.loc[BASE[0]:BASE[1]], w.loc[TEST[0]:TEST[1]]
    lift, extra = did(w, base, test)

    # Placebo windows: 4 baseline + 6 test weeks where US Meta spend changed by less than USD 500 a week
    noise = []
    weeks = w.index
    for i in range(len(weeks) - 10):
        b, t = w.iloc[i:i + 4], w.iloc[i + 4:i + 10]
        if t.index[0] <= pd.Timestamp(TEST[1]) and t.index[-1] >= pd.Timestamp(BASE[0]):
            continue                                    # skip windows overlapping the real test
        l, s = did(w, b, t)
        if abs(s) < 500:
            noise.append(l)
    sd = float(np.std(noise, ddof=1))
    iroas = lift / extra
    row = pd.DataFrame([{
        "lift_test_id": 1, "brand": BRAND, "channel_name": "META", "test_zone": "US", "control_zone": "UK",
        "test_type": "natural experiment: US Meta switched on, UK unchanged",
        "baseline_start": BASE[0], "test_start": TEST[0],
        "test_end": (pd.Timestamp(TEST[1]) + pd.Timedelta(days=6)).date().isoformat(),
        "baseline_weekly_meta_spend": round(base["meta_us"].mean(), 2),
        "test_weekly_meta_spend": round(test["meta_us"].mean(), 2),
        "weekly_incremental_net_sales": round(lift, 2),
        "iroas": round(iroas, 2),
        "iroas_low_90": round((lift - 1.645 * sd) / extra, 2),
        "iroas_high_90": round((lift + 1.645 * sd) / extra, 2),
        "placebo_windows": len(noise), "currency": "USD",
    }])
    LIFT.parent.mkdir(parents=True, exist_ok=True)
    row.to_csv(LIFT, index=False)
    print(row.T.to_string(header=False))
    print(f"written {LIFT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
