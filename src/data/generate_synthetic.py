"""Generate synthetic stand-ins for the data Conjura does not have (Src S).

Missing in Conjura -> generated here (data/synthetic):
  * offline media (TV, OUTDOOR, SAMPLING): spend and impressions
  * FACT_DISTRIBUTION: numeric / weighted distribution %, stockout_days
  * FACT_COMPETITOR: three fictional rivals with ad spend, price, promotion
  * FACT_PRICE_PROMOTION: list_price and promo_type
  * FACT_OUTLET_SALES: split of the real weekly net sales by outlet type
    (kirana, supermarket, quick-commerce)
  * FACT_MACRO_MONTHLY (India): retail_sales_index (no official monthly index) and
    fuel_price before December 2021 (no free official monthly series)

Each series is built from a stable level, week-to-week memory (AR(1) noise),
random disturbances and occasional shocks. Campaign timing is random. Nothing
is tied to the real sales trend, the retail season or real high-demand weeks;
a series that lines up with them by chance (|r| >= 0.25) is drawn again, so the
synthetic drivers cannot copy real sales and get credit for them in the model
(checked by validate_data.py). Scales are anchored to the brand's real
online spend and prices so the numbers are plausible. Sales are NOT
changed here (their season was adjusted before, in indian_season.py). The seed is fixed, so every run gives the same data.
Exception, by choice: in the India dataset TV, Outdoor and Sampling have campaigns before every Indian festival,
with the largest one in Diwali week (OFFLINE_PLAN = "festive"). They then follow the season, so their link with
sales is an assumption and not a finding. OFFLINE_PLAN=random gives campaigns at random times.
Assumptions: docs/data/synthetic_data_assumptions.md
"""
import os

import numpy as np
import pandas as pd

import indian_season
from common import BRAND, EXTERNAL, INTERIM, ROOT, SEED, SYNTHETIC, write

rng = np.random.default_rng(SEED)

OFFLINE_PLAN = os.environ.get("OFFLINE_PLAN", "festive")   # "festive" or "random"

# The festive plan of the India dataset (assumptions, fixed before looking at the model). Numbers: spend of the week
# against a usual campaign week. The last number is the shopping week of the festival, the others are the weeks before it.
FESTIVE_WEEKS = {
    "TV":       {"diwali": (1.0, 1.2, 1.6, 2.0, 2.7, 3.3), "holi": (1.8, 2.3), "small": (1.5, 2.0), "other": (1.0,), "burst": 0.3},
    "OUTDOOR":  {"diwali": (1.2, 1.6, 2.3, 3.0), "holi": (1.7, 2.1), "small": (1.4, 1.9), "other": (1.0,), "burst": 0.3},
    "SAMPLING": {"diwali": (2.1, 2.8), "holi": (1.9,), "small": (1.6,), "other": (), "burst": 0.3},
}
# Budget of each plan year in rupees. A plan year starts on the date shown; the festive plan only moves money between weeks.
YEAR_BUDGET = {"2020-11-23": {"TV": 36_840_000, "OUTDOOR": 14_410_000, "SAMPLING": 1_550_000},
               "2021-05-24": {"TV": 85_800_000, "OUTDOOR": 26_580_000, "SAMPLING": 4_150_000},
               "2022-05-23": {"TV": 96_070_000, "OUTDOOR": 20_840_000, "SAMPLING": 2_760_000},
               "2023-05-22": {"TV": 80_450_000, "OUTDOOR": 25_790_000, "SAMPLING": 4_780_000}}


def festive_plan(name: str, burst: np.ndarray, dates: pd.Series, zone_id: int) -> tuple:
    """Weekly spend of one offline channel with campaigns around the Indian festivals. Returns (spend, cost factor).

    1. A campaign before every festival (FESTIVE_WEEKS): it grows to its largest week, the shopping week of the festival.
       Diwali has the longest and largest campaign, then Holi and the small festivals. Dussehra, Christmas, Independence
       Day, Janmashtami and Republic Day get one week of TV and Outdoor.
    2. The random bursts stay in the other weeks, at 0.3 of the size, so that the channel also runs without a festival.
       None in the four weeks after Diwali week.
    3. Every campaign has its own size (sd 7%), and every week has noise (AR(1), sd about 8%).
    4. The spend of each plan year is YEAR_BUDGET: the plan moves money between weeks and adds none.
    5. TV rates are 20% higher in the Diwali campaign.
    Own random stream, so the other tables do not change.
    """
    g = np.random.default_rng([SEED, zone_id, 20 + list(FESTIVE_WEEKS).index(name)])
    dates, rule, week = pd.Series(pd.to_datetime(dates)).reset_index(drop=True), FESTIVE_WEEKS[name], pd.Timedelta(weeks=1)
    n = len(dates)
    diwali = [indian_season.diwali_week(y) for y in indian_season.DIWALI]
    campaigns = [(d, rule["diwali"]) for d in diwali]
    for festival, (*_, days) in indian_season.SMALL_FESTIVALS.items():
        campaigns += [(indian_season.shopping_week(d), rule["holi" if festival == "Holi" else "small"]) for d in days]
    for _, days in [v for v in indian_season.OTHER_FESTIVALS.values() if v[0] > 0.04]:      # the larger ones
        campaigns += [(indian_season.shopping_week(d), rule["other"]) for d in days]
    plan, festive = np.zeros(n), np.zeros(n, dtype=bool)
    for main, sizes in campaigns:
        size = np.exp(g.normal(0, 0.07))
        for k, x in enumerate(reversed(sizes)):
            hit = (dates == main - k * week).to_numpy()
            plan[hit] = np.maximum(plan[hit], x * size)
            festive |= hit
    quiet = np.zeros(n, dtype=bool)
    for d in diwali:
        quiet |= ((dates > d) & (dates <= d + 4 * week)).to_numpy()
    plan = np.where(festive, plan, np.where((burst > 0) & ~quiet, rule["burst"], 0.0))
    noise = np.zeros(n)
    for t in range(n):
        noise[t] = (0.5 * noise[t - 1] if t else 0.0) + g.normal(0, 0.07)
    spend = plan * np.exp(noise)
    starts = [pd.Timestamp(d) for d in YEAR_BUDGET] + [pd.Timestamp.max]
    for start, end, budget in zip(starts, starts[1:], YEAR_BUDGET.values()):
        year = ((dates >= start) & (dates < end)).to_numpy()
        spend[year] *= budget[name] / spend[year].sum() if spend[year].sum() else 1.0
    campaign = np.zeros(n, dtype=bool)
    for d in diwali:
        campaign |= ((dates > d - len(rule["diwali"]) * week) & (dates <= d)).to_numpy()
    return spend, np.where(campaign, 1.2 if name == "TV" else 1.0, 1.0)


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


LIMIT = 0.25    # largest allowed |correlation| of a synthetic driver with sales, trend, festivals or season


def calendar_refs(weeks: pd.DataFrame, sales: pd.DataFrame, festival_weeks: set) -> np.ndarray:
    """What a synthetic driver must not follow: real sales, trend, festival weeks, yearly season."""
    a = 2 * np.pi * weeks["week_of_year"].to_numpy() / 52.1775
    fest = weeks["week_id"].isin(festival_weeks).to_numpy().astype(float)
    return np.column_stack([sales["net_sales"].to_numpy(), np.arange(len(weeks)), fest,
                            np.sin(a), np.cos(a), np.sin(2 * a), np.cos(2 * a)])


def max_link(x: np.ndarray, refs: np.ndarray) -> float:
    if np.std(x) == 0:
        return 0.0
    r = [abs(np.corrcoef(x, refs[:, j])[0, 1]) for j in range(refs.shape[1]) if np.std(refs[:, j]) > 0]
    return float(np.nanmax(r))


def independent(first: np.ndarray, redraw, refs: np.ndarray, tries: int = 200) -> np.ndarray:
    """Keep the first draw if it is unrelated to the references; otherwise draw again.

    With few weeks (e.g. 100) a short series can line up with the season by chance;
    redrawing keeps the synthetic data from copying real patterns.
    """
    x = first
    for _ in range(tries):
        if max_link(x, refs) < LIMIT:
            return x
        x = redraw()
    raise RuntimeError("could not draw an independent synthetic series")


def flights(n: int, on: tuple, off: tuple, force_on: np.ndarray) -> np.ndarray:
    """Campaign on/off pattern: bursts of `on` weeks separated by `off` weeks."""
    state = np.zeros(n, dtype=bool)
    t = int(rng.integers(0, off[1]))
    while t < n:
        length = int(rng.integers(on[0], on[1] + 1))
        state[t:t + length] = True
        t += length + int(rng.integers(off[0], off[1] + 1))
    return state | force_on


# Assumed media costs in each currency: (TV per impression, outdoor per impression, per sample)
UNIT_COSTS = {"USD": (30.0 / 1000, 6.0 / 1000, 1.80),      # US working assumptions
              "INR": (200.0 / 1000, 50.0 / 1000, 15.0)}    # Indian working assumptions


def round_list_price(x: np.ndarray, currency: str) -> np.ndarray:
    """Shelf-price style: up to .99 in USD/GBP, up to a whole-rupee price ending in 9 in INR."""
    if currency == "INR":
        return np.ceil((x + 1) / 10) * 10 - 1
    return np.ceil(x + 0.01) - 0.01


def zone_synthetic(zone_id: int, weeks: pd.DataFrame, sales: pd.DataFrame, media: pd.DataFrame,
                   pp: pd.DataFrame, cid: dict, festival_weeks: set, currency: str = "USD") -> tuple:
    """Synthetic tables for one zone (weeks, sales, media and pp limited to that zone, in week order)."""
    n = len(weeks)
    peak = weeks["month_of_year"].isin([11, 12]).to_numpy()   # used only to label promo_type
    online_week = media.groupby("week_id")["spend"].sum().reindex(weeks["week_id"]).fillna(0).to_numpy()
    base_spend = float(np.mean(online_week))                       # real average weekly online spend
    price_before_discount = (sales["gross_sales"] / sales["units"]).to_numpy()
    refs = calendar_refs(weeks, sales, festival_weeks)

    # ---- Offline media (same columns as FACT_MEDIA) ----
    none = np.zeros(n, dtype=bool)
    tv_on = flights(n, (4, 6), (6, 10), force_on=none)          # random bursts
    outdoor_on = flights(n, (4, 5), (8, 12), force_on=none)     # month-long campaigns at random times
    sampling_on = flights(n, (2, 3), (20, 30), force_on=none)   # short pushes twice a year
    tv_cost, outdoor_cost, sample_cost = UNIT_COSTS[currency]
    spec = {  # channel: (on-weeks, share of real online spend, cost per impression or per sample)
        "TV": (tv_on, 0.25, tv_cost),
        "OUTDOOR": (outdoor_on, 0.10, outdoor_cost),
        "SAMPLING": (sampling_on, 0.05, sample_cost),
    }
    patterns = {"TV": ((4, 6), (6, 10)), "OUTDOOR": ((4, 5), (8, 12)), "SAMPLING": ((2, 3), (20, 30))}
    rows = []
    for name, (on, share, unit_cost) in spec.items():
        level = share * base_spend * np.exp(ar1(n, 0.6, 0.12))
        spend = independent(np.where(on, level, 0.0),
                            lambda: np.where(flights(n, *patterns[name], force_on=none),
                                             share * base_spend * np.exp(ar1(n, 0.6, 0.12)), 0.0), refs)
        rate = 1.0
        if BRAND == "aquaveil_india" and OFFLINE_PLAN == "festive":
            spend, rate = festive_plan(name, spend, weeks["week_start_date"], zone_id)
        cost = unit_cost * rate * (1 + rng.normal(0, 0.05, n))          # cost per impression varies a little
        rows.append(pd.DataFrame({"zone_id": zone_id, "week_id": weeks["week_id"].to_numpy(), "channel_id": cid[name],
                                  "spend": spend.round(2), "impressions": np.round(spend / cost).astype(int)}))
    offline = pd.concat(rows, ignore_index=True)

    # ---- Distribution: stable level, small wobble, rare listing changes, stock-out weeks ----
    level = 78 + np.cumsum(np.where(rng.random(n) < 1 / 40, rng.normal(0, 2.5, n), 0.0))  # rare listing gains/losses
    numeric = independent(np.clip(without_calendar(level + ar1(n, 0.8, 0.6), weeks), 40, 95),
                          lambda: np.clip(without_calendar(
                              78 + np.cumsum(np.where(rng.random(n) < 1 / 40, rng.normal(0, 2.5, n), 0.0))
                              + ar1(n, 0.8, 0.6), weeks), 40, 95), refs)
    weighted = np.clip(numeric + 7 + ar1(n, 0.7, 0.5), numeric, 98)
    def draw_stockout():
        x = rng.poisson(0.15, n)
        for start in rng.choice(np.arange(10, n - 4), size=2, replace=False):   # two supply shocks
            x[start:start + int(rng.integers(2, 4))] += rng.integers(2, 6)
        return x
    stockout = independent(draw_stockout(), draw_stockout, refs)
    dist = pd.DataFrame({"zone_id": zone_id, "week_id": weeks["week_id"].to_numpy(),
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
        def draw_ad(scale=scale, active=active):
            if active < 1:   # bursts of advertising covering roughly the target share of weeks
                gap = (round(5 * (1 - active) / active), round(8 * (1 - active) / active))
                on = flights(n, (3, 8), gap, force_on=np.zeros(n, dtype=bool))
            else:
                on = np.ones(n, dtype=bool)
            return np.where(on, scale * base_spend * np.exp(ar1(n, 0.8, 0.15)), 0.0)
        ad = independent(draw_ad(), draw_ad, refs)
        steps = np.cumsum(np.where(rng.random(n) < 1 / 26, rng.normal(0, 0.03, n), 0.0))  # ~2 price changes a year
        promo = rng.random(n) < 0.15
        price = ref_price * rel_price * np.exp(steps) * np.where(promo, 1 - rng.uniform(0.10, 0.25, n), 1.0)
        comp.append(pd.DataFrame({"zone_id": zone_id, "week_id": weeks["week_id"].to_numpy(), "competitor_name": name,
                                  "competitor_ad_spend": ad.round(2), "competitor_price": price.round(2),
                                  "competitor_promotion": promo}))
    comp = pd.concat(comp, ignore_index=True)

    # ---- List price and promotion type (anchored to the real price and discount) ----
    # Shelf price held for a quarter, set at the quarter's highest real price before discount,
    # so it is never below what customers actually paid; rounded up to a shelf price
    quarter_key = weeks["week_start_date"].dt.to_period("Q").astype(str).to_numpy()
    list_price = pd.Series(price_before_discount).groupby(quarter_key).transform("max").to_numpy()
    list_price = round_list_price(list_price, currency)
    dr = pp["discount_rate"].to_numpy()
    mad = np.median(np.abs(dr - np.median(dr)))
    is_promo = dr > np.median(dr) + 1.5 * mad                             # real deep-discount weeks
    other = rng.choice(["percent_off", "bundle", "free_shipping"], size=n, p=[0.5, 0.3, 0.2])
    promo_type = np.where(is_promo, np.where(peak, "seasonal_sale", other), "none")
    if BRAND == "aquaveil_india" and indian_season.ON:                  # festive offers are money off
        promo_type = np.where(indian_season.festive_offer(weeks["week_start_date"]) > 0, "percent_off", promo_type)
    price_syn = pd.DataFrame({"price_promotion_id": pp["price_promotion_id"].to_numpy(),
                              "list_price": list_price.round(2), "promo_type": promo_type})
    return offline, dist, comp, price_syn


def outlet_synthetic(zone_id: int, weeks: pd.DataFrame, sales: pd.DataFrame, outlets: pd.DataFrame) -> pd.DataFrame:
    """Split each week's real net sales by outlet type. Shares follow Indian FMCG channel figures:
    supermarkets (modern trade) about 12%, quick-commerce growing from about 1% to 6%, kirana the rest.
    The totals are the real sales; only the split is generated (own random stream, so the other
    synthetic tables do not change)."""
    g = np.random.default_rng([SEED, zone_id, 7])
    n = len(weeks)
    t = np.arange(n) / max(n - 1, 1)
    quick = 0.01 * np.exp(np.log(6) * t) * np.exp(np.cumsum(g.normal(0, 0.02, n)) * 0.3 + g.normal(0, 0.04, n))
    superm = 0.12 + 0.01 * t
    e = np.zeros(n)
    for i in range(n):                                   # AR(1) wobble around the supermarket level
        e[i] = (0.8 * e[i - 1] if i else 0) + g.normal(0, 0.004)
    superm = superm + e
    share = {"SUPERMARKET": superm.round(4), "QUICK_COMMERCE": quick.round(4)}
    share["KIRANA"] = (1 - share["SUPERMARKET"] - share["QUICK_COMMERCE"]).round(4)
    net = sales["net_sales"].to_numpy()
    rows = []
    split = {k: (net * v).round(2) for k, v in share.items() if k != "KIRANA"}
    split["KIRANA"] = (net - sum(split.values())).round(2)    # parts add up to the real total
    oid = dict(zip(outlets["outlet_name"], outlets["outlet_id"]))
    for name in outlets["outlet_name"]:
        rows.append(pd.DataFrame({"zone_id": zone_id, "week_id": weeks["week_id"].to_numpy(),
                                  "outlet_id": oid[name], "sales_share": share[name], "net_sales": split[name]}))
    return pd.concat(rows, ignore_index=True)


def india_macro_synthetic(macro: pd.DataFrame, weeks: pd.DataFrame, sales: pd.DataFrame,
                          festival_weeks: set) -> pd.DataFrame:
    """Monthly retail_sales_index and the missing fuel_price months for an Indian zone.

    retail_sales_index (2021 average = 100): stable level with month-to-month memory and noise,
    plus the second COVID wave (April-June 2021). No trend or season, so it cannot copy sales.
    fuel_price before December 2021 (Rs per litre, Delhi petrol): a path from the official
    FY 2020-21 average (Rs 80.84) rising so that, with the official prices from December 2021,
    the FY 2021-22 average equals the official Rs 98.05 (PPAC), plus small monthly noise.
    """
    months = pd.to_datetime(macro["month_start"]).reset_index(drop=True)
    n = len(months)
    week_month = weeks["month_start"] - pd.DateOffset(months=1)           # retail sales enters lagged
    refs = calendar_refs(weeks, sales, festival_weeks)
    wave = pd.Series(0.0, index=range(n))
    for d, v in [("2021-04-01", -0.06), ("2021-05-01", -0.10), ("2021-06-01", -0.04)]:
        wave[months == pd.Timestamp(d)] = v

    def draw_retail():
        x = 100 * np.exp(ar1(n, 0.8, 0.015) + wave.to_numpy())
        return x / x[months.dt.year == 2021].mean() * 100
    def weekly(x):
        return pd.Series(x, index=months).reindex(week_month).to_numpy()
    retail = draw_retail()
    for _ in range(200):
        if max_link(weekly(retail), refs) < LIMIT:
            break
        retail = draw_retail()

    fuel = macro["fuel_price"].to_numpy(dtype=float).copy()
    missing = np.isnan(fuel)
    fy = pd.read_csv(EXTERNAL / "ppac_petrol_delhi_fy_average.csv").set_index("financial_year")["avg_petrol_rs_per_litre"]
    k = np.arange(missing.sum())
    noise = ar1(len(k), 0.7, 0.6)
    a = float(fy["2020-21"])
    fy22 = months.between("2021-04-01", "2022-03-01").to_numpy()
    syn22 = fy22[missing]                                         # synthetic months inside FY 2021-22
    real22 = np.nansum(fuel[fy22 & ~missing])
    # a + (b - a) * k / K + noise, with b chosen so the FY 2021-22 average is the official one
    K = k.max()
    need = float(fy["2021-22"]) * fy22.sum() - real22 - (a * syn22.sum() + noise[syn22].sum())
    b = a + need / (k[syn22] / K).sum()
    fuel[missing] = a + (b - a) * k / K + noise
    return pd.DataFrame({"zone_id": macro["zone_id"].to_numpy(), "month_start": macro["month_start"].to_numpy(),
                         "retail_sales_index": np.round(retail, 2), "fuel_price": np.round(fuel, 2),
                         "fuel_price_synthetic": missing})


def main() -> None:
    weeks = pd.read_csv(INTERIM / "dim_week.csv", parse_dates=["week_start_date", "month_start"])
    sales = pd.read_csv(INTERIM / "fact_weekly_sales.csv")
    media = pd.read_csv(INTERIM / "fact_media.csv")
    pp = pd.read_csv(INTERIM / "fact_price_promotion.csv")
    chans = pd.read_csv(INTERIM / "dim_channel.csv")
    cid = dict(zip(chans["channel_name"], chans["channel_id"]))
    fest = pd.read_csv(INTERIM / "dim_festival.csv")
    zones = pd.read_csv(INTERIM / "dim_zone.csv")
    macro = pd.read_csv(INTERIM / "fact_macro_monthly.csv")
    outlets = pd.read_csv(INTERIM / "dim_outlet.csv")

    parts = [[], [], [], []]
    for zone_id in sorted(sales["zone_id"].unique()):          # each zone gets its own synthetic series
        s = sales[sales["zone_id"] == zone_id].sort_values("week_id")
        w = weeks[weeks["week_id"].isin(s["week_id"])].sort_values("week_id").reset_index(drop=True)
        for i, df in enumerate(zone_synthetic(int(zone_id), w, s.reset_index(drop=True),
                                              media[media["zone_id"] == zone_id],
                                              pp[pp["zone_id"] == zone_id].sort_values("week_id"), cid,
                                              set(fest.loc[fest["zone_id"] == zone_id, "week_id"]),
                                              zones.set_index("zone_id").loc[zone_id, "currency_code"])):
            parts[i].append(df)
    offline, dist, comp, price_syn = (pd.concat(p, ignore_index=True) for p in parts)

    start = int(media["media_id"].max()) + 1
    offline.insert(0, "media_id", range(start, start + len(offline)))
    dist.insert(0, "distribution_id", range(1, len(dist) + 1))
    comp = comp.sort_values(["zone_id", "week_id", "competitor_name"]).reset_index(drop=True)
    comp.insert(0, "competitor_activity_id", range(1, len(comp) + 1))

    outputs = [("fact_media_offline", offline), ("fact_distribution", dist),
               ("fact_competitor", comp), ("price_promotion_synthetic", price_syn)]
    india = zones.loc[zones["country_code"] == "IN", "zone_id"]
    if len(india):
        msyn = []
        for zone_id in india:
            s = sales[sales["zone_id"] == zone_id].sort_values("week_id").reset_index(drop=True)
            w = weeks[weeks["week_id"].isin(s["week_id"])].sort_values("week_id").reset_index(drop=True)
            msyn.append(india_macro_synthetic(macro[macro["zone_id"] == zone_id].sort_values("month_start"), w, s,
                                              set(fest.loc[fest["zone_id"] == zone_id, "week_id"])))
        outputs.append(("macro_synthetic", pd.concat(msyn, ignore_index=True)))
    osales = []
    for zone_id in sorted(sales["zone_id"].unique()):
        s = sales[sales["zone_id"] == zone_id].sort_values("week_id").reset_index(drop=True)
        w = weeks[weeks["week_id"].isin(s["week_id"])].sort_values("week_id").reset_index(drop=True)
        osales.append(outlet_synthetic(int(zone_id), w, s, outlets))
    osales = pd.concat(osales, ignore_index=True).sort_values(["zone_id", "week_id", "outlet_id"]).reset_index(drop=True)
    osales.insert(0, "outlet_sales_id", range(1, len(osales) + 1))
    outputs.append(("fact_outlet_sales", osales))
    for name, df in outputs:
        p = write(df, SYNTHETIC, name)
        print(f"{p.relative_to(ROOT)}: {len(df)} rows")


if __name__ == "__main__":
    main()
