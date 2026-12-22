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


def test_channel_setup():
    assert len(E.CHANNELS) == 8 and len(E.ONLINE) == 5
    assert E.SPEND == [f"spend_{c}" for c in E.CHANNELS]
    assert not any("pmax" in c for c in E.CHANNELS) and E.PMAX_SPEND in E.ALL_SPEND     # PMax only in the totals


def test_agency_claims_pmax_separate_and_not_negative():
    n = 40
    m = pd.DataFrame({f"spend_{c}": np.r_[np.ones(n // 2), np.full(n // 2, 2.0)] for c in E.CLAIMS})
    m["spend_tv"] = np.r_[np.ones(10), np.zeros(n - 10)]                 # TV runs only in the low-sales weeks
    m["net_sales"] = np.r_[np.full(n // 2, 10.0), np.full(n // 2, 20.0)]
    t = E.agency_claims(m)
    assert {"Shopping", E.PMAX} <= set(t.index) and len(t) == 9
    assert t.loc["TV*", "sales_difference_%"] < 0 and t.loc["TV*", "claimed_share_of_sales_%"] == 0
    assert np.isclose(t["share_of_spend_%"].sum(), 100)


def test_ten_insights_numbered_in_order():
    names = [n for n, _, _ in E.INSIGHTS]
    assert [n[:2] for n in names] == [f"{k:02d}" for k in range(1, 11)]
    assert sorted(p.stem for p in E.FIG_DIR.glob("*.png")) == names     # exactly these 10 charts, nothing else
