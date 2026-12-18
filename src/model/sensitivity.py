"""Prior sensitivity: how much do the channel ROIs depend on our assumptions (priors)?

The model is refitted on the 170 training weeks with one assumption changed at a time; everything else stays as in
mmm_config.py. If a channel's ROI hardly moves, it is driven by the data; if it moves a lot, it mostly reflects the
assumption, and a lift test is the way to pin it down.

  base                  final settings (ROI prior 3.0, lift calibration, EDA adstock priors)
  ROI prior 2.0 / 5.0   weaker / stronger expected ROI
  wide adstock priors   carry-over priors with the same mean but 4x less certainty
  no lift calibration   Meta lift test not used
  synthetic not shrunk  TV, Outdoor and Sampling get the same ROI prior as the online channels

Reported per channel:
  roi_prior_effect_%   ROI change from ROI prior 2.0 to 5.0, as % of the base ROI (how much the level follows the prior)
  other_assumptions_%  largest − smallest ROI over base, wide adstock, no lift and synthetic not shrunk, as % of base
  rank_range           the channel's ROI rank among the 5 online channels, lowest to highest over all 6 settings

Usage (after make features): make sensitivity  (about 5 minutes) -> docs/model/prior_sensitivity.csv
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mmm_config import CHANNELS, DOCS, LABEL, META, OFFLINE  # noqa: E402
from train_mmm import build, load  # noqa: E402

warnings.filterwarnings("ignore")
FAST = {"chains": 4, "draws": 500, "tune": 1000, "target_accept": 0.95, "cores": 2, "random_seed": 1}
SETTINGS = {"base": {}, "ROI prior 2.0": {"roi_prior": 2.0}, "ROI prior 5.0": {"roi_prior": 5.0},
            "wide adstock priors": {"adstock_strength": 0.25}, "no lift calibration": {"calibrate": False},
            "synthetic not shrunk": {"synthetic_shrink": 1.0}}


def main() -> None:
    f, X, y = load()
    tr = (f["split"] == "train").to_numpy()
    Xt, yt = X[tr], y[tr]
    spend = Xt[CHANNELS].sum().to_numpy()
    roi, extra = {}, {}
    for name, kw in SETTINGS.items():
        mmm, _ = build(Xt, yt, **kw)
        mmm.fit(Xt, yt, progressbar=False, **FAST)
        post = mmm.idata["posterior"].to_dataset()
        scale = float(mmm.idata["constant_data"].to_dataset()["target_scale"])
        contrib = post["channel_contribution"].sum("date").mean(("chain", "draw")).to_series()[CHANNELS].to_numpy() * scale
        roi[name] = contrib / spend
        meta = [CHANNELS.index(c) for c in META]
        extra[name] = {"media_share_%": float((post["channel_contribution"].sum(("date", "channel")) /
                                               post["mu"].sum("date")).median()) * 100,
                       "meta_roi": contrib[meta].sum() / spend[meta].sum()}
        print(name, np.round(roi[name], 2), {k: round(v, 2) for k, v in extra[name].items()}, flush=True)
    t = pd.DataFrame(roi, index=CHANNELS)
    t["roi_prior_effect_%"] = (t["ROI prior 5.0"] - t["ROI prior 2.0"]) / t["base"] * 100
    other = t[["base", "wide adstock priors", "no lift calibration", "synthetic not shrunk"]]
    t["other_assumptions_%"] = (other.max(axis=1) - other.min(axis=1)) / t["base"] * 100
    ranks = t.loc[[c for c in CHANNELS if c not in OFFLINE], list(SETTINGS)].rank(ascending=False).astype(int)
    t["rank_range"] = [f"{ranks.loc[c].min()}–{ranks.loc[c].max()}" if c in ranks.index else "synthetic" for c in CHANNELS]
    t.index = [LABEL[c] for c in CHANNELS]
    t = pd.concat([t, pd.DataFrame(extra).rename(index={"media_share_%": "media share %", "meta_roi": "Meta ROI"})])
    DOCS.mkdir(parents=True, exist_ok=True)
    t.round(2).to_csv(DOCS / "prior_sensitivity.csv", index_label="channel")
    print(t.round(2).to_string())


if __name__ == "__main__":
    main()
