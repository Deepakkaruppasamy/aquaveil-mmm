"""Unit tests for the feature engineering (run: make test)."""
import sys
from datetime import date
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "features"))
from build_features import CHANNELS, CONTROLS, black_friday, monday, scale  # noqa: E402
from transforms import geometric_adstock, hill_saturation  # noqa: E402


def test_black_friday_dates():
    assert black_friday(2020) == date(2020, 11, 27)
    assert black_friday(2021) == date(2021, 11, 26)
    assert black_friday(2022) == date(2022, 11, 25)
    assert black_friday(2023) == date(2023, 11, 24)


def test_monday():
    assert monday("2023-11-24") == pd.Timestamp("2023-11-20")
    assert monday("2023-11-20") == pd.Timestamp("2023-11-20")


def test_adstock_carries_over():
    out = geometric_adstock([100, 0, 0, 0], 0.5)
    assert np.allclose(out, [100, 50, 25, 12.5])


def test_adstock_zero_decay_is_identity():
    x = np.array([3.0, 1.0, 4.0])
    assert np.allclose(geometric_adstock(x, 0.0), x)


def test_adstock_max_lag_cuts_old_effects():
    assert np.allclose(geometric_adstock([100, 0, 0, 0], 0.5, max_lag=1), [100, 50, 0, 0])


def test_adstock_rejects_bad_decay():
    with pytest.raises(ValueError):
        geometric_adstock([1, 2], 1.0)


def test_saturation_half_and_bounds():
    s = hill_saturation([0, 10, 1e9], half=10)
    assert np.isclose(s[0], 0) and np.isclose(s[1], 0.5) and s[2] < 1
    assert np.all(np.diff(hill_saturation(np.linspace(0, 100, 50), half=10, slope=2)) >= 0)   # never decreases


def _frame(n=20, holdout=5):
    rng = np.random.default_rng(0)
    f = pd.DataFrame({"split": ["train"] * (n - holdout) + ["holdout"] * holdout,
                      "week_start_date": pd.date_range("2021-01-04", periods=n, freq="7D").strftime("%Y-%m-%d"),
                      "net_sales": rng.uniform(50, 100, n)})
    for c in CHANNELS:
        f[f"spend_{c}"] = rng.uniform(0, 10, n)
    for c in CONTROLS:
        f[c] = rng.normal(5, 2, n)
    return f


def test_scaling_uses_training_weeks_only():
    f = _frame()
    out, sc = scale(f)
    train = f[f["split"] == "train"]
    assert np.isclose(sc["target_mean"], train["net_sales"].mean())
    assert np.isclose(sc["spend_max"]["meta_facebook"], train["spend_meta_facebook"].max())
    changed = f.copy()
    changed.loc[changed["split"] == "holdout", ["net_sales", "spend_meta_facebook", "discount_rate"]] *= 10
    _, sc2 = scale(changed)
    assert sc2["target_mean"] == sc["target_mean"]
    assert sc2["spend_max"] == sc["spend_max"]
    assert sc2["control_mean"] == sc["control_mean"]


def test_scaled_training_ranges():
    out, _ = scale(_frame())
    train = out[out["split"] == "train"]
    assert np.isclose(train["y_scaled"].mean(), 1, atol=1e-4)
    assert train[[f"x_{c}" for c in CHANNELS]].max().max() <= 1 + 1e-9
    assert np.allclose(train[[f"z_{c}" for c in CONTROLS]].mean(), 0, atol=1e-4)
