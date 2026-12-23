"""The festive TV schedule only adds October and November weeks."""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "data"))
import generate_synthetic as G  # noqa: E402


def test_festive_weeks_added_and_other_months_unchanged():
    months = np.repeat(np.arange(1, 13), 4)
    spend = np.where(np.arange(48) % 5 == 0, 10.0, 0.0)
    out = G.add_festive_weeks(spend, 10.0, months, zone_id=1)
    festive = np.isin(months, G.FESTIVE_MONTHS)
    assert (out[festive] > 0).all()
    assert np.array_equal(out[~festive], spend[~festive])
    assert np.array_equal(out[spend > 0], spend[spend > 0])
