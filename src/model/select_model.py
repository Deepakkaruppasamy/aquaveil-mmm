"""Choose the model settings on validation windows (never on the holdout).

For each setting the model is fitted on the training weeks before a 12-week window and forecasts that window.
Three windows inside the 170 training weeks (training ends 48, 36 and 24 weeks before the data ends; the last 12
weeks are the holdout). Reported per setting: validation MAPE, bias (mean signed error: negative = under-forecast),
media share of sales and Meta ROI (lift test 90% range: -1.28 to 4.99).

Step 1 (trend): straight line vs trend changepoints, with ROI prior 3.0 and lift calibration.
Step 2 (ROI prior strength): 1.5 / 3.0 / 5.0 with the chosen trend, with and without lift calibration.
Step 3 (level correction, forecast only): each trend option's forecast shifted by its average miss over the last
4, 8 or 12 training weeks. This changes only the forecast; channel contributions and ROI stay the same.
Step 4 (level correction and festive weeks): with the chosen trend, no correction or the correction over 4, 8
or 12 weeks, with or without festive weeks, using the mean or the median miss. Judged on 5 windows (training ends
72, 60, 48, 36 and 24 weeks before the end), because two of them start right after the festive season.

Usage (after make features): make select-model  (about 20 minutes) -> docs/model/model_selection.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mmm_config import CP_RANGE, CP_SIGMA, DOCS, META, TREND_CHANGEPOINTS  # noqa: E402
from train_mmm import add_changepoints, build, festive_weeks, load, residual_level  # noqa: E402

warnings.filterwarnings("ignore")
HOLDOUT = 12
FAST = {"chains": 4, "draws": 500, "tune": 1000, "target_accept": 0.95, "cores": 2, "random_seed": 1}
WINDOWS = (48, 36, 24)
LEVEL_WEEKS = (4, 8, 12)   # weeks before the end of the data where each fit's training stops
# (step, name, roi_prior, calibrate, changepoints, cp_sigma, cp_range)
TREND = [("1 trend", "straight-line trend", 3.0, True, 0, CP_SIGMA, CP_RANGE),
         ("1 trend", "4 changepoints, sigma 0.1, up to 80%", 3.0, True, 4, 0.1, 0.8),
         ("1 trend", "4 changepoints, sigma 0.3, up to 80%", 3.0, True, 4, 0.3, 0.8),
         ("1 trend", "4 changepoints, sigma 0.3, up to 90%", 3.0, True, 4, 0.3, 0.9),
         ("1 trend", "8 changepoints, sigma 0.1, up to 80%", 3.0, True, 8, 0.1, 0.8),
         ("1 trend", "8 changepoints, sigma 0.3, up to 80%", 3.0, True, 8, 0.3, 0.8),
         ("1 trend", "8 changepoints, sigma 0.3, up to 90%", 3.0, True, 8, 0.3, 0.9)]
LEVEL = [("4 festive", "chosen trend", 3.0, True, TREND_CHANGEPOINTS, CP_SIGMA, CP_RANGE)]
LEVEL_VARIANTS = [(0, False, "mean")] + [(w, skip, stat) for w in (4, 8, 12) for skip in (False, True)
                                          for stat in ("mean", "median")]
WINDOWS_5 = (72, 60, 48, 36, 24)   # step 4 uses 5 windows: the festive question needs windows after Nov-Dec
ROI = [("2 ROI prior", f"ROI prior {r}{'' if cal else ', no lift calibration'}", r, cal,
        TREND_CHANGEPOINTS, CP_SIGMA, CP_RANGE) for r, cal in [(1.5, True), (3.0, True), (5.0, True), (3.0, False)]]


def run(X0, y, end, roi, calibrate, k, cp_sigma, cp_range):
    """Fit on the weeks before `end`, forecast the next 12 weeks."""
    X = add_changepoints(X0, end, k, cp_range)
    Xt, yt = X.iloc[:end], y.iloc[:end]
    mmm, _ = build(Xt, yt, calibrate=calibrate, tvi=False, roi_prior=roi, k=k, cp_sigma=cp_sigma)
    mmm.fit(Xt, yt, progressbar=False, **FAST)
    scale = float(mmm.idata["constant_data"].to_dataset()["target_scale"])
    ppc = mmm.sample_posterior_predictive(X.iloc[end:end + HOLDOUT], extend_idata=False, include_last_observations=True,
                                          combined=True, progressbar=False, random_seed=1)
    pred = ppc["y"].transpose("sample", ...).to_numpy()
    pred = pred * (scale if pred.mean() < 10 else 1.0)
    actual = y.iloc[end:end + HOLDOUT].to_numpy()
    err = (pred.mean(0) - actual) / actual * 100
    post = mmm.idata["posterior"].to_dataset()
    share = float((post["channel_contribution"].sum(("date", "channel")) / post["mu"].sum("date")).median()) * 100
    contrib = post["channel_contribution"].sum("date") * scale
    meta_roi = float((contrib.sel(channel=META).sum("channel") / Xt[META].sum().sum()).mean())
    rhat = float(max(v.max() for v in __import__("arviz").rhat(post).data_vars.values()))
    fitted = post["mu"].mean(("chain", "draw")).to_numpy() * scale          # in-sample fit, training weeks
    level = {}
    for L in LEVEL_WEEKS:   # level correction: shift the forecast by the average miss over the last L training weeks
        e = (pred.mean(0) + (yt.to_numpy()[-L:] - fitted[-L:]).mean() - actual) / actual * 100
        level[L] = (np.abs(e).mean(), e.mean())
    festive = festive_weeks(Xt)
    for w, skip, stat in LEVEL_VARIANTS:
        e = (pred.mean(0) + residual_level(yt.to_numpy() - fitted, festive, w, skip, stat) - actual) / actual * 100
        level[(w, skip, stat)] = (np.abs(e).mean(), e.mean())
    return np.abs(err).mean(), err.mean(), share, meta_roi, rhat, level


def evaluate(settings, windows=WINDOWS) -> pd.DataFrame:
    f, X0, y = load(k=0)
    X0 = X0[[c for c in X0 if not c.startswith("trend_cp_")]]
    n = len(f) - HOLDOUT   # training weeks
    rows = []
    for step, name, roi, cal, k, cps, cpr in settings:
        res = [run(X0, y, n + HOLDOUT - w, roi, cal, k, cps, cpr) for w in windows]
        row = {"step": step, "setting": name, "validation_mape": np.mean([r[0] for r in res]),
               **{f"window_{i}_mape": r[0] for i, r in enumerate(res, 1)},
               "bias_%": np.mean([r[1] for r in res]), "media_share_%": np.mean([r[2] for r in res]),
               "meta_roi": np.mean([r[3] for r in res]), "max_rhat": max(r[4] for r in res)}
        rows.append(row)
        for L in LEVEL_WEEKS if step == "1 trend" else ():
            rows.append({"step": "3 level", "setting": f"{name} + level correction ({L} weeks)",
                         "validation_mape": np.mean([r[5][L][0] for r in res]),
                         **{f"window_{i}_mape": r[5][L][0] for i, r in enumerate(res, 1)},
                         "bias_%": np.mean([r[5][L][1] for r in res]), "media_share_%": row["media_share_%"],
                         "meta_roi": row["meta_roi"], "max_rhat": row["max_rhat"]})
        for w, skip, stat in LEVEL_VARIANTS if step == "4 festive" else ():
            rows.append({"step": "4 festive", "setting": "no level correction" if not w else
                         f"level correction ({w} weeks, {stat}{', festive weeks left out' if skip else ', all weeks'})",
                         "validation_mape": np.mean([r[5][(w, skip, stat)][0] for r in res]),
                         **{f"window_{i}_mape": r[5][(w, skip, stat)][0] for i, r in enumerate(res, 1)},
                         "bias_%": np.mean([r[5][(w, skip, stat)][1] for r in res]), "media_share_%": row["media_share_%"],
                         "meta_roi": row["meta_roi"], "max_rhat": row["max_rhat"]})
        if step == "4 festive":
            rows.remove(row)
        print({k_: (round(v, 2) if isinstance(v, float) else v) for k_, v in row.items()}, flush=True)
    return pd.DataFrame(rows).round(2)


def main() -> None:
    steps = sys.argv[1:] or ["trend", "roi", "festive"]
    parts = [evaluate({"trend": TREND, "roi": ROI, "festive": LEVEL}[s], WINDOWS_5 if s == "festive" else WINDOWS)
             for s in steps]
    out = DOCS / "model_selection.csv"
    old = pd.read_csv(out) if out.exists() and len(steps) == 1 and "step" in pd.read_csv(out) else None
    table = pd.concat(parts, ignore_index=True)
    if old is not None:   # keep the other step's rows
        table = pd.concat([old[~old["step"].isin(table["step"])], table], ignore_index=True).sort_values("step", kind="stable")
    DOCS.mkdir(parents=True, exist_ok=True)
    table.to_csv(out, index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
