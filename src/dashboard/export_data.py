"""Phase 6: write the numbers of the Sales data page (the 10 EDA insights) and the checks to dashboard/data/insights.json.

Run:   python src/dashboard/export_data.py   (make dashboard-data)

The charts use the same calculations as src/eda/run_eda.py. The model results and the plan are not in this file: the
dashboard asks the API for them.
"""
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "eda"))
from run_eda import CHANNELS, CR, PEAKS, SPEND, load  # noqa: E402

TABLES, MODEL, PLANNER = ROOT / "docs/eda/tables", ROOT / "docs/model", ROOT / "docs/planner"
OUT = ROOT / "dashboard" / "data" / "insights.json"
SHORT = {"Display + Video (YouTube)": "YouTube", "PMax (campaign type)": "PMax (campaign)"}


def read(name, index=0):
    d = pd.read_csv(TABLES / f"{name}.csv", index_col=index)
    d.index = [SHORT.get(i, i) for i in d.index]
    return d.rename(columns=SHORT)


def records(d, name="name"):
    d = d.rename_axis(name).reset_index()
    d.columns = [re.sub(r"_?%", "_pct", c).strip("_") for c in d.columns]
    return json.loads(d.to_json(orient="records"))


def seasonality(m):
    """Weekly sales compared with a normal week, by week of the year (counted from 1 January) and year."""
    week = (m["date"].dt.dayofyear - 1) // 7 + 1
    grid = m.pivot_table(index="year", columns=week, values="sales_index")
    return {"weeks": [int(w) for w in grid.columns], "average": m.groupby(week)["sales_index"].mean().round(3).tolist(),
            "years": {str(y): [None if pd.isna(v) else round(v, 3) for v in r] for y, r in grid.iterrows()}}


def correlation(m):
    corr = m[SPEND].corr().round(2)
    names = [SHORT.get(CHANNELS[c.replace("spend_", "")][0], CHANNELS[c.replace("spend_", "")][0]) for c in SPEND]
    return {"names": names, "values": corr.values.tolist()}


def quality():
    """Totals and one row per dimension from the data quality report."""
    text = (ROOT / "docs/data/data_quality_report_aquaveil_india.md").read_text(encoding="utf-8")
    total = re.search(r"\*\*(\d+) checks: (\d+) passed, (\d+) warnings?, (\d+) failed", text)
    rows = re.findall(r"^\| ([A-Z][^|]+?) \| ([^|]+?) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \|$", text, re.M)
    keys = ["dimension", "what", "checks", "passed", "warnings", "failed"]
    return {**dict(zip(keys[2:], map(int, total.groups()))),
            "dimensions": [dict(zip(keys, [*r[:2], *map(int, r[2:])])) for r in rows if r[0].lower() != "total"]}


def model_checks():
    """The success criteria and their results from the model evaluation report."""
    text = (MODEL / "model_evaluation.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| (Convergence|Forecast|Contributions|Lift test) \| (.+?) \| (Pass|Fail) \| (.+?) \|$", text, re.M)
    return [dict(zip(["group", "criterion", "result", "detail"], r)) for r in rows]


def baselines():
    """Linear and ridge regression next to the MMM: forecast error, Meta ROI and share of sales from ads."""
    d = pd.read_csv(MODEL / "baseline_comparison.csv").merge(pd.read_csv(MODEL / "baseline_checks.csv"), on="model")
    names = {"test_12_weeks_MAPE_%": "test_mape", "backtest_5_windows_MAPE_%": "backtest_mape", "ads_share_of_sales_%": "ads_share_pct"}
    return d.rename(columns=names)[["model", *names.values(), "meta_roi", "negative_channels"]].to_dict("records")


def season_test():
    """Media and non-media share of sales with and without the assumed Indian season."""
    names = {"media_share_%": "media_pct", "media_low_90_%": "media_low_pct", "media_high_90_%": "media_high_pct", "non_media_share_%": "non_media_pct",
             "last_12_MAPE_%": "test_mape", "last_12_MAPE_without_correction_%": "test_mape_plain"}
    return pd.read_csv(MODEL / "season_test.csv").rename(columns=names)[["version", *names.values(), "shopping_roi", "meta_roi"]].to_dict("records")


def main() -> None:
    m, _, _ = load()
    split = read("05_budget_split")
    weekly = pd.read_csv(MODEL / "weekly_contributions.csv")
    holdout = pd.read_csv(MODEL / "holdout_vs_naive.csv")
    out = {
        "facts": {"weeks": len(m), "first_week": f"{m['date'].min():%Y-%m-%d}", "last_day": f"{m['date'].max() + pd.Timedelta(days=6):%Y-%m-%d}",
                  "sales_cr": round(m["net_sales"].sum() / CR), "brands": 15},
        "weekly": {"date": m["date"].dt.strftime("%Y-%m-%d").tolist(), "sales": (m["net_sales"] / CR).round(2).tolist()},
        "agency_claims": records(read("01_agency_claims")),
        "seasonality": seasonality(m),
        "diwali_peaks": [{"week": f"{r.date:%Y-%m-%d}", "times_normal": round(r.sales_index, 3), "week_of_year": (r.date.dayofyear - 1) // 7 + 1}
                         for r in m[m["date"].isin(PEAKS)].itertuples()],
        "carry_over": {c: read("03_carry_over")[c].tolist() for c in read("03_carry_over")},
        "saturation": records(read("04_sales_by_spend_quintile")),
        "budget_split": {"years": list(split.columns), "rows": {k: v.tolist() for k, v in split.iterrows()}},
        "sales_growth": pd.read_csv(TABLES / "06_yearly_sales_and_spend.csv").rename(columns={"ad_to_sales_%": "ad_to_sales_pct"}).to_dict("records"),
        "correlation": correlation(m),
        "festivals": records(read("08_festival_uplift")),
        "discounts": records(read("09_discount_groups")),
        "holdout_weeks": 12,
        "quality": quality(),
        "model_checks": model_checks(),
        "week_parts": {c: weekly[c].round(2).tolist() if c != "week_start_date" else weekly[c].tolist() for c in weekly},
        "simple_forecasts": holdout[["forecast", "MAPE_%"]].rename(columns={"MAPE_%": "mape"}).round(1).to_dict("records"),
        "baselines": baselines(),
        "season_test": season_test(),
        "version_1": json.loads((MODEL / "version_1_results.json").read_text(encoding="utf-8")),
        "stress": {"assumptions": records(pd.read_csv(PLANNER / "stress_assumptions.csv", index_col=0)),
                   "known_truth": pd.read_csv(PLANNER / "stress_known_truth.csv").to_dict("records")},
    }
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size / 1024:.0f} KB), {len(out['model_checks'])} model checks, "
          f"{len(out['quality']['dimensions'])} data quality dimensions")


if __name__ == "__main__":
    main()
