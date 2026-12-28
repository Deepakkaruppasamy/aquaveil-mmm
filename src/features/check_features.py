"""Check the feature file and write docs/features/feature_checks.md (exit code 1 if any check fails).

Usage (after make features and make evaluate-features): make check-features
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_features import (CHANNELS, CONTROLS, DOCS, HOLDOUT, OUT, PROMOS, PROCESSED,  # noqa: E402
                            dictionary, monday, scale)

REPORT = DOCS / "feature_checks.md"
LEAKY = ["avg_unit_value", "outlet", "gross_sales", "units", "orders", "net_sales"]


def vif(frame: pd.DataFrame) -> pd.Series:
    X = (frame - frame.mean()) / frame.std()
    out = {}
    for c in X:
        Z = np.c_[np.ones(len(X)), X.drop(columns=c)]
        b = np.linalg.lstsq(Z, X[c], rcond=None)[0]
        r2 = 1 - ((X[c] - Z @ b) ** 2).sum() / ((X[c] - X[c].mean()) ** 2).sum()
        out[c] = 1 / max(1 - r2, 1e-12)
    return pd.Series(out)


def main() -> None:
    f = pd.read_csv(OUT / "features.csv")
    sc = json.loads((OUT / "scalers.json").read_text())
    d = dictionary()
    m = pd.read_csv(PROCESSED / "weekly_modelling_dataset.csv").sort_values("week_id").reset_index(drop=True)
    fest = pd.read_csv(PROCESSED / "tables" / "dim_festival.csv").merge(
        pd.read_csv(PROCESSED / "tables" / "dim_week.csv"), on="week_id")
    results = []

    def check(group, name, ok, detail="", level="fail"):
        results.append((group, name, "Pass" if ok else ("FAIL" if level == "fail" else "Warning"), detail))

    dates = pd.to_datetime(f["week_start_date"])
    train, hold = f[f["split"] == "train"], f[f["split"] == "holdout"]
    inputs = d.loc[d["role"].isin(["model", "use-case control"]), "column"].tolist()

    # Structure
    check("Structure", "182 weeks: 170 train then 12 holdout, in date order",
          len(f) == 182 and len(train) == 170 and len(hold) == HOLDOUT and dates.is_monotonic_increasing
          and (f["split"].iloc[-HOLDOUT:] == "holdout").all(), f"{len(f)} × {f.shape[1]}")
    check("Structure", "Columns match the feature dictionary", list(f.columns) == d["column"].tolist(),
          f"{len(d)} columns: {', '.join(f'{k} {v}' for k, v in d['role'].value_counts().items())}")
    check("Structure", "No empty cells", int(f.isna().sum().sum()) == 0)
    check("Structure", "Raw columns equal the modelling dataset",
          np.allclose(f["net_sales"], m["net_sales"]) and all(np.allclose(f[f"spend_{c}"], m[f"spend_{c}"]) for c in CHANNELS)
          and all(np.allclose(f[c], m[c]) for c in CONTROLS))

    # Encoding and events
    flags = [c for c in f if c.endswith(("_week", "_buildup")) or c.startswith("promo_")]
    check("Encoding", "Event flags and promotion columns are 0/1", f[flags].isin([0, 1]).all().all(), f"{len(flags)} columns")
    check("Encoding", "At most one promotion type per week (one-hot, baseline none)",
          (f[[f"promo_{p}" for p in PROMOS]].sum(axis=1) <= 1).all())
    diwali = pd.to_datetime(fest.loc[fest["festival_name"] == "Diwali", "festival_date"])
    dw = {monday(d - pd.Timedelta(days=3)) for d in diwali}
    check("Encoding", "Diwali flag = the week with most of the 7 shopping days up to Diwali (dates from DIM_FESTIVAL)",
          set(dates[f["diwali_week"] == 1]) == dw, ", ".join(sorted(d.strftime("%d %b %Y") for d in dw)))
    check("Encoding", "Pre-Diwali week = one week before; festive build-up = the two weeks before that",
          set(dates[f["pre_diwali_week"] == 1]) == {d - pd.Timedelta(weeks=1) for d in dw}
          and set(dates[f["festive_buildup"] == 1]) == {d - pd.Timedelta(weeks=k) for d in dw for k in (2, 3)})
    check("Encoding", "Small-festival weeks do not overlap the Diwali season",
          not (f["small_festival_week"] & (f["pre_diwali_week"] | f["diwali_week"] | f["festive_buildup"])).any(),
          f"{int(f['small_festival_week'].sum())} weeks")
    check("Encoding", "Season waves between −1 and 1",
          f[[c for c in f if c.startswith("season_")]].abs().le(1).all().all())
    check("Encoding", "Trend 0 to 1", np.isclose(f["trend"].min(), 0) and np.isclose(f["trend"].max(), 1))

    # Scaling and leakage
    refit, _ = scale(f[[c for c in f if not c.startswith(("y_", "x_", "z_"))]])
    check("Scaling", "Scaled columns reproduce from the training weeks only",
          all(np.allclose(refit[c], f[c]) for c in f if c.startswith(("y_", "x_", "z_"))))
    check("Scaling", "Training target mean = 1", np.isclose(train["y_scaled"].mean(), 1, atol=1e-4))
    check("Scaling", "Training spend between 0 and 1 (÷ training max)",
          train[[f"x_{c}" for c in CHANNELS]].stack().between(0, 1 + 1e-9).all(),
          f"holdout max {hold[[f'x_{c}' for c in CHANNELS]].max().max():.2f} (can exceed 1)")
    zc = [f"z_{c}" for c in CONTROLS]
    check("Scaling", "Training controls have mean 0 and SD 1",
          np.allclose(train[zc].mean(), 0, atol=1e-4) and np.allclose(train[zc].std(), 1, atol=1e-3))
    shaken = f.copy()
    shaken.loc[shaken["split"] == "holdout", ["net_sales", *[f"spend_{c}" for c in CHANNELS], *CONTROLS]] *= 3
    _, sc2 = scale(shaken[[c for c in f if not c.startswith(("y_", "x_", "z_"))]])
    check("Leakage", "Changing the holdout weeks does not change the scalers",
          all(np.isclose(sc[k], sc2[k]) if isinstance(sc[k], float) else
              all(np.isclose(sc[k][c], sc2[k][c]) for c in sc[k]) for k in ["target_mean", "spend_max", "control_mean", "control_sd"]))
    check("Leakage", "No model input is computed from the week's own sales",
          not [c for c in inputs if any(w in c for w in LEAKY)], f"{len(inputs)} model inputs")
    rmax = train[inputs].corrwith(train["y_scaled"]).abs()
    check("Leakage", "No model input is almost identical to the target (|r| < 0.95)", (rmax < 0.95).all(),
          f"largest |r| = {rmax.max():.2f} ({rmax.idxmax()})")
    const = [c for c in inputs if train[c].nunique() <= 1]
    check("Leakage", "No model input is constant in the training weeks", not const, ", ".join(const))

    # Collinearity
    v = vif(train[inputs])
    check("Collinearity", "Every media input has VIF below 10", (v[[f"x_{c}" for c in CHANNELS]] < 10).all(),
          f"largest {v[[f'x_{c}' for c in CHANNELS]].max():.1f} ({v[[f'x_{c}' for c in CHANNELS]].idxmax()}): it overlaps with the trend; "
          "the priors of the Bayesian model and wide ranges carry this uncertainty", level="warn")
    check("Collinearity", "Every model input has VIF below 10", (v < 10).all(),
          f"largest {v.max():.1f} ({v.idxmax()}); PMax spend grew over time, so it overlaps with the trend", level="warn")

    # Forecast
    sel = pd.read_csv(DOCS / "feature_selection_mape.csv")
    final = sel[sel["features"].str.startswith(("6 ", "7 "))]
    check("Forecast", "Selected and use-case sets: validation and holdout MAPE ≤ 10%",
          (final[["validation_mape", "holdout_mape"]] <= 10).all().all(),
          "; ".join(f"{r.features.split(':')[0]}: {r.validation_mape}% / {r.holdout_mape}%" for r in final.itertuples()))

    two = sel[sel["features"].str.startswith("8 ")].iloc[0]
    check("Forecast", "Screening forecast with Shopping and PMax as two inputs: MAPE ≤ 10%",
          max(two["validation_mape"], two["holdout_mape"]) <= 10,
          f"{two['validation_mape']}% / {two['holdout_mape']}%; a ridge regression without priors cannot separate them, "
          "so the Bayesian model is checked instead (docs/model/model_evaluation.md)", level="warn")

    n_fail, n_warn = (sum(r[2] == s for r in results) for s in ("FAIL", "Warning"))
    lines = ["# Feature checks", "",
             f"Generated by `src/features/check_features.py` (`make check-features`) on "
             f"`{sc.get('dataset')}`: {len(f)} weeks × {f.shape[1]} columns; scalers fitted on {sc['fitted_on']}.", "",
             f"**{len(results)} checks: {len(results) - n_fail - n_warn} passed, {n_warn} warnings, {n_fail} failed.**", "",
             "| Group | Check | Result | Detail |", "|---|---|---|---|"]
    lines += [f"| {g} | {c} | {'**FAIL**' if s == 'FAIL' else s} | {det} |" for g, c, s, det in results]
    lines += ["", "## VIF of the model inputs (training weeks)", "", "| Input | Role | VIF |", "|---|---|---|"]
    role = d.set_index("column")["role"]
    lines += [f"| {c} | {role[c]} | {x:.1f} |" for c, x in v.sort_values(ascending=False).items()]
    REPORT.write_text("\n".join(lines) + "\n")
    for g, c, s, det in results:
        print({"Pass": "PASS ", "FAIL": "FAIL ", "Warning": "WARN "}[s] + c + (f"  ({det})" if det else ""))
    print(f"{len(results)} checks, {n_warn} warnings, {n_fail} failed; report: {REPORT.relative_to(DOCS.parents[1])}")
    if n_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
