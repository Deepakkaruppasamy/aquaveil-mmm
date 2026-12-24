"""Phase 6: save the part of the fitted model that the planner and the API need to one small file.

Usage (after make train): make export-model   (python src/planner/export_response.py)
Output: models/response_aquaveil_india.npz. The script stops with an error if the small file does not give the same
sales effect as the full model in every draw, week and media input.
"""
import json
import sys
from pathlib import Path

import numpy as np

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "model")]
from mmm_config import CHANNELS, LABEL, OFFLINE  # noqa: E402
from response import RESPONSE_FILE, ResponseModel  # noqa: E402
from train_mmm import MODEL_FILE, load  # noqa: E402
from pymc_marketing.mmm import MMM  # noqa: E402


def main() -> None:
    f, X, y = load()
    train = (f["split"] == "train").to_numpy()
    mmm = MMM.load(str(MODEL_FILE))
    post, const = mmm.idata["posterior"].to_dataset(), mmm.idata["constant_data"].to_dataset()
    assert mmm.adstock.normalize, "response.py expects carry-over weights that add up to 1"
    draws = lambda v: post[v].stack(s=("chain", "draw")).transpose("s", "channel").sel(channel=CHANNELS).to_numpy()
    meta = {"media": CHANNELS, "labels": [LABEL[c] for c in CHANNELS], "synthetic": [c in OFFLINE for c in CHANNELS],
            "l_max": int(mmm.adstock.l_max), "train_weeks": int(train.sum())}
    np.savez_compressed(
        RESPONSE_FILE, alpha=draws("adstock_alpha").astype("float32"), lam=draws("saturation_lam").astype("float32"),
        beta=draws("saturation_beta").astype("float32"), target_scale=float(const["target_scale"]),
        channel_scale=const["channel_scale"].sel(channel=CHANNELS).to_numpy().astype(float),
        spend=X[CHANNELS].to_numpy(float), sales=y.to_numpy(float),
        weeks=f["week_start_date"].dt.strftime("%Y-%m-%d").to_numpy().astype("U10"), meta=json.dumps(meta))

    small = ResponseModel.load()
    ours = small.contributions(small.spend[train])
    full = (post["channel_contribution"].stack(s=("chain", "draw")).transpose("s", "date", "channel")
            .sel(channel=CHANNELS).to_numpy() * float(const["target_scale"]))
    gap = np.abs(ours - full).max() / full.max()
    print(f"{RESPONSE_FILE.name}: {len(small.alpha)} draws, {RESPONSE_FILE.stat().st_size / 1024:.0f} KB; "
          f"largest difference from the full model {gap:.1e} of the largest weekly effect")
    if gap > 1e-5:
        sys.exit("the small file does not match the full model")


if __name__ == "__main__":
    main()
