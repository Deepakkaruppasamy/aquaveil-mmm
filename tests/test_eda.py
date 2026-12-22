"""Unit tests for the EDA script helpers (run: make test)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "eda"))
import run_eda as E  # noqa: E402


def test_vif_independent_and_collinear():
    rng = np.random.default_rng(0)
    a, b = rng.normal(size=500), rng.normal(size=500)
    v = E.vif(pd.DataFrame({"a": a, "b": b}))
    assert (v < 1.1).all()                                   # unrelated columns: VIF about 1
    v2 = E.vif(pd.DataFrame({"a": a, "b": b, "c": a + 0.05 * rng.normal(size=500)}))
    assert v2["a"] > 50 and v2["c"] > 50 and v2["b"] < 1.1   # near-copies: very high VIF


def test_rel_removes_level():
    x = pd.Series(np.r_[np.full(30, 10.0), np.full(30, 100.0)])
    r = E.rel(x)
    assert np.allclose(r.iloc[:20], 1.0) and np.allclose(r.iloc[-20:], 1.0)   # same value as its neighbours = 1


def test_channel_setup_matches_model():
    assert len(E.CHANNELS) == 8 and len(E.ONLINE) == 5
    assert E.SPEND == [f"spend_{c}" for c in E.CHANNELS]


def test_main_charts_exist_and_are_unique():
    names = [n for n, _, _ in E.MAIN_CHARTS]
    assert len(names) == 10 and len(set(names)) == 10
    assert not {"06_spend_timing", "13_macro", "14_outlets"} & set(names)
    for n in names:
        assert (E.FIG_DIR / f"{n}.png").exists(), n
