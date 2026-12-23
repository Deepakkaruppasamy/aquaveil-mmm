"""The realistic TV plan follows its written rules."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "data"))
import generate_synthetic as G  # noqa: E402

DATES = pd.Series(pd.date_range("2021-01-04", periods=156, freq="7D"))
RANDOM = np.where(np.arange(156) % 13 < 5, 10.0, 0.0)


def test_level_noise_and_festive_campaign():
    spend, rate = G.realistic_tv(RANDOM, 10.0, DATES, zone_id=1)
    on = spend > 0
    assert np.isclose(spend[on].mean(), 10.0) and spend[on].std() / 10.0 > 0.15      # same level, but with noise
    autumn = DATES.dt.month.isin([10, 11]).to_numpy()
    assert on[autumn].mean() > on[~autumn].mean()
    assert not on[~autumn & (RANDOM == 0) & (rate == 1.0)].any()                     # no new weeks outside the campaign
    assert set(rate) == {1.0, 1.2}


def test_same_plan_every_run():
    a, b = (G.realistic_tv(RANDOM, 10.0, DATES, zone_id=1)[0] for _ in range(2))
    assert np.array_equal(a, b)
