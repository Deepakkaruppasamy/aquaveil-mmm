"""Rolling backtest: how accurate is the final model setup across time, not only on the last 12 weeks?

The final settings (mmm_config.py) are fitted on the weeks before a cut-off and forecast the next 12 weeks, for 5
cut-offs inside the 170 training weeks (training ends 72, 60, 48, 36 and 24 weeks before the data ends), so 60
forecast weeks in total. The windows ending 48, 36 and 24 weeks before the end were also used to choose the settings
(make select-model); the windows at 72 and 60 were not. Each forecast is compared with naive forecasts made from
the same training weeks.

Usage (after make features): make backtest  (about 5 minutes) -> docs/model/backtest.csv, docs/model/backtest_summary.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import CR, accuracy_table, naive_forecasts  # noqa: E402
from mmm_config import DOCS, LEVEL_CORRECTION_WEEKS, TREND_CHANGEPOINTS  # noqa: E402
from train_mmm import add_changepoints, build, level_shift, load  # noqa: E402

warnings.filterwarnings("ignore")
HORIZON = 12
CUTOFFS = (72, 60, 48, 36, 24)   # weeks before the end of the data where each fit's training stops
FAST = {"chains": 4, "draws": 500, "tune": 1000, "target_accept": 0.95, "cores": 2, "random_seed": 1}


def main() -> None:
    f, X0, y = load(k=0)
    X0 = X0[[c for c in X0 if not c.startswith("trend_cp_")]]
    n = len(f)
    rows, weeks = [], []
    for w in CUTOFFS:
        end = n - w
        X = add_changepoints(X0, end, TREND_CHANGEPOINTS)
        Xt, yt = X.iloc[:end], y.iloc[:end]
        mmm, _ = build(Xt, yt, k=TREND_CHANGEPOINTS)
        mmm.fit(Xt, yt, progressbar=False, **FAST)
        ppc = mmm.sample_posterior_predictive(X.iloc[end:end + HORIZON], extend_idata=False,
                                              include_last_observations=True, combined=True, progressbar=False,
                                              random_seed=1)
        scale = float(mmm.idata["constant_data"].to_dataset()["target_scale"])
        d = ppc["y"].transpose("sample", ...).to_numpy()
        d = d * (scale if d.mean() < 10 else 1.0)
        d = d + level_shift(mmm, Xt, yt)
        actual = y.iloc[end:end + HORIZON].to_numpy()
        pred, lo, hi = d.mean(0), np.percentile(d, 5, 0), np.percentile(d, 95, 0)
        window = f"{f['week_start_date'].iloc[end]:%Y-%m-%d} to {f['week_start_date'].iloc[end + HORIZON - 1]:%Y-%m-%d}"
        used = "yes" if w in (48, 36, 24) else "no"
        rows.append({"window": window, "used_in_selection": used, "forecast": "MMM",
                     **accuracy_table(actual, pred, lo, hi)})
        for name, p in naive_forecasts(yt.to_numpy(), HORIZON).items():
            rows.append({"window": window, "used_in_selection": used, "forecast": name, **accuracy_table(actual, p)})
        weeks.append(pd.DataFrame({"window": window, "week_start_date": f["week_start_date"].iloc[end:end + HORIZON].dt.strftime("%Y-%m-%d"),
                                   "actual_cr": actual / CR, "predicted_cr": pred / CR, "low_90_cr": lo / CR, "high_90_cr": hi / CR}))
        print(rows[-4], flush=True)
    table = pd.DataFrame(rows)
    summary = table.groupby("forecast", sort=False)[["MAPE_%", "WAPE_%", "accuracy_%", "bias_%", "MAE_cr", "RMSE_cr"]].mean()
    summary["windows_won_vs_MMM"] = [np.nan if k == "MMM" else int((table[table.forecast == k]["MAPE_%"].to_numpy()
                                     < table[table.forecast == "MMM"]["MAPE_%"].to_numpy()).sum()) for k in summary.index]
    cov = table.loc[table.forecast == "MMM", "coverage_90_%"].mean()
    DOCS.mkdir(parents=True, exist_ok=True)
    table.round(3).to_csv(DOCS / "backtest.csv", index=False)
    pd.concat(weeks).round(3).to_csv(DOCS / "backtest_weeks.csv", index=False)
    summary.round(3).to_csv(DOCS / "backtest_summary.csv")
    print(table[["window", "forecast", "MAPE_%", "bias_%"]].round(2).to_string(index=False))
    print(summary.round(2).to_string())
    print(f"MMM 90% interval coverage across {len(CUTOFFS) * HORIZON} weeks: {cov:.0f}%  (level correction: "
          f"{LEVEL_CORRECTION_WEEKS or 'off'})")


if __name__ == "__main__":
    main()
