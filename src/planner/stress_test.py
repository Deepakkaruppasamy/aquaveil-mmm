"""Phase 6: is the recommended plan still good when the model is a little wrong? Two tests of the planner.

Test 1, other assumptions: the model is fitted again with one starting assumption changed at a time (the 6 settings of
  src/model/sensitivity.py). The plans made with the final model are then judged by each of these models.
Test 2, known truth: 12 sets of fake sales are made with the real spend and controls and with true media effects that we
  know (12 random draws of the fitted model). For each set, a new model is fitted from scratch, the planner makes its
  plans with that model, and we calculate what the plans really bring. The lift test is not used here, because it
  describes the real data. The test assumes that the model's structure is right; it cannot prove that for the real market.

Usage (after make train and make export-model): make stress-test  (about 10 minutes)
Output: docs/planner/stress_assumptions.csv, docs/planner/stress_known_truth.csv (shown in the planner report: make plan)
"""
import sys
import warnings
from dataclasses import replace
from pathlib import Path

import numpy as np
import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent), str(Path(__file__).resolve().parents[1] / "model")]
warnings.filterwarnings("ignore")
from mmm_config import CHANNELS  # noqa: E402
from planner import CR, GOALS, Planner  # noqa: E402
from recovery_test import channel_response  # noqa: E402
from response import ResponseModel  # noqa: E402
from sensitivity import FAST, SETTINGS  # noqa: E402
from train_mmm import MODEL_FILE, build, load  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "planner"
WORLDS, SEED = 12, 7
PARAMS = {"alpha": "adstock_alpha", "lam": "saturation_lam", "beta": "saturation_beta"}


def effects_of(mmm, final: ResponseModel) -> ResponseModel:
    """The media effects of another fitted model, with the same spend history."""
    post, const = mmm.idata["posterior"].to_dataset(), mmm.idata["constant_data"].to_dataset()
    draws = {k: post[v].stack(s=("chain", "draw")).transpose("s", "channel").sel(channel=CHANNELS).to_numpy() for k, v in PARAMS.items()}
    return replace(final, **draws, channel_scale=const["channel_scale"].sel(channel=CHANNELS).to_numpy().astype(float),
                   target_scale=float(const["target_scale"]))


def gain(judge: ResponseModel, plan) -> np.ndarray:
    """Extra sales of a plan compared with the current plan, ₹ crore, according to another model."""
    now = judge.spend[-52:]
    return (judge.plan_sales(now * plan.multiplier).sum(1) - judge.plan_sales(now).sum(1)) / CR


def other_assumptions(final: ResponseModel, Xt, yt) -> pd.DataFrame:
    p = Planner(final)
    plans = {g: p.recommend(goal=g) for g in GOALS}
    rows = []
    for name, kw in SETTINGS.items():
        mmm, _ = build(Xt, yt, **kw)
        mmm.fit(Xt, yt, progressbar=False, **FAST)
        judge, row = effects_of(mmm, final), {"assumption": "same as the final model" if name == "base" else name}
        for g, plan in plans.items():
            d = gain(judge, plan)
            row |= {f"{g}_gain_cr": d.mean(), f"{g}_chance_better_%": (d > 0).mean() * 100}
        rows.append(row)
        print({k: v if isinstance(v, str) else round(float(v), 1) for k, v in row.items()}, flush=True)
    return pd.DataFrame(rows)


def known_truth(final: ResponseModel, Xt) -> pd.DataFrame:
    from pymc_marketing.mmm import MMM
    fitted = MMM.load(str(MODEL_FILE))
    post = fitted.idata["posterior"].to_dataset().stack(s=("chain", "draw"))
    rng = np.random.default_rng(SEED)
    x = Xt[CHANNELS].to_numpy() / final.channel_scale
    rows = []
    for w, k in enumerate(rng.choice(post.sizes["s"], WORLDS, replace=False), start=1):
        true = post.isel(s=int(k))
        effect = {a: true[v].sel(channel=CHANNELS).to_numpy() for a, v in PARAMS.items()}
        base = true["control_contribution"].sum("control").to_numpy() + float(true["intercept_contribution"])
        noise = rng.normal(0, float(true["y_sigma"]), len(base))
        sales = pd.Series((base + channel_response(x, **effect).sum(1) + noise) * final.target_scale, name="y")
        mmm, _ = build(Xt, sales, calibrate=False)
        mmm.fit(Xt, sales, progressbar=False, **FAST)
        planner = Planner(effects_of(mmm, final))
        truth = replace(final, **{a: v[None].astype(float) for a, v in effect.items()})
        row = {"test": w}
        for g in GOALS:
            plan = planner.recommend(goal=g)
            row |= {f"{g}_expected_cr": plan.gain.mean() / CR, f"{g}_true_gain_cr": float(gain(truth, plan)[0])}
        row["best_possible_cr"] = float(gain(truth, Planner(truth).recommend())[0])
        rows.append(row)
        print({a: round(float(b), 1) for a, b in row.items()}, flush=True)
    return pd.DataFrame(rows)


def main() -> None:
    f, X, y = load()
    train = (f["split"] == "train").to_numpy()
    Xt, yt = X[train].reset_index(drop=True), y[train].reset_index(drop=True)
    final = ResponseModel.load()
    OUT.mkdir(parents=True, exist_ok=True)
    a = other_assumptions(final, Xt, yt)
    a.round(1).to_csv(OUT / "stress_assumptions.csv", index=False)
    b = known_truth(final, Xt)
    b.round(1).to_csv(OUT / "stress_known_truth.csv", index=False)
    print(a.round(1).to_string(index=False), b.round(1).to_string(index=False), sep="\n")


if __name__ == "__main__":
    main()
