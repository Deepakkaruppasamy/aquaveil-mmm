"""Phase 5: evaluate the fitted MMM against the success criteria and write docs/model/model_evaluation.md.

  1. Convergence: R-hat ≤ 1.01, bulk and tail ESS ≥ 400, no divergences, BFMI ≥ 0.3
  2. Forecast: MAPE ≤ 10% on the last 12 weeks (holdout, never used in fitting)
  3. Contributions add up to the fitted sales (baseline + channels)
  4. ROI consistent with the lift test: Meta (Facebook + Instagram) ROI inside the lift test's 90% range
Also reports accuracy (MAPE, WAPE, accuracy, bias, MAE, RMSE, R², interval coverage) on the training and holdout
weeks, and compares the holdout forecast with naive forecasts (metrics.py).

Usage (after make train): make evaluate-model (exit code 1 if a criterion fails)
"""
import sys
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import accuracy_table, naive_forecasts  # noqa: E402
from mmm_config import CHANNELS, DOCS, LABEL, LEVEL_CORRECTION_WEEKS, LIFT, OFFLINE  # noqa: E402
from train_mmm import MODEL_FILE, level_shift, load  # noqa: E402

warnings.filterwarnings("ignore")
import arviz as az  # noqa: E402
from pymc_marketing.mmm import MMM  # noqa: E402

CR = 1e7
PARAMS = ["adstock_alpha", "saturation_lam", "saturation_beta", "gamma_control", "intercept_contribution", "y_sigma"]


def mape(pred, actual):
    return float(np.mean(np.abs(pred - actual) / actual) * 100)


def draws(da, *dims):
    """Stack chain and draw into one 'sample' dimension, return numpy (samples, ...)."""
    return da.stack(sample=("chain", "draw")).transpose("sample", *dims).to_numpy()


def main() -> None:
    f, X, y = load()
    tr, ho = (f["split"] == "train").to_numpy(), (f["split"] == "holdout").to_numpy()
    mmm = MMM.load(str(MODEL_FILE))
    idata = mmm.idata
    post = idata["posterior"].to_dataset()
    scale = float(idata["constant_data"].to_dataset()["target_scale"])
    results, sections = [], []

    def check(group, name, ok, detail=""):
        results.append((group, name, "Pass" if ok else "FAIL", detail))

    # 1. Convergence
    summ = az.summary(idata, var_names=PARAMS)
    n_div = int(idata["sample_stats"].to_dataset()["diverging"].sum())
    energy = idata["sample_stats"].to_dataset()["energy"].transpose("chain", "draw").to_numpy()
    bfmi = (np.diff(energy, axis=1) ** 2).mean(axis=1) / energy.var(axis=1)     # BFMI per chain
    check("Convergence", "R-hat ≤ 1.01 for every parameter", float(summ["r_hat"].max()) <= 1.01,
          f"largest {summ['r_hat'].max():.3f} ({len(summ)} parameters)")
    check("Convergence", "Bulk and tail ESS ≥ 400", float(summ[["ess_bulk", "ess_tail"]].min().min()) >= 400,
          f"smallest bulk {summ['ess_bulk'].min():.0f}, tail {summ['ess_tail'].min():.0f}")
    check("Convergence", "No divergent transitions", n_div == 0, f"{n_div} of {post.sizes['chain'] * post.sizes['draw']} draws")
    check("Convergence", "BFMI ≥ 0.3 in every chain", bool((bfmi >= 0.3).all()), ", ".join(f"{b:.2f}" for b in bfmi))

    # 2. Fit and forecast
    actual = y.to_numpy()
    fit = draws(idata["posterior_predictive"].to_dataset()["y"], "date")
    fit_scale = scale if fit.mean() < 10 else 1.0            # predictive draws may be on the scaled target
    fit_mean = fit.mean(axis=0) * fit_scale
    resid = actual[tr] - fit_mean
    r2 = 1 - (resid ** 2).sum() / ((actual[tr] - actual[tr].mean()) ** 2).sum()
    ppc = mmm.sample_posterior_predictive(X[ho], extend_idata=False, include_last_observations=True,
                                          combined=True, progressbar=False, random_seed=1)
    hd = ppc["y"].transpose("sample", ...).to_numpy() if "sample" in ppc["y"].dims else draws(ppc["y"], "date")
    hd = hd * (scale if hd.mean() < 10 else 1.0)
    raw = hd.mean(axis=0)                                    # model forecast before the level correction
    shift = level_shift(mmm, X[tr], y[tr])
    hd = hd + shift
    h_mean, lo, hi = hd.mean(axis=0), np.percentile(hd, 5, axis=0), np.percentile(hd, 95, axis=0)
    hold_mape = mape(h_mean, actual[ho])
    cover = float(((actual[ho] >= lo) & (actual[ho] <= hi)).mean() * 100)
    bf = f.loc[tr, "pre_diwali_week"].to_numpy() == 1
    check("Forecast", "MAPE ≤ 10% on the last 12 weeks (holdout)", hold_mape <= 10,
          f"{hold_mape:.1f}%" + (f" with level correction ({LEVEL_CORRECTION_WEEKS} weeks, ₹{shift / CR:+.1f} crore a week); "
                                 f"{mape(raw, actual[ho]):.1f}% without" if LEVEL_CORRECTION_WEEKS else ""))
    check("Forecast", "Holdout weeks inside the 90% interval (≥ 75%)", cover >= 75, f"{cover:.0f}% of 12 weeks")
    check("Forecast", "Training fit R² ≥ 0.8", r2 >= 0.8, f"R² {r2:.2f}, training MAPE {mape(fit_mean, actual[tr]):.1f}%, "
          f"Pre-Diwali weeks {mape(fit_mean[bf], actual[tr][bf]):.1f}%")
    pred = pd.DataFrame({"week_start_date": f.loc[ho, "week_start_date"].dt.strftime("%Y-%m-%d"),
                         "actual_cr": actual[ho] / CR, "predicted_cr": h_mean / CR, "low_90_cr": lo / CR, "high_90_cr": hi / CR})
    pred["error_%"] = (pred["predicted_cr"] / pred["actual_cr"] - 1) * 100
    fit_lo, fit_hi = np.percentile(fit, 5, axis=0) * fit_scale, np.percentile(fit, 95, axis=0) * fit_scale
    acc = pd.DataFrame({"training weeks (in-sample)": accuracy_table(actual[tr], fit_mean, fit_lo, fit_hi),
                        "holdout: last 12 weeks": accuracy_table(actual[ho], h_mean, lo, hi)}).T
    # the same error for groups of training weeks: is the model weaker in some of them?
    t = f[tr]
    diwali = (t[["pre_diwali_week", "diwali_week", "festive_buildup"]] != 0).any(axis=1).to_numpy()
    small, year = (t["small_festival_week"] != 0).to_numpy() & ~diwali, t["week_start_date"].dt.year.to_numpy()
    groups = {"All training weeks": np.ones(len(t), bool), "Diwali season": diwali, "Only the week before Diwali": bf, "Small festivals": small,
              "All other weeks": ~diwali & ~small, **{str(y): year == y for y in np.unique(year) if (year == y).sum() >= 26}}
    by_group = pd.DataFrame([{"group": g, "weeks": int(k.sum()), "MAPE_%": mape(fit_mean[k], actual[tr][k]),
                              "bias_%": float((fit_mean[k] / actual[tr][k] - 1).mean() * 100)} for g, k in groups.items()])
    naive = pd.DataFrame({name: accuracy_table(actual[ho], p) for name, p in naive_forecasts(actual[tr], int(ho.sum())).items()}).T
    mmm_rows = {"MMM forecast" + (" + level correction" if LEVEL_CORRECTION_WEEKS else ""): accuracy_table(actual[ho], h_mean)}
    if LEVEL_CORRECTION_WEEKS:
        mmm_rows["MMM forecast without level correction"] = accuracy_table(actual[ho], raw)
    naive = pd.concat([pd.DataFrame(mmm_rows).T, naive])

    # 3. Contributions (training weeks, rupees)
    ch = draws(post["channel_contribution"], "date", "channel") * scale            # (s, t, c)
    ct = draws(post["control_contribution"], "date", "control") * scale
    ic = draws(post["intercept_contribution"]) * scale
    mu = draws(post["mu"], "date") * scale
    base = ct.sum(axis=2) + ic[:, None]
    gap = np.abs((ch.sum(axis=2) + base) - mu).max() / mu.mean()
    check("Contributions", "Baseline + channel contributions = fitted sales (every draw, every week)", gap < 1e-6,
          f"largest gap {gap:.1e} of average weekly sales")
    media_share = ch.sum(axis=(1, 2)) / mu.sum(axis=1) * 100
    total_fit = mu.sum(axis=1).mean()
    check("Contributions", "Media contribution is a plausible share of sales (5–50%)",
          5 <= float(np.median(media_share)) <= 50,
          f"{np.median(media_share):.1f}% (90%: {np.percentile(media_share, 5):.1f}–{np.percentile(media_share, 95):.1f}%) of "
          f"₹{total_fit / CR:,.0f} crore fitted sales; actual ₹{actual[tr].sum() / CR:,.0f} crore")

    # 4. ROI and the lift test
    spend = X.loc[tr, CHANNELS].sum().to_numpy()
    contrib = ch.sum(axis=1)                                                         # (s, c)
    roi = contrib / spend
    roi_tab = pd.DataFrame({"channel": [LABEL[c] for c in CHANNELS],
                            "spend_cr": spend / CR, "contribution_cr": contrib.mean(axis=0) / CR,
                            "contribution_low_90_cr": np.percentile(contrib, 5, axis=0) / CR,
                            "contribution_high_90_cr": np.percentile(contrib, 95, axis=0) / CR,
                            "share_of_spend_%": spend / spend.sum() * 100,
                            "share_of_media_effect_%": contrib.mean(axis=0) / contrib.mean(axis=0).sum() * 100,
                            "roi": roi.mean(axis=0), "roi_low_90": np.percentile(roi, 5, axis=0),
                            "roi_high_90": np.percentile(roi, 95, axis=0),
                            "data": ["synthetic" if c in OFFLINE else "real" for c in CHANNELS]})
    meta = [CHANNELS.index("meta_facebook"), CHANNELS.index("meta_instagram")]
    meta_roi = contrib[:, meta].sum(axis=1) / spend[meta].sum()
    lift = pd.read_csv(LIFT).iloc[0]
    m_mean, m_lo, m_hi = meta_roi.mean(), np.percentile(meta_roi, 5), np.percentile(meta_roi, 95)
    check("Lift test", "Meta (Facebook + Instagram) ROI inside the lift test's 90% range",
          lift["iroas_low_90"] <= m_mean <= lift["iroas_high_90"],
          f"model {m_mean:.2f} (90%: {m_lo:.2f}–{m_hi:.2f}) vs lift test {lift['iroas']:.2f} "
          f"(90%: {lift['iroas_low_90']:.2f} to {lift['iroas_high_90']:.2f})")

    # Parameters
    par = pd.DataFrame({
        "channel": [LABEL[c] for c in CHANNELS],
        "adstock_decay": post["adstock_alpha"].mean(("chain", "draw")).to_numpy(),
        "saturation_lam": post["saturation_lam"].mean(("chain", "draw")).to_numpy(),
        "effect_beta": post["saturation_beta"].mean(("chain", "draw")).to_numpy()})
    ctrl = pd.DataFrame({"control": list(post["gamma_control"].coords["control"].values),
                         "coefficient": post["gamma_control"].mean(("chain", "draw")).to_numpy(),
                         "low_90": post["gamma_control"].quantile(0.05, ("chain", "draw")).to_numpy(),
                         "high_90": post["gamma_control"].quantile(0.95, ("chain", "draw")).to_numpy()})

    DOCS.mkdir(parents=True, exist_ok=True)
    roi_tab.round(3).to_csv(DOCS / "channel_roi.csv", index=False)
    pred.round(3).to_csv(DOCS / "holdout_forecast.csv", index=False)
    summ.round(3).to_csv(DOCS / "convergence_summary.csv")
    par.round(3).to_csv(DOCS / "channel_parameters.csv", index=False)
    ctrl.round(4).to_csv(DOCS / "control_coefficients.csv", index=False)
    acc.round(3).to_csv(DOCS / "accuracy.csv", index_label="data")
    by_group.round(2).to_csv(DOCS / "accuracy_by_group.csv", index=False)
    naive.round(3).to_csv(DOCS / "holdout_vs_naive.csv", index_label="forecast")

    n_fail = sum(r[2] == "FAIL" for r in results)
    fmt = lambda df: "\n".join(["| " + " | ".join(df.columns) + " |", "|" + "---|" * df.shape[1]] +
                               ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)])
    lines = ["# Model evaluation (Phase 5)", "",
             f"Generated by `src/model/evaluate_mmm.py` (`make evaluate-model`) for `{MODEL_FILE.name}`: PyMC-Marketing MMM, "
             f"{len(CHANNELS)} channels (geometric adstock, logistic saturation), {post.sizes['control']} controls, fitted on "
             f"{int(tr.sum())} weeks; holdout {int(ho.sum())} weeks.", "",
             f"**{len(results)} criteria: {len(results) - n_fail} passed, {n_fail} failed.**", "",
             "| Group | Criterion | Result | Detail |", "|---|---|---|---|"]
    lines += [f"| {g} | {c} | {'**FAIL**' if s == 'FAIL' else s} | {d} |" for g, c, s, d in results]
    show = lambda df, label: fmt(df.round(2).reset_index(names=label))
    lines += ["", "## Accuracy", "",
              "MAPE = mean absolute % error per week · WAPE = total absolute error ÷ total sales · accuracy = 100 − WAPE · "
              "bias = mean signed % error (negative = too low) · MAE, RMSE in ₹ crore a week · coverage = weeks inside "
              "the 90% interval.", "", show(acc, "data"), "",
              "### Holdout forecast vs naive forecasts", "",
              "Simple forecasts made from the training weeks only. An MMM is built to split sales by driver, not mainly to "
              "forecast, but its forecast should be close to or better than these.", "", show(naive, "forecast")]
    lines += ["", "## Channel ROI (training weeks)", "",
              "ROI = sales the channel added ÷ its spend (₹ of net sales per ₹ spent). * = synthetic channel.", "",
              fmt(roi_tab.assign(**{c: roi_tab[c].round(2) for c in roi_tab.columns if c not in ("channel", "data")}))]
    lines += ["", "## Holdout forecast (last 12 weeks, ₹ crore)", "",
              fmt(pred.assign(**{c: pred[c].round(1) for c in pred.columns if c != "week_start_date"}))]
    lines += ["", "## Channel parameters (posterior means)", "",
              fmt(par.assign(**{c: par[c].round(3) for c in par.columns if c != "channel"}))]
    lines += ["", "## Control coefficients (scaled target)", "", fmt(ctrl.round(4))]
    (DOCS / "model_evaluation.md").write_text("\n".join(lines) + "\n")
    for g, c, s, d in results:
        print(("PASS " if s == "Pass" else "FAIL ") + c + (f"  ({d})" if d else ""))
    print(roi_tab[["channel", "share_of_spend_%", "share_of_media_effect_%", "roi", "roi_low_90", "roi_high_90"]].round(2).to_string(index=False))
    print(acc.round(2).to_string()); print(naive.round(2).to_string())
    print(f"{len(results)} criteria, {n_fail} failed; report: docs/model/model_evaluation.md")
    if n_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
