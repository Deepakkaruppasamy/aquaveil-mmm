"""Generate synthetic stand-ins for the data Conjura does not have (Src S).

Missing in Conjura -> generated here (data/synthetic):
  * offline media (TV, OUTDOOR, SAMPLING): spend and impressions
  * FACT_DISTRIBUTION: numeric / weighted distribution %, stockout_days
  * FACT_COMPETITOR: three fictional rivals with ad spend, price, promotion
  * FACT_PRICE_PROMOTION: list_price and promo_type

Each series is built from a stable level, week-to-week memory (AR(1) noise),
random disturbances and occasional shocks. Campaign timing is random. Nothing
is tied to the real sales trend, the retail season or real high-demand weeks,
so the synthetic drivers cannot copy real sales and get credit for them in the
model (checked by validate_data.py). Scales are anchored to the brand's real
online spend and prices so the numbers are plausible. Real sales are NOT
changed. The seed is fixed, so every run gives the same data.
Assumptions: docs/data/synthetic_data_assumptions.md
"""
import numpy as np
import pandas as pd

from common import INTERIM, SEED, SYNTHETIC, write

rng = np.random.default_rng(SEED)


def ar1(n: int, phi: float, sd: float) -> np.ndarray:
    """Noise with week-to-week memory: this week resembles last week."""
    e = rng.normal(0, sd, n)
    x = np.zeros(n)
    for t in range(1, n):
        x[t] = phi * x[t - 1] + e[t]
    return x


def without_calendar(x: np.ndarray, weeks: pd.DataFrame) -> np.ndarray:
    """Remove any part of x that lines up with the trend or the yearly season by chance.

    A slowly drifting series can accidentally follow a slow wave; the model would then
    mistake it for seasonality. The level and the week-to-week movement are kept.
    """
    t = np.arange(len(x))
    a = 2 * np.pi * weeks["week_of_year"].to_numpy() / 52.1775
    X = np.column_stack([np.ones_like(t), t, np.sin(a), np.cos(a), np.sin(2 * a), np.cos(2 * a)])
    beta, *_ = np.linalg.lstsq(X, x, rcond=None)
    return x - X[:, 1:] @ beta[1:]


def flights(n: int, on: tuple, off: tuple, force_on: np.ndarray) -> np.ndarray:
    """Campaign on/off pattern: bursts of `on` weeks separated by `off` weeks."""
    state = np.zeros(n, dtype=bool)
    t = int(rng.integers(0, off[1]))
    while t < n:
        length = int(rng.integers(on[0], on[1] + 1))
        state[t:t + length] = True
        t += length + int(rng.integers(off[0], off[1] + 1))
    return state | force_on


def main() -> None:
    weeks = pd.read_csv(INTERIM / "dim_week.csv", parse_dates=["week_start_date", "month_start"])
    sales = pd.read_csv(INTERIM / "fact_weekly_sales.csv")
    media = pd.read_csv(INTERIM / "fact_media.csv")
    pp = pd.read_csv(INTERIM / "fact_price_promotion.csv")
    chans = pd.read_csv(INTERIM / "dim_channel.csv")
    zone_id = int(sales["zone_id"].iloc[0])

    n = len(weeks)
    peak = weeks["month_of_year"].isin([11, 12]).to_numpy()   # used only to label promo_type
    online_week = media.groupby("week_id")["spend"].sum().reindex(weeks["week_id"]).to_numpy()
    base_spend = float(np.mean(online_week))                       # real average weekly online spend
    price_before_discount = (sales["gross_sales"] / sales["units"]).to_numpy()

    # ---- Offline media (same columns as FACT_MEDIA) ----
    cid = dict(zip(chans["channel_name"], chans["channel_id"]))
    none = np.zeros(n, dtype=bool)
    tv_on = flights(n, (4, 6), (6, 10), force_on=none)          # random bursts
    outdoor_on = flights(n, (4, 5), (8, 12), force_on=none)     # month-long campaigns at random times
    sampling_on = flights(n, (2, 3), (20, 30), force_on=none)   # short pushes twice a year
    spec = {  # channel: (on-weeks, share of real online spend, cost per 1000 impressions or per sample)
        "TV": (tv_on, 0.25, 30.0 / 1000),
        "OUTDOOR": (outdoor_on, 0.10, 6.0 / 1000),
        "SAMPLING": (sampling_on, 0.05, 1.80),
    }
    rows = []
    for name, (on, share, unit_cost) in spec.items():
        level = share * base_spend * np.exp(ar1(n, 0.6, 0.12))
        spend = np.where(on, level, 0.0)
        cost = unit_cost * (1 + rng.normal(0, 0.05, n))          # cost per impression varies a little
        rows.append(pd.DataFrame({"zone_id": zone_id, "week_id": weeks["week_id"], "channel_id": cid[name],
                                  "spend": spend.round(2), "impressions": np.round(spend / cost).astype(int)}))
    offline = pd.concat(rows, ignore_index=True)
    offline.insert(0, "media_id", range(int(media["media_id"].max()) + 1,
                                        int(media["media_id"].max()) + 1 + len(offline)))

    # ---- Distribution: slow growth that levels off, small wobble, stock-out weeks ----
    level = 78 + np.cumsum(np.where(rng.random(n) < 1 / 40, rng.normal(0, 2.5, n), 0.0))  # rare listing gains/losses
    numeric = np.clip(without_calendar(level + ar1(n, 0.8, 0.6), weeks), 40, 95)
    weighted = np.clip(numeric + 7 + ar1(n, 0.7, 0.5), numeric, 98)
    stockout = rng.poisson(0.15, n)
    for start in rng.choice(np.arange(10, n - 4), size=2, replace=False):   # two supply shocks
        stockout[start:start + int(rng.integers(2, 4))] += rng.integers(2, 6)
    dist = pd.DataFrame({"distribution_id": range(1, n + 1), "zone_id": zone_id, "week_id": weeks["week_id"],
                         "numeric_distribution_pct": numeric.round(1),
                         "weighted_distribution_pct": weighted.round(1),
                         "stockout_days": np.clip(stockout, 0, 7).astype(int)})

    # ---- Competitors: three fictional rivals ----
    ref_price = float(np.median(price_before_discount))
    rivals = {  # name: (ad spend vs our online spend, price vs ours, share of weeks advertising)
        "Competitor A": (1.20, 1.05, 1.0),
        "Competitor B": (0.70, 0.95, 0.7),
        "Competitor C": (0.40, 0.85, 0.4),
    }
    comp = []
    for name, (scale, rel_price, active) in rivals.items():
        if active < 1:   # bursts of advertising covering roughly the target share of weeks
            gap = (round(5 * (1 - active) / active), round(8 * (1 - active) / active))
            on = flights(n, (3, 8), gap, force_on=np.zeros(n, dtype=bool))
        else:
            on = np.ones(n, dtype=bool)
        ad = np.where(on, scale * base_spend * np.exp(ar1(n, 0.8, 0.15)), 0.0)
        steps = np.cumsum(np.where(rng.random(n) < 1 / 26, rng.normal(0, 0.03, n), 0.0))  # ~2 price changes a year
        promo = rng.random(n) < 0.15
        price = ref_price * rel_price * np.exp(steps) * np.where(promo, 1 - rng.uniform(0.10, 0.25, n), 1.0)
        comp.append(pd.DataFrame({"zone_id": zone_id, "week_id": weeks["week_id"], "competitor_name": name,
                                  "competitor_ad_spend": ad.round(2), "competitor_price": price.round(2),
                                  "competitor_promotion": promo}))
    comp = pd.concat(comp, ignore_index=True).sort_values(["week_id", "competitor_name"]).reset_index(drop=True)
    comp.insert(0, "competitor_activity_id", range(1, len(comp) + 1))

    # ---- List price and promotion type (anchored to the real price and discount) ----
    # Shelf price held for a quarter, set at the quarter's highest real price before discount,
    # so it is never below what customers actually paid; rounded up to .99
    quarter_key = weeks["week_start_date"].dt.to_period("Q").astype(str).to_numpy()
    list_price = pd.Series(price_before_discount).groupby(quarter_key).transform("max").to_numpy()
    list_price = np.ceil(list_price + 0.01) - 0.01
    dr = pp["discount_rate"].to_numpy()
    mad = np.median(np.abs(dr - np.median(dr)))
    is_promo = dr > np.median(dr) + 1.5 * mad                             # real deep-discount weeks
    other = rng.choice(["percent_off", "bundle", "free_shipping"], size=n, p=[0.5, 0.3, 0.2])
    promo_type = np.where(is_promo, np.where(peak, "seasonal_sale", other), "none")
    price_syn = pd.DataFrame({"price_promotion_id": pp["price_promotion_id"],
                              "list_price": list_price.round(2), "promo_type": promo_type})

    for name, df in [("fact_media_offline", offline), ("fact_distribution", dist),
                     ("fact_competitor", comp), ("price_promotion_synthetic", price_syn)]:
        p = write(df, SYNTHETIC, name)
        print(f"{p.relative_to(SYNTHETIC.parents[1])}: {len(df)} rows")


if __name__ == "__main__":
    main()
