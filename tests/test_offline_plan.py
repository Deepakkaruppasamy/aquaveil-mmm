"""The festival plan of TV, Outdoor and Sampling follows its written rules."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "data"))
import generate_synthetic as G  # noqa: E402
import indian_season as I  # noqa: E402

DATES = pd.Series(pd.date_range("2020-11-23", periods=182, freq="7D"))
BURST = np.where(np.arange(182) % 13 < 5, 10.0, 0.0)
YEARS = np.searchsorted(pd.to_datetime(list(G.YEAR_BUDGET)).to_numpy(), DATES.to_numpy(), side="right") - 1


@pytest.mark.parametrize("name", list(G.FESTIVE_WEEKS))
def test_diwali_week_is_the_largest_and_the_budget_stays(name):
    spend, rate = G.festive_plan(name, BURST, DATES, zone_id=1)
    for y in I.DIWALI:
        i = DATES[DATES == I.diwali_week(y)].index[0]
        assert spend[i] > 1.5 * spend[YEARS == YEARS[i]][spend[YEARS == YEARS[i]] > 0].mean()
        assert (spend[i + 1:i + 5] == 0).all() or name != "TV"
    for k, budget in enumerate(G.YEAR_BUDGET.values()):
        assert spend[YEARS == k].sum() == pytest.approx(budget[name])
    assert set(rate) == ({1.0, 1.2} if name == "TV" else {1.0})
    assert np.array_equal(spend, G.festive_plan(name, BURST, DATES, zone_id=1)[0])          # the same plan every run


def test_every_festival_has_a_campaign_in_the_saved_data():
    media = pd.read_csv(ROOT / "data/processed/aquaveil_india/tables/fact_media.csv").merge(
        pd.read_csv(ROOT / "data/processed/aquaveil_india/tables/dim_week.csv", parse_dates=["week_start_date"])[["week_id", "week_start_date"]])
    names = pd.read_csv(ROOT / "data/processed/aquaveil_india/tables/dim_channel.csv").set_index("channel_id")["channel_name"]
    weeks = [I.shopping_week(d) for *_, days in I.SMALL_FESTIVALS.values() for d in days] + [I.diwali_week(y) for y in I.DIWALI]
    for name in G.FESTIVE_WEEKS:
        s = media[media["channel_id"].map(names) == name].set_index("week_start_date")["spend"]
        assert (s.loc[weeks] > 0).all()
