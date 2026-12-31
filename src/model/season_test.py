"""How much do the results depend on the Indian season? The model on three versions of the same data.

  current     sales and online ads both have the assumed Indian season (the live model's data and settings)
  sales_only  the sales have the Indian season, the online ads stay in their original weeks
  original    original sales and online ads; Black Friday and the Indian festivals are only 0/1 inputs

The original data is built in a temporary folder (INDIAN_SEASON=off). Nothing of the live model or its data changes.
The original version uses the settings chosen for that data on 23 December: straight-line trend, level correction over
8 weeks without festive weeks (its very large Black Friday peaks make a bending trend unstable).

Usage (after make dataset, make features and make lift): make season-test  (about 15 minutes)
  -> docs/model/season_test.csv, season_test_events.csv, season_test.md
"""
import os
import shutil
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src" / "model"), str(ROOT / "src" / "data")]
import indian_season as I  # noqa: E402
import mmm_config as C  # noqa: E402

FESTIVALS = list(C.EVENTS)
WESTERN = ["black_friday_week", "week_after_black_friday", "weeks_before_black_friday"]
VERSIONS = {        # name: (event inputs, trend bends, (level correction weeks, skip festive weeks))
    "current": (FESTIVALS, C.TREND_CHANGEPOINTS, (C.LEVEL_CORRECTION_WEEKS, C.LEVEL_SKIP_FESTIVE)),
    "sales_only": (FESTIVALS, C.TREND_CHANGEPOINTS, (C.LEVEL_CORRECTION_WEEKS, C.LEVEL_SKIP_FESTIVE)),
    "original": (WESTERN + FESTIVALS, 0, (8, True)),
}
NAMES = {"current": "Sales and ads moved (live model)", "sales_only": "Only sales moved", "original": "Original sales and ads"}
EVENT_NAMES = {"black_friday_week": "Black Friday week", "week_after_black_friday": "Week after Black Friday",
               "weeks_before_black_friday": "Two weeks before Black Friday", "festive_buildup": "Festive build-up (2 to 3 weeks before Diwali week)",
               "pre_diwali_week": "Week before Diwali week", "diwali_week": "Diwali week", "small_festival_week": "Small festivals"}


def original_features() -> pd.DataFrame:
    """The feature table without the Indian season, built in a temporary copy of the project's scripts."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        shutil.copytree(ROOT / "src", tmp / "src", ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(ROOT / "docs" / "features", tmp / "docs" / "features")
        shutil.copytree(ROOT / "data", tmp / "data")
        env = {**os.environ, "INDIAN_SEASON": "off"}
        for step in ("build_tables", "build_external", "generate_synthetic", "build_dataset"):
            subprocess.run([sys.executable, f"{step}.py"], cwd=tmp / "src" / "data", env=env, check=True, stdout=subprocess.DEVNULL)
        subprocess.run([sys.executable, "src/features/build_features.py"], cwd=tmp, env=env, check=True, stdout=subprocess.DEVNULL)
        f = pd.read_csv(tmp / C.FEATURES.relative_to(ROOT), parse_dates=["week_start_date"])
    week, friday = pd.Timedelta(weeks=1), [I.black_friday_week(y) for y in range(2020, 2025)]
    f["black_friday_week"] = f["week_start_date"].isin(friday).astype(int)
    f["week_after_black_friday"] = f["week_start_date"].isin([d + week for d in friday]).astype(int)
    f["weeks_before_black_friday"] = f["week_start_date"].isin([d - k * week for d in friday for k in (1, 2)]).astype(int)
    return f


def run(name: str, f: pd.DataFrame) -> tuple[dict, list[dict]]:
    import arviz as az
    import backtest_mmm as B
    import metrics as M
    import train_mmm as T
    events, k, (weeks, skip) = VERSIONS[name]
    controls = C.CALENDAR + events + C.PROMOS + C.PRICE + C.USE_CASE_CONTROLS
    T.CONTROLS[:] = controls                                       # train_mmm builds the model from this list
    T.CONTROL_SIGMA.update({e: 1.0 for e in events})
    n, y = int((f["split"] == "train").sum()), f["net_sales"].astype(float).rename("y")
    X0 = f[["week_start_date", *C.CHANNELS, *controls]]
    festive = (f[events].sum(axis=1) > 0).to_numpy()

    def forecast(end: int, sampler: dict):
        X = T.add_changepoints(X0, end, k) if k else X0
        mmm, _ = T.build(X.iloc[:end], y.iloc[:end], k=k)
        mmm.fit(X.iloc[:end], y.iloc[:end], progressbar=False, **sampler)
        post, scale = mmm.idata["posterior"].to_dataset(), float(mmm.idata["constant_data"].to_dataset()["target_scale"])
        draws = mmm.sample_posterior_predictive(X.iloc[end:end + 12], extend_idata=False, include_last_observations=True, combined=True,
                                                progressbar=False, random_seed=1)["y"].to_numpy()
        point = draws.mean(axis=1 if draws.shape[0] == 12 else 0) * (scale if draws.mean() < 10 else 1)
        miss = y.iloc[:end].to_numpy() - post["mu"].mean(("chain", "draw")).to_numpy() * scale
        shift, actual = T.residual_level(miss, festive[:end], weeks, skip), y.iloc[end:end + 12].to_numpy()
        mape = [float(np.mean(np.abs(p / actual - 1)) * 100) for p in (point + shift, point)]
        naive = {g: float(np.mean(np.abs(p / actual - 1)) * 100) for g, p in M.naive_forecasts(y.iloc[:end], 12).items()}
        return mape, naive, post, scale

    (last, last_plain), last_naive, post, scale = forecast(n, C.SAMPLER)
    effect = post["channel_contribution"].stack(s=("chain", "draw")).transpose("s", "date", "channel").to_numpy().sum(1) * scale
    spend, meta, shop = f.loc[:n - 1, C.CHANNELS].to_numpy().sum(0), [C.CHANNELS.index(c) for c in C.META], C.CHANNELS.index("google_shopping")
    share = effect.sum(1) / y.iloc[:n].sum() * 100
    five = [forecast(len(f) - w, B.FAST)[:2] for w in B.CUTOFFS]
    naive = pd.DataFrame([x[1] for x in five]).mean()
    row = {"version": name, "media_share_%": share.mean(), "media_low_90_%": np.percentile(share, 5), "media_high_90_%": np.percentile(share, 95),
           "non_media_share_%": 100 - share.mean(), "shopping_roi": (effect[:, shop] / spend[shop]).mean(),
           "meta_roi": (effect[:, meta].sum(1) / spend[meta].sum()).mean(), "last_12_MAPE_%": last, "last_12_MAPE_without_correction_%": last_plain,
           "last_12_best_simple_%": min(last_naive.values()), "backtest_MAPE_%": np.mean([x[0][0] for x in five]),
           "backtest_MAPE_without_correction_%": np.mean([x[0][1] for x in five]), "backtest_best_simple_%": naive.min(),
           "max_rhat": float(az.rhat(post[["gamma_control", "saturation_beta", "saturation_lam", "adstock_alpha"]]).to_array().max())}
    gamma = post["gamma_control"].stack(s=("chain", "draw")).transpose("s", "control")
    size = [(e, gamma.sel(control=e).to_numpy() * scale / np.median(y.iloc[:n]) * 100) for e in events]
    return row, [{"version": name, "weeks": e, "effect_%": g.mean(), "low_90_%": np.percentile(g, 5), "high_90_%": np.percentile(g, 95)} for e, g in size]


def report(t: pd.DataFrame, e: pd.DataFrame) -> None:
    v = {r["version"]: r for r in t.to_dict("records")}
    cols = [v[k] for k in VERSIONS]
    line = lambda label, fmt: f"| {label} | " + " | ".join(fmt(r) for r in cols) + " |"
    pct = lambda key: lambda r: f"{r[key]:.1f}%"
    c, o = v["current"], v["original"]
    signed = lambda x: f"{x:+.0f}%" if round(x) else "0%"
    out = ["# Test: how much do the results depend on the Indian season?", "", "Generated by `src/model/season_test.py` (`make season-test`).", "",
           "**Question:** the live model's data has an assumed Indian season ([note](../data/indian_season.md)): the Black Friday peak was moved to Diwali week and made "
           "smaller, and the online ads moved with the sales. How do the results change without it?", "",
           f"**Answer:** a lot. Ads bring {c['media_share_%']:.0f}% of sales in the live model and {o['media_share_%']:.0f}% with the original sales and ads. "
           "The channel results of the live model must be shown together with this comparison.", "",
           "## 1. The three versions", "", "| | " + " | ".join(NAMES.values()) + " |", "|---|---|---|---|",
           line("**Sales from media (ads)**", lambda r: f"**{r['media_share_%']:.0f}%** ({r['media_low_90_%']:.0f}–{r['media_high_90_%']:.0f}%)"),
           line("**Sales from non-media**", lambda r: f"**{r['non_media_share_%']:.0f}%**"),
           line("Shopping ROI", lambda r: f"{r['shopping_roi']:.1f}"), line("Meta ROI (lift test 1.86)", lambda r: f"{r['meta_roi']:.1f}"),
           line("MAPE, last 12 weeks, with level correction", pct("last_12_MAPE_%")), line("MAPE, last 12 weeks, without it", pct("last_12_MAPE_without_correction_%")),
           line("Best simple forecast, last 12 weeks", pct("last_12_best_simple_%")), line("Backtest MAPE, with level correction", pct("backtest_MAPE_%")),
           line("Backtest MAPE, without it", pct("backtest_MAPE_without_correction_%")), line("Best simple forecast, backtest", pct("backtest_best_simple_%")), "",
           "Non-media is everything except ads: normal demand, trend, yearly season, festivals, offers, price and the synthetic controls. Ranges are 90%. Each version is a new training run, so small differences from the live model (Shopping 8.0) are normal.", "",
           "## 2. What the model finds in the special weeks of the original data", "",
           "Change against a usual week, without the effect of ads. The model gets only the dates, not the size.", "", "| Weeks | Effect | 90% range |", "|---|---|---|"]
    out += [f"| {EVENT_NAMES[r['weeks']]} | {signed(r['effect_%'])} | {r['low_90_%']:+.0f}% to {r['high_90_%']:+.0f}% |" for r in e[e["version"] == "original"].to_dict("records")]
    out += ["", "## 3. What this means", "",
            "- **The season change is an assumption, not something the model learnt.** In the original data the peak is Black Friday week, because the source brands are mostly Western. There is no increase around Diwali.",
            "- **Moving the ads with the sales makes the ads look stronger.** The money is the same in all versions; only the weeks and the size of the peaks differ.",
            "- **Moving only the sales is not a solution.** The ads then peak in November and the sales in October, so the ad effect comes out too low.",
            "- **A lower forecast error does not prove better ad results.** The sales without large peaks are easier to forecast: the best simple forecast improves too.",
            "- The versions also differ in the trend and level-correction settings (each data version uses the settings chosen for it), so a part of the difference comes from the settings.",
            "- The settings of the live model were chosen on earlier weeks, but the last 12 weeks had been looked at once before. They are not a completely untouched test.", ""]
    (C.DOCS / "season_test.md").write_text("\n".join(out), encoding="utf-8")


def main() -> None:
    warnings.filterwarnings("ignore")
    spend = {f"spend_{c}": c for c in C.CHANNELS}
    current, original = [f.rename(columns=spend) for f in (pd.read_csv(C.FEATURES, parse_dates=["week_start_date"]), original_features())]
    data = {"current": current, "sales_only": current.assign(**{c: original[c].to_numpy() for c in C.ONLINE}), "original": original}
    rows, events = [], []
    for name in VERSIONS:
        row, ev = run(name, data[name])
        rows.append(row), events.extend(ev)
        print({k: round(x, 2) if isinstance(x, float) else x for k, x in row.items()}, flush=True)
    t, e = pd.DataFrame(rows).round(3), pd.DataFrame(events).round(2)
    t.to_csv(C.DOCS / "season_test.csv", index=False)
    e.to_csv(C.DOCS / "season_test_events.csv", index=False)
    report(t, e)


if __name__ == "__main__":
    main()
