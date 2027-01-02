"""Unit tests for the feature engineering (run: make test)."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src" / "features"))
from build_features import CHANNELS, CONTROLS, monday, scale  # noqa: E402
from transforms import geometric_adstock, hill_saturation  # noqa: E402
import indian_season as I  # noqa: E402

I_DATA = Path(__file__).resolve().parents[1] / "data" / "processed" / "aquaveil_india"


def test_diwali_calendar():
    dates = pd.Series(pd.date_range("2020-11-23", "2024-05-13", freq="W-MON"))
    f = I.festive_calendar(dates)
    on = lambda c: [f"{d:%Y-%m-%d}" for d in dates[f[c] == 1]]
    assert on("diwali_week") == ["2021-11-01", "2022-10-17", "2023-11-06"]          # most of the 7 days up to Diwali
    assert on("pre_diwali_week") == ["2021-10-25", "2022-10-10", "2023-10-30"]
    assert f["festive_buildup"].sum() == 6 and "2024-03-18" in on("small_festival_week")      # Holi on Monday 25 March 2024: people shop the week before
    assert (f[["diwali_week", "pre_diwali_week", "festive_buildup", "small_festival_week"]].sum(axis=1) <= 1).all()


def test_season_plan_uses_every_week_once():
    p = I.plan(pd.Series(pd.date_range("2020-11-23", "2024-05-13", freq="W-MON")))
    assert sorted(p["source"]) == list(range(182))
    moved = p[p["week_start_date"].isin(pd.to_datetime(["2021-11-01", "2022-10-17", "2023-11-06"]))]
    source = p["week_start_date"].iloc[moved["source"]]
    assert list(source) == [I.black_friday_week(y) for y in (2021, 2022, 2023)]     # Black Friday week -> Diwali week


def test_season_table_matches_the_dataset():
    z = pd.read_csv(I_DATA / "season_adjustment.csv")
    m = pd.read_csv(I_DATA / "weekly_modelling_dataset.csv")
    assert np.allclose(z["net_sales"], m["net_sales"], atol=0.02)
    assert abs(z["online_spend"].sum() / z["original_online_spend"].sum() - 1) < 1e-6          # same ad budget
    usual = z[(z["treatment"] == "usual") & (z["festival_uplift"] == 0)]
    assert (usual["net_sales"] / usual["original_net_sales"]).std() < 1e-6                      # usual weeks only scaled


def test_no_festival_week_is_below_a_normal_week():
    z = pd.read_csv(I_DATA / "season_adjustment.csv", parse_dates=["week_start_date"]).set_index("week_start_date")
    fest = pd.read_csv(I_DATA / "tables" / "dim_festival.csv")
    small = [d for *_, days in I.SMALL_FESTIVALS.values() for d in days]
    weeks = sorted({I.shopping_week(d) for d in [*fest["festival_date"], *small]} & set(z.index))
    index = z["net_sales"] / I.normal(z["net_sales"].to_numpy(), I.festival_weeks(z.index.to_series()))
    assert (index.loc[weeks] > 1.01).all()
    assert (index.loc[[I.shopping_week(d) for d in small]] > 1.03).all()
    up = z[(z["festival_uplift"] > 0) & (z["treatment"] == "usual")]                       # sales and online ads rise by the same factor
    usual = z[(z["festival_uplift"] == 0) & (z["treatment"] == "usual")]
    factor = lambda t, a: (t[a] / t["original_" + a]).to_numpy()
    assert np.allclose(factor(up, "net_sales"), factor(up, "online_spend"), rtol=1e-4) and len(usual) > 50
    assert z["festival_uplift"].max() < 0.4                                # a correction of the season, not a new series


def test_festive_weeks_have_an_offer_and_diwali_week_is_the_peak():
    z = pd.read_csv(I_DATA / "season_adjustment.csv", parse_dates=["week_start_date"]).set_index("week_start_date")
    price = pd.read_csv(I_DATA / "tables" / "fact_price_promotion.csv")
    offer = z["festive_offer"].to_numpy()
    assert (price.loc[offer > 0, "promo_type"] == "percent_off").all() and (price["discount_rate"] >= offer - 1e-4).all()
    for year in I.DIWALI:
        week = I.diwali_week(year)
        near = z.loc[week - pd.Timedelta(weeks=6): week + pd.Timedelta(weeks=6), "net_sales"]
        assert near.idxmax() == week and z.loc[week, "festive_offer"] == 0.12


def test_shopping_week():
    assert I.shopping_week("2023-03-08") == pd.Timestamp("2023-02-27")          # Wednesday: most of the 7 days are in the week before
    assert I.shopping_week("2022-08-11") == pd.Timestamp("2022-08-08")          # Thursday: this week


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
