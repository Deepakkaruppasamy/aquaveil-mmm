"""Unit tests for the Phase 5 model setup (no fitting; run: make test)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "model"))
pytest.importorskip("pymc_marketing")
import mmm_config as C  # noqa: E402
from train_mmm import channel_sigma, lift_calibration  # noqa: E402

DICTIONARY = Path(__file__).resolve().parents[1] / "docs" / "features" / "feature_dictionary.csv"


def _train(n=20):
    rng = np.random.default_rng(0)
    X = pd.DataFrame({c: rng.uniform(1, 10, n) * 1e5 for c in C.CHANNELS})
    y = pd.Series(rng.uniform(1, 2, n) * 1e8, name="y")
    return X, y


def test_inputs_match_the_feature_dictionary():
    d = pd.read_csv(DICTIONARY)
    inputs = set(d.loc[d["role"].isin(["model", "use-case control"]), "column"])
    model = {f"x_{c}" for c in C.CHANNELS} | set(C.CONTROLS)
    assert model == inputs                       # the 28 Phase 4 inputs, no more, no less
    assert len(C.CHANNELS) == 9 and len(C.CONTROLS) == 19


def test_every_channel_has_an_adstock_prior_and_label():
    assert set(C.ADSTOCK_BETA) == set(C.CHANNELS) == set(C.LABEL)
    means = {c: a / (a + b) for c, (a, b) in C.ADSTOCK_BETA.items()}
    assert means["google_shopping"] == means["google_pmax"] < means["meta_facebook"] < means["meta_instagram"]   # EDA carry-over order


def test_roi_prior_scales_with_spend_and_shrinks_synthetic_channels():
    X, y = _train()
    s3, s6 = channel_sigma(X, y, 3.0), channel_sigma(X, y, 6.0)
    assert np.allclose(s6, 2 * s3)
    i = C.CHANNELS.index("google_search")
    assert np.isclose(s3[i], 3.0 * X["google_search"].mean() / (0.5 * y.max()))
    for c in C.OFFLINE:
        j = C.CHANNELS.index(c)
        assert np.isclose(s3[j], C.SYNTHETIC_SHRINK * 3.0 * X[c].mean() / (0.5 * y.max()))


def test_lift_calibration_rows():
    X, _ = _train()
    lift = pd.read_csv(C.LIFT).iloc[0] if C.LIFT.exists() else None
    if lift is None:
        pytest.skip("lift_evidence.csv not built")
    cal = lift_calibration(X)
    assert set(cal["channel"]) == set(C.META)
    sd = (lift["iroas_high_90"] - lift["iroas_low_90"]) / (2 * 1.645)
    for _, r in cal.iterrows():
        assert r["x"] == 0 and np.isclose(r["delta_x"], X[r["channel"]].mean())
        assert np.isclose(r["delta_y"], lift["iroas"] * r["delta_x"])
        assert np.isclose(r["sigma"], sd * r["delta_x"])


def test_accuracy_metrics():
    from metrics import accuracy_table
    actual = np.array([100.0, 200.0, 100.0, 200.0])
    pred = np.array([110.0, 180.0, 100.0, 200.0])
    m = accuracy_table(actual, pred, lo=pred - 5, hi=pred + 5)   # weeks 1-2 outside, 3-4 inside
    assert np.isclose(m["MAPE_%"], (10 + 10 + 0 + 0) / 4)
    assert np.isclose(m["WAPE_%"], 30 / 600 * 100) and np.isclose(m["accuracy_%"], 100 - 5)
    assert np.isclose(m["bias_%"], (10 - 10) / 4)
    assert np.isclose(m["coverage_90_%"], 50)


def test_naive_forecasts_use_only_history():
    from metrics import naive_forecasts
    hist = np.arange(1, 61, dtype=float)          # 60 weeks
    nf = naive_forecasts(hist, 12)
    assert (nf["naive: repeat last week"] == 60).all()
    assert np.isclose(nf["naive: average of last 12 weeks"][0], hist[-12:].mean())
    assert np.array_equal(nf["naive: same weeks last year"], hist[8:20])   # weeks 61..72 one year earlier


def test_level_correction_setting():
    assert C.LEVEL_CORRECTION_WEEKS in (0, 4, 8, 12) and C.TREND_CHANGEPOINTS >= 0
    assert C.LEVEL_STAT in ("mean", "median") and isinstance(C.LEVEL_SKIP_FESTIVE, bool)


def test_level_correction_median_skips_festive_weeks():
    from train_mmm import residual_level
    resid = np.array([1.0, 1.0, 1.0, 50.0, -40.0, 2.0, 2.0, 2.0])
    festive = np.array([False, False, False, True, True, False, False, False])
    assert residual_level(resid, festive, weeks=4, skip_festive=True, stat="median") == 2.0   # last 4 non-festive
    assert residual_level(resid, festive, weeks=4, skip_festive=False, stat="mean") == np.mean([-40, 2, 2, 2])
    assert residual_level(resid, festive, weeks=0) == 0.0


def test_recovery_channel_response_formula():
    from recovery_test import channel_response
    x = np.zeros((10, 2)); x[0] = 1.0                       # one pulse of spend in week 1
    out = channel_response(x, alpha=[0.5, 0.0], lam=[1.0, 1.0], beta=[2.0, 2.0])
    assert out[0, 1] > 0 and np.allclose(out[1:, 1], 0)     # alpha 0: no carry-over
    assert np.all(np.diff(out[:C.L_MAX, 0]) < 0)            # alpha 0.5: effect decays week by week
    assert np.allclose(out[C.L_MAX:, 0], 0)                 # nothing after L_MAX weeks


def test_baselines_get_the_same_inputs_weeks_and_level_correction_as_the_mmm():
    import baseline_models as B
    import backtest_mmm
    from train_mmm import festive_weeks, load, residual_level
    f, X, y = B.load()
    _, X_mmm, y_mmm = load()
    inputs = {c for c in X_mmm.columns if not c.startswith("trend_cp_")} - {"week_start_date"}      # the MMM trend can also bend
    assert len(B.INPUTS) == 28 and set(X.columns) == inputs
    assert np.allclose(X, X_mmm[B.INPUTS]) and np.allclose(y, y_mmm)
    assert B.CUTOFFS == tuple(backtest_mmm.CUTOFFS) and B.HORIZON == backtest_mmm.HORIZON
    n = int((f["split"] == "train").sum())
    model = B.fit("linear", X.iloc[:n], y.iloc[:n])
    miss = y.iloc[:n].to_numpy() - model.predict(X.iloc[:n])
    assert np.isclose(B.level(model, X.iloc[:n], y.iloc[:n]), residual_level(miss, festive_weeks(X.iloc[:n])))


def test_saved_baselines_give_the_reported_forecast():
    import joblib
    import baseline_models as B
    f, X, y = B.load()
    n = int((f["split"] == "train").sum())
    table = pd.read_csv(C.DOCS / "baseline_comparison.csv").set_index("model")["test_12_weeks_MAPE_%"]
    for kind, path in B.FILES.items():
        model = joblib.load(path)
        pred = model.predict(X.iloc[n:]) + B.level(model, X.iloc[:n], y.iloc[:n])
        assert abs(B.accuracy_table(y.iloc[n:], pred)["MAPE_%"] - table[B.NAMES[kind]]) < 0.01


def test_macro_test_uses_all_macro_factors_and_no_test_weeks_for_scaling():
    import macro_test as M
    Z = M.macro_inputs(170)
    assert len(M.MACRO) == 7 and Z.shape == (182, 7) and not Z.isna().any().any()
    assert np.allclose(Z[:170].mean(), 0) and np.allclose(Z[:170].std(), 1)      # scaled with the training weeks only
    assert not set(M.MACRO) & set(C.CONTROLS)                                     # the final model does not use them


def test_vif_is_one_for_unrelated_inputs():
    import macro_test as M
    x = np.random.default_rng(0).normal(size=(4000, 2))
    d = pd.DataFrame({"a": x[:, 0], "b": x[:, 1]})
    assert np.allclose(M.vif(d), 1, atol=0.01) and M.vif(d.assign(c=d["a"] + 0.1 * d["b"] + 0.01 * np.random.default_rng(1).normal(size=4000)))["a"] > 100
