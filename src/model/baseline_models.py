"""Phase 5: baseline models. Is the Bayesian MMM better than a simple regression?

Two simple models get the same 28 inputs, the same training weeks and the same test weeks as the MMM:
  linear regression   ordinary least squares: every extra ₹1 of an ad adds the same, no carry-over, no saturation
  ridge regression    the same, but large coefficients are held back; its strength is chosen inside the training weeks
Both forecasts get the same level correction as the MMM (mmm_config.py), and are also shown without it.

Run:   python src/model/baseline_models.py   (make baselines, a few seconds, no PyMC needed)
Writes models/baseline_linear_regression.joblib, models/baseline_ridge_regression.joblib,
docs/model/baseline_comparison.csv, baseline_backtest.csv, baseline_channels.csv, baseline_checks.csv, baseline_forecast.csv
and baseline_models.md.
The MMM results are read from docs/model (make evaluate-model, make backtest); the MMM itself is not changed.
"""
import sys
from pathlib import Path

import joblib
import numpy as np
import pandas as pd
from scipy import stats
from sklearn.linear_model import LinearRegression, Ridge
from sklearn.model_selection import GridSearchCV, TimeSeriesSplit
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

sys.path.insert(0, str(Path(__file__).resolve().parent))
from metrics import CR, accuracy_table, naive_forecasts  # noqa: E402
from mmm_config import (CHANNELS, CONTROLS, DOCS, EVENTS, FEATURES, LABEL, LEVEL_CORRECTION_WEEKS, LEVEL_SKIP_FESTIVE, LIFT, META,  # noqa: E402
                        MODEL_DIR)

HORIZON = 12
CUTOFFS = (72, 60, 48, 36, 24)                      # the same five windows as backtest_mmm.py
INPUTS = CHANNELS + CONTROLS
STRENGTHS = np.logspace(-1, 3, 17)                  # ridge: tried inside the training weeks only
NAMES = {"linear": "Linear regression", "ridge": "Ridge regression"}
FILES = {k: MODEL_DIR / f"baseline_{k}_regression.joblib" for k in NAMES}
NAIVE = {"naive: repeat last week": "Simple guess: repeat last week", "naive: average of last 12 weeks": "Simple guess: average of last 12 weeks",
         "naive: same weeks last year": "Simple guess: same weeks last year"}


def load():
    """The 28 inputs (weekly spend in rupees and the 19 controls) and weekly net sales, as in train_mmm.py."""
    f = pd.read_csv(FEATURES, parse_dates=["week_start_date"])
    X = f[[f"spend_{c}" for c in CHANNELS] + CONTROLS].rename(columns={f"spend_{c}": c for c in CHANNELS})
    return f, X[INPUTS], f["net_sales"]


def fit(kind: str, X: pd.DataFrame, y: pd.Series):
    if kind == "linear":
        return make_pipeline(StandardScaler(), LinearRegression()).fit(X, y)
    search = GridSearchCV(make_pipeline(StandardScaler(), Ridge()), {"ridge__alpha": STRENGTHS},
                          cv=TimeSeriesSplit(n_splits=4, test_size=HORIZON), scoring="neg_mean_absolute_percentage_error")
    return search.fit(X, y).best_estimator_


def level(model, X: pd.DataFrame, y: pd.Series) -> float:
    """The level correction of the MMM: the median miss of the last training weeks (train_mmm.residual_level)."""
    calm = ~(X[EVENTS] != 0).any(axis=1).to_numpy() | (not LEVEL_SKIP_FESTIVE)
    return float(np.median((y.to_numpy() - model.predict(X))[calm][-LEVEL_CORRECTION_WEEKS:]))


def rupee_effect(model) -> pd.Series:
    """Change in weekly sales for one more unit of each input (for an ad: ₹ of sales for ₹1 of spend)."""
    return pd.Series(model[-1].coef_ / model[0].scale_, index=INPUTS)


def linear_ranges(X: pd.DataFrame, y: pd.Series, conf: float = 0.90) -> pd.DataFrame:
    """Usual least-squares confidence ranges of the linear regression."""
    A = np.column_stack([np.ones(len(X)), (X - X.mean()) / X.std(ddof=0)])
    b, *_ = np.linalg.lstsq(A, y.to_numpy(), rcond=None)
    free = len(X) - A.shape[1]
    s2 = ((y.to_numpy() - A @ b) ** 2).sum() / free
    half = stats.t.ppf(0.5 + conf / 2, free) * np.sqrt(np.diag(np.linalg.inv(A.T @ A)) * s2)
    unit = X.std(ddof=0).to_numpy()
    return pd.DataFrame({"roi": b[1:] / unit, "low_90": (b - half)[1:] / unit, "high_90": (b + half)[1:] / unit}, index=X.columns)


def md(df: pd.DataFrame) -> str:
    return "\n".join(["| " + " | ".join(df.columns) + " |", "|" + "---|" * df.shape[1]] + ["| " + " | ".join(map(str, r)) + " |" for r in df.itertuples(index=False)])


def main() -> None:
    f, X, y = load()
    n = int((f["split"] == "train").sum())
    test, actual = slice(n, len(f)), y.iloc[n:].to_numpy()

    # 1. Final models: the 170 training weeks, tested on the last 12
    models = {k: fit(k, X.iloc[:n], y.iloc[:n]) for k in NAMES}
    final, without, train_error, forecasts = {}, {}, {}, {}
    for k, m in models.items():
        raw = m.predict(X.iloc[test])
        forecasts[k] = raw + level(m, X.iloc[:n], y.iloc[:n])
        final[k], without[k] = accuracy_table(actual, forecasts[k]), accuracy_table(actual, raw)
        train_error[k] = accuracy_table(y.iloc[:n], m.predict(X.iloc[:n]))
        joblib.dump(m, FILES[k])

    # 2. The five earlier test windows
    rows = []
    for w in CUTOFFS:
        end = len(f) - w
        truth = y.iloc[end:end + HORIZON].to_numpy()
        for k in NAMES:
            m = fit(k, X.iloc[:end], y.iloc[:end])
            raw = m.predict(X.iloc[end:end + HORIZON])
            rows.append({"window": f"{f['week_start_date'].iloc[end]:%Y-%m-%d} to {f['week_start_date'].iloc[end + HORIZON - 1]:%Y-%m-%d}",
                         "model": NAMES[k], **accuracy_table(truth, raw + level(m, X.iloc[:end], y.iloc[:end])),
                         "MAPE_without_correction_%": accuracy_table(truth, raw)["MAPE_%"]})
    back = pd.DataFrame(rows)
    mmm_back = pd.read_csv(DOCS / "backtest.csv")
    mmm_back = mmm_back[mmm_back["forecast"] == "MMM"].set_index("window")["MAPE_%"]
    assert set(mmm_back.index) == set(back["window"]), "the windows differ from backtest_mmm.py"

    # 3. One table with the simple guesses, the regressions and the MMM
    saved = pd.read_csv(DOCS / "holdout_vs_naive.csv").set_index("forecast")
    summary = pd.read_csv(DOCS / "backtest_summary.csv").set_index("forecast")
    acc = pd.read_csv(DOCS / "accuracy.csv").set_index("data")
    table = [{"model": NAIVE[k], "type": "simple guess", "test_12_weeks_MAPE_%": accuracy_table(actual, p)["MAPE_%"],
              "backtest_5_windows_MAPE_%": summary.loc[k, "MAPE_%"]} for k, p in naive_forecasts(y.iloc[:n], HORIZON).items()]
    table += [{"model": NAMES[k], "type": "baseline model", "test_12_weeks_MAPE_%": final[k]["MAPE_%"], "test_without_correction_%": without[k]["MAPE_%"],
               "backtest_5_windows_MAPE_%": back.loc[back["model"] == NAMES[k], "MAPE_%"].mean(),
               "backtest_without_correction_%": back.loc[back["model"] == NAMES[k], "MAPE_without_correction_%"].mean(),
               "training_MAPE_%": train_error[k]["MAPE_%"]} for k in NAMES]
    table += [{"model": "Bayesian MMM", "type": "main model", "test_12_weeks_MAPE_%": saved.loc["MMM forecast + level correction", "MAPE_%"],
               "test_without_correction_%": saved.loc["MMM forecast without level correction", "MAPE_%"],
               "backtest_5_windows_MAPE_%": summary.loc["MMM", "MAPE_%"], "training_MAPE_%": acc.loc["training weeks (in-sample)", "MAPE_%"]}]
    table = pd.DataFrame(table)

    # 4. ₹ of sales for ₹1 of ads in each model
    ols = linear_ranges(X.iloc[:n], y.iloc[:n]).loc[CHANNELS]
    mmm = pd.read_csv(DOCS / "channel_roi.csv").set_index("channel")
    ch = pd.DataFrame({"channel": [LABEL[c] for c in CHANNELS], "linear_roi": ols["roi"].to_numpy(), "linear_low_90": ols["low_90"].to_numpy(),
                       "linear_high_90": ols["high_90"].to_numpy(), "ridge_roi": rupee_effect(models["ridge"])[CHANNELS].to_numpy()})
    ch = ch.join(mmm[["roi", "roi_low_90", "roi_high_90"]].add_prefix("mmm_"), on="channel")
    spend, sales, mmm_media = X.iloc[:n][CHANNELS].sum(), y.iloc[:n].sum(), mmm["contribution_cr"].set_axis(CHANNELS) * CR
    checks = []
    for name, added in [*((NAMES[k], rupee_effect(models[k])[CHANNELS] * spend) for k in NAMES), ("Bayesian MMM", mmm_media)]:
        checks.append({"model": name, "meta_roi": added[META].sum() / spend[META].sum(), "ads_share_of_sales_%": added.sum() / sales * 100,
                       "negative_channels": int((added < 0).sum())})
    checks = pd.DataFrame(checks)
    fc = pd.DataFrame({"week_start_date": f["week_start_date"].iloc[test].dt.strftime("%Y-%m-%d"), "actual_cr": actual / CR,
                       **{f"{k}_cr": p / CR for k, p in forecasts.items()}, "mmm_cr": pd.read_csv(DOCS / "holdout_forecast.csv")["predicted_cr"].to_numpy()})
    table.round(2).to_csv(DOCS / "baseline_comparison.csv", index=False)
    back.round(3).to_csv(DOCS / "baseline_backtest.csv", index=False)
    ch.round(3).to_csv(DOCS / "baseline_channels.csv", index=False)
    checks.round(2).to_csv(DOCS / "baseline_checks.csv", index=False)
    fc.round(3).to_csv(DOCS / "baseline_forecast.csv", index=False)
    report(table, back, ch, checks, mmm_back, models["ridge"][-1].alpha, n)
    print(table.round(1).to_string(index=False)); print(ch.round(2).to_string(index=False)); print(checks.round(1).to_string(index=False))
    print(back.pivot(index="window", columns="model", values="MAPE_%").join(mmm_back.rename("Bayesian MMM")).round(1).to_string())


def report(table, back, ch, checks, mmm_back, alpha, n) -> None:
    pct = lambda v: "" if pd.isna(v) else f"{v:.1f}%"
    t = table.set_index("model")
    lift = pd.read_csv(LIFT).iloc[0]
    lo, hi = lift["iroas_low_90"], lift["iroas_high_90"]
    err = pd.DataFrame({"Model": table["model"], "Type": table["type"], "Last 12 weeks": table["test_12_weeks_MAPE_%"].map(pct),
                        "5 test periods": table["backtest_5_windows_MAPE_%"].map(pct), "Training weeks": table["training_MAPE_%"].map(pct)})
    win = back.pivot(index="window", columns="model", values="MAPE_%").join(mmm_back.rename("Bayesian MMM"))
    won = win.idxmin(axis=1).value_counts()
    win = win.map(pct).rename_axis("Test period").reset_index()
    roi = pd.DataFrame({"Channel": ch["channel"], "Linear regression (90% range)": [f"{r.linear_roi:.1f} ({r.linear_low_90:.1f} to {r.linear_high_90:.1f})" for r in ch.itertuples()],
                        "Ridge regression": ch["ridge_roi"].map("{:.1f}".format),
                        "Bayesian MMM (90% range)": [f"{r.mmm_roi:.1f} ({r.mmm_roi_low_90:.1f} to {r.mmm_roi_high_90:.1f})" for r in ch.itertuples()]})
    chk = pd.DataFrame({"Model": checks["model"], "Meta ROI": checks["meta_roi"].map("{:.2f}".format),
                        "Inside the lift test range?": ["yes" if lo <= v <= hi else "**no**" for v in checks["meta_roi"]],
                        "Sales caused by ads": checks["ads_share_of_sales_%"].map("{:.0f}%".format), "Channels with a negative effect": checks["negative_channels"]})
    raw = t.loc[["Linear regression", "Ridge regression", "Bayesian MMM"]]
    lines = ["# Baseline models (Phase 5)", "",
             "Generated by `src/model/baseline_models.py` (`make baselines`). Is the Bayesian MMM better than a simple regression?", "",
             "**Answer:** for the forecast alone, no: the regressions forecast about as well (last 12 weeks / 5 test periods: " + ", ".join(f"{k} {pct(t.loc[k, 'test_12_weeks_MAPE_%'])} / "
             f"{pct(t.loc[k, 'backtest_5_windows_MAPE_%'])}" for k in ("Linear regression", "Ridge regression", "Bayesian MMM")) + "). "
             "For the question of this project, what each channel brings, yes: the channel numbers of both regressions are not believable and do not agree with the lift test.", "",
             "## The models", "",
             f"Both baselines get the same 28 inputs, the same {n} training weeks and the same test weeks as the MMM, and the same level correction of the forecast. The growth line of the MMM can also bend at 4 dates (`model_selection.md`).", "",
             "| Model | What it is | Saved file |", "|---|---|---|",
             f"| Linear regression | Ordinary least squares. Every extra ₹1 of an ad adds the same. No carry-over, no saturation | `models/{FILES['linear'].name}` |",
             f"| Ridge regression | The same, but large coefficients are held back (strength {alpha:.0f}, chosen inside the training weeks) | `models/{FILES['ridge'].name}` |",
             "| Bayesian MMM | Regression with carry-over, saturation, starting assumptions and the lift test | `models/mmm_aquaveil_india.nc` |", "",
             "## 1. Forecast error (MAPE, lower is better)", "", md(err), "",
             "Each test period (12 weeks):", "", md(win), "",
             "Best in: " + ", ".join(f"{k} {v}" for k, v in won.items()) + " of 5 periods. The differences between the three models are small compared with the differences between the periods.", "",
             "Without the level correction, on the last 12 weeks: " + ", ".join(f"{k} {pct(v)}" for k, v in raw["test_without_correction_%"].items()) + ".", "",
             "## 2. Sales for ₹1 of ads (ROI)", "", md(roi), "", "\\* synthetic data. PMax is a campaign type, not a channel.", "",
             "## 3. Are the channel numbers believable?", "", md(chk), "",
             f"The lift test measured {lift['iroas']:.2f} for Meta (90%: {lo:.2f} to {hi:.2f}). It was given to the MMM, so for the MMM this is a check, not an independent proof. The regressions did not get it.", "",
             "The ads rise in the same weeks as the sales, for example before Diwali. A plain regression has no rule against giving an ad too much credit, or a negative one. "
             "The MMM has: effects cannot be negative, very high returns need strong evidence, and the lift test holds Meta.", "",
             "## What this means", "",
             "- To forecast total sales only, a simple regression is enough.",
             "- To see what each channel brings, with a range, and to plan the budget, the MMM is needed. With a straight line, a planner would put all the money it may move into the channel with the highest number, here YouTube.",
             "- The last 12 weeks are only one short test. The 5 test periods are the fairer comparison, and there the three models are close.", ""]
    (DOCS / "baseline_models.md").write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    main()
