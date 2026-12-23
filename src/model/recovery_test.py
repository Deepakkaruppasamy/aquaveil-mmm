"""Parameter recovery test: can the model find channel ROIs that we know?

Fake weekly sales are made with the model's own structure (adstock, saturation, controls, noise) and known
parameters, using the real spend and control data of the 170 training weeks. The model is then fitted to the fake
sales from scratch, with the same priors, and its ROI estimates are compared with the true ROIs.

  Scenario A "like the fitted model": the true parameters are the fitted model's posterior means.
  Scenario B "different ROIs": the same, but channel effects are changed (Shopping and PMax x0.5, Facebook x1.5,
             Instagram x2, Search x2.5), so the truth is far from what the priors and the real data suggest.

The lift calibration is switched off here (the Meta lift test describes the real data, not the fake data), so the
test is harder than the real model's situation. A channel passes when its true ROI is inside the 90% interval.

Usage (after make train): make recovery  (about 3 minutes) -> docs/model/recovery_test.csv, recovery_summary.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mmm_config import CHANNELS, DOCS, L_MAX, LABEL, OFFLINE, SEED  # noqa: E402
from train_mmm import MODEL_FILE, build, load  # noqa: E402

warnings.filterwarnings("ignore")
FAST = {"chains": 4, "draws": 500, "tune": 1000, "target_accept": 0.95, "cores": 2, "random_seed": 1}
SCENARIOS = {"A: like the fitted model": {},
             "B: different ROIs": {"google_shopping": 0.5, "google_pmax": 0.5, "meta_facebook": 1.5, "meta_instagram": 2.0,
                                   "google_search": 2.5}}


def channel_response(x: np.ndarray, alpha, lam, beta) -> np.ndarray:
    """Model's channel effect (scaled units): normalised geometric adstock (L_MAX weeks), then logistic saturation.
    Same formula as PyMC-Marketing (checked against the fitted model's channel_contribution)."""
    w = np.asarray(alpha)[None, :] ** np.arange(L_MAX)[:, None]
    w = w / w.sum(axis=0)
    ad = np.zeros_like(x)
    for lag in range(L_MAX):
        ad[lag:] += w[lag] * x[:len(x) - lag]
    return np.asarray(beta) * (1 - np.exp(-np.asarray(lam) * ad)) / (1 + np.exp(-np.asarray(lam) * ad))


def true_sales(fitted, X_train, factors, rng):
    """Fake sales (₹) and true channel contributions (₹): the fitted model's posterior-mean parameters, with each
    channel's effect size multiplied by its factor, plus the posterior-mean baseline and noise."""
    post = fitted.idata["posterior"].to_dataset()
    cd = fitted.idata["constant_data"].to_dataset()
    scale = float(cd["target_scale"])
    mean = lambda v: post[v].mean(("chain", "draw"))
    p = {v: mean(v).to_series()[CHANNELS].to_numpy() for v in ("adstock_alpha", "saturation_lam", "saturation_beta")}
    beta = p["saturation_beta"] * np.array([factors.get(c, 1.0) for c in CHANNELS])
    x = X_train[CHANNELS].to_numpy() / cd["channel_scale"].to_series()[CHANNELS].to_numpy()
    ch = channel_response(x, p["adstock_alpha"], p["saturation_lam"], beta)
    base = mean("control_contribution").sum("control").to_numpy() + float(mean("intercept_contribution"))
    y = base + ch.sum(1) + rng.normal(0, float(mean("y_sigma")), len(base))
    return y * scale, ch * scale


def main() -> None:
    from pymc_marketing.mmm import MMM
    f, X, y = load()
    tr = (f["split"] == "train").to_numpy()
    Xt = X[tr].reset_index(drop=True)
    fitted = MMM.load(str(MODEL_FILE))
    spend = Xt[CHANNELS].sum().to_numpy()
    rng = np.random.default_rng(SEED)
    rows, summary = [], []
    for name, factors in SCENARIOS.items():
        y_fake, ch_true = true_sales(fitted, Xt, factors, rng)
        y_fake = pd.Series(y_fake, name="y")
        mmm, _ = build(Xt, y_fake, calibrate=False)
        mmm.fit(Xt, y_fake, progressbar=False, **FAST)
        p = mmm.idata["posterior"].to_dataset()
        s2 = float(mmm.idata["constant_data"].to_dataset()["target_scale"])
        est = p["channel_contribution"].sum("date").stack(s=("chain", "draw")).transpose("s", "channel").to_numpy() * s2
        roi = est / spend
        true_roi = ch_true.sum(0) / spend
        for i, c in enumerate(CHANNELS):
            lo, hi = np.percentile(roi[:, i], [5, 95])
            rows.append({"scenario": name, "channel": LABEL[c], "synthetic": c in OFFLINE, "true_roi": true_roi[i],
                         "estimated_roi": roi[:, i].mean(), "low_90": lo, "high_90": hi,
                         "inside_90": bool(lo <= true_roi[i] <= hi),
                         "error_%": (roi[:, i].mean() / true_roi[i] - 1) * 100 if true_roi[i] > 0 else np.nan})
        est_share = (p["channel_contribution"].sum(("date", "channel")) / p["mu"].sum("date")).stack(s=("chain", "draw")).to_numpy() * 100
        true_share = ch_true.sum() / y_fake.sum() * 100
        r = pd.DataFrame(rows)[lambda d: d.scenario == name]
        real = r[~r.synthetic]
        summary.append({"scenario": name, "channels_inside_90": f"{int(r.inside_90.sum())} of {len(r)}",
                        "real_channels_inside_90": f"{int(real.inside_90.sum())} of {len(real)}",
                        "median_abs_error_real_channels_%": float(real["error_%"].abs().median()),
                        "true_media_share_%": true_share, "estimated_media_share_%": float(np.median(est_share)),
                        "media_share_low_90": float(np.percentile(est_share, 5)),
                        "media_share_high_90": float(np.percentile(est_share, 95))})
        print(r.round(2).to_string(index=False), flush=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(rows).round(3).to_csv(DOCS / "recovery_test.csv", index=False)
    pd.DataFrame(summary).round(2).to_csv(DOCS / "recovery_summary.csv", index=False)
    print(pd.DataFrame(summary).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
