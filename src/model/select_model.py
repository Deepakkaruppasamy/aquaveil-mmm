"""Choose the model settings on the validation windows (never on the holdout).

For each setting the model is fitted on the training weeks before a 12-week window and forecasts that window;
two windows inside the training weeks are used (the same ones as the feature selection). Reported per setting:
validation MAPE, media share of sales and Meta ROI (the lift test's 90% range is -1.28 to 4.99).

Usage (after make features): make select-model  (about 5 minutes) -> docs/model/model_selection.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mmm_config import CHANNELS, DOCS, META  # noqa: E402
from train_mmm import build, load  # noqa: E402

warnings.filterwarnings("ignore")
HOLDOUT = 12
FAST = {"chains": 4, "draws": 500, "tune": 1000, "target_accept": 0.95, "cores": 2, "random_seed": 1}
SETTINGS = [("ROI prior 1.5, lift calibration", 1.5, True), ("ROI prior 3.0, lift calibration", 3.0, True),
            ("ROI prior 5.0, lift calibration", 5.0, True), ("ROI prior 8.0, lift calibration", 8.0, True),
            ("ROI prior 3.0, no lift calibration", 3.0, False)]


def run(X, y, cut, roi, calibrate):
    Xt, yt = X.iloc[:cut], y.iloc[:cut]
    mmm, _ = build(Xt, yt, calibrate=calibrate, tvi=False, roi_prior=roi)
    mmm.fit(Xt, yt, progressbar=False, **FAST)
    scale = float(mmm.idata["constant_data"].to_dataset()["target_scale"])
    ppc = mmm.sample_posterior_predictive(X.iloc[cut:cut + HOLDOUT], extend_idata=False, include_last_observations=True,
                                          combined=True, progressbar=False, random_seed=1)
    pred = ppc["y"].transpose("sample", ...).to_numpy()
    pred = pred * (scale if pred.mean() < 10 else 1.0)
    actual = y.iloc[cut:cut + HOLDOUT].to_numpy()
    post = mmm.idata["posterior"].to_dataset()
    share = float((post["channel_contribution"].sum(("date", "channel")) / post["mu"].sum("date")).median()) * 100
    contrib = post["channel_contribution"].sum("date") * scale
    meta_roi = float((contrib.sel(channel=META).sum("channel") / Xt[META].sum().sum()).mean())
    return float(np.mean(np.abs(pred.mean(0) - actual) / actual) * 100), share, meta_roi


def main() -> None:
    f, X, y = load()
    n = len(f)
    rows = []
    for name, roi, calibrate in SETTINGS:
        res = [run(X, y, cut, roi, calibrate) for cut in (n - HOLDOUT - 24, n - HOLDOUT - 12)]
        rows.append({"setting": name, "validation_mape": np.mean([r[0] for r in res]),
                     "window_1_mape": res[0][0], "window_2_mape": res[1][0],
                     "media_share_%": np.mean([r[1] for r in res]), "meta_roi": np.mean([r[2] for r in res])})
        print(rows[-1], flush=True)
    table = pd.DataFrame(rows).round(2)
    DOCS.mkdir(parents=True, exist_ok=True)
    table.to_csv(DOCS / "model_selection.csv", index=False)
    print(table.to_string(index=False))


if __name__ == "__main__":
    main()
