"""Give the India dataset an Indian sales season (mentor decisions, 28 and 31 December 2026; festivals raised on 2 January 2027).

The 15 Conjura brands sell mostly in Western countries, so their weekly sales peak in Black Friday week (2.9-4.1 times
a usual week) and not before Diwali. This step changes the SEASON of the real series; it does not invent a new series:

  1. Move:   the 7 weeks around Black Friday (3 before to 3 after) move to the festive season, so that Black Friday
             week becomes Diwali week (the last 7 shopping days up to Diwali) and the week after it becomes the week
             before Diwali week (home cleaning starts). The usual weeks that were there slide to November-December.
             Every week keeps its own sales, ad spend, channel mix and impressions, so the link between ads and sales
             moves with it.
  2. Shrink: a festive week in Indian home care is not 3-4 times a usual week. The distance of these weeks (and of the
             three weeks from Christmas to the New Year sales) from the usual level is reduced by one power, the same for sales and ad spend, so
             that Diwali week is PEAK times a usual week on average.
  3. Raise:  no festival week is below a normal week (the median of the weeks WITHOUT a festival among the 13 weeks
             around it). If the week of a festival is below its target, its sales are raised to the target, and its
             online ads rise by the same factor (as in Diwali week), so the sales per rupee of ads in that week stay
             as they were. A week that is already higher stays as it is. Targets: shopping festivals (SMALL_FESTIVALS)
             7-10%, the other public holidays (OTHER_FESTIVALS) 4-6%.
             The size is random around the target. People shop before a festival, so its week is the one with most of
             the 7 days up to it (a festival on Monday, Tuesday or Wednesday counts for the week before).
  4. Scale:  sales and ad spend are multiplied by one common factor, so that yearly online ad spend stays the same
             (about Rs 80 crore, as in the use case). One factor for both does not change any ROI.
  5. Offers: brands give offers in festive weeks. The discount rate of these weeks is set to OFFER (unless the real one
             is higher). Net sales stay the same: more units are sold at a lower price.

PEAK, the festival targets and OFFER are ASSUMPTIONS; no public source gives weekly sales of Indian home care by festival. The
festivals and their uplifts follow a simulated Indian FMCG sample dataset. There the best Diwali weeks are 1.25-1.4
times a usual week in all outlets; 1.5 is used here because these are sales of online shops, which rise more in the
festive season (Redseer: about 3.5 times for all online products in the first 11 days of the 2025 festive sale).
docs/data/indian_season.md shows the results with other values of PEAK (DIWALI_PEAK=1.3 make dataset).
Diwali 2020 (14 November) is before the first week of the data, so the Black Friday peak of 2020 is only flattened.
The original values stay in data/processed/<dataset>/season_adjustment.csv. INDIAN_SEASON=off gives the earlier data.
"""
import os

import numpy as np
import pandas as pd

from common import SEED

ON = os.environ.get("INDIAN_SEASON", "on") != "off"
PEAK = float(os.environ.get("DIWALI_PEAK", 1.5))    # Diwali week / usual week, average of the seasons
KEEP_2020 = 0.10            # share of the (log) Black Friday 2020 peak that is kept
BEFORE, AFTER = 3, 3        # weeks of the block before and after Black Friday week

DIWALI = {2021: "2021-11-04", 2022: "2022-10-24", 2023: "2023-11-12"}      # gazetted dates (dim_festival)
SMALL_FESTIVALS = {                                                       # name: (sales target, dates); a model input
    "Holi": (0.10, ["2021-03-29", "2022-03-18", "2023-03-08", "2024-03-25"]),
    "Id-ul-Fitr": (0.08, ["2021-05-14", "2022-05-03", "2023-04-22", "2024-04-11"]),
    "Raksha Bandhan": (0.08, ["2021-08-22", "2022-08-11", "2023-08-30"]),
    "Onam": (0.08, ["2021-08-21", "2022-09-08", "2023-08-29"]),
    "Ganesh Chaturthi": (0.08, ["2021-09-10", "2022-08-31", "2023-09-19"]),
    "Pongal": (0.07, ["2021-01-14", "2022-01-14", "2023-01-15", "2024-01-15"]),
}
OTHER_FESTIVALS = {                     # the other public holidays of dim_festival: (sales target, dates)
    "Dussehra": (0.06, ["2021-10-15", "2022-10-05", "2023-10-24"]),
    "Christmas Day": (0.05, ["2020-12-25", "2021-12-25", "2022-12-25", "2023-12-25"]),
    "Independence Day": (0.05, ["2021-08-15", "2022-08-15", "2023-08-15"]),
    "Janmashtami": (0.05, ["2021-08-30", "2022-08-19", "2023-09-07"]),
    "Republic Day": (0.05, ["2021-01-26", "2022-01-26", "2023-01-26", "2024-01-26"]),
    "Buddha Purnima": (0.04, ["2021-05-26", "2022-05-16", "2023-05-05"]),
    "Good Friday": (0.04, ["2021-04-02", "2022-04-15", "2023-04-07", "2024-03-29"]),
    "Guru Nanak's Birthday": (0.04, ["2020-11-30", "2021-11-19", "2022-11-08", "2023-11-27"]),
    "Id-ul-Zuha (Bakrid)": (0.04, ["2021-07-21", "2022-07-10", "2023-06-29"]),
    "Maha Shivratri": (0.04, ["2022-03-01"]),
    "Mahatma Gandhi's Birthday": (0.04, ["2021-10-02", "2022-10-02", "2023-10-02"]),
    "Mahavir Jayanti": (0.04, ["2021-04-25", "2022-04-14", "2023-04-04", "2024-04-21"]),
    "Milad-un-Nabi": (0.04, ["2021-10-19", "2022-10-09", "2023-09-28"]),
    "Muharram": (0.04, ["2021-08-19", "2022-08-09", "2023-07-29"]),
    "Ram Navami": (0.04, ["2021-04-21", "2023-03-30", "2024-04-17"]),
}
OFFER = {"Diwali week": 0.12, "Week before Diwali": 0.10, "Holi": 0.105, "Id-ul-Fitr": 0.10, "Raksha Bandhan": 0.10,
         "Onam": 0.095, "Ganesh Chaturthi": 0.095, "Pongal": 0.095}           # discount rate of the festive weeks


def monday(d) -> pd.Timestamp:
    d = pd.Timestamp(d)
    return d - pd.Timedelta(days=d.weekday())


def black_friday_week(year: int) -> pd.Timestamp:
    first = pd.Timestamp(year, 11, 1)
    return monday(first + pd.Timedelta(days=(3 - first.weekday()) % 7 + 22))      # day after the 4th Thursday


def shopping_week(day) -> pd.Timestamp:
    """The week with most of the 7 shopping days that end on a festival."""
    return monday(pd.Timestamp(day) - pd.Timedelta(days=3))


def diwali_week(year: int) -> pd.Timestamp:
    return shopping_week(DIWALI[year])


def festive_calendar(dates: pd.Series) -> pd.DataFrame:
    """0/1 flags of the Indian season for each Monday week (also used by the features)."""
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    week = pd.Timedelta(weeks=1)
    main = [diwali_week(y) for y in DIWALI]
    small = {shopping_week(d) for *_, days in SMALL_FESTIVALS.values() for d in days}
    block = {d + k * week for d in main for k in range(-BEFORE - 1, AFTER)}
    return pd.DataFrame({"diwali_week": dates.isin(main), "pre_diwali_week": dates.isin([d - week for d in main]),
                         "festive_buildup": dates.isin([d - k * week for d in main for k in (2, 3)]),
                         "small_festival_week": dates.isin(small - block)}).astype(int)


def festive_offer(dates: pd.Series) -> np.ndarray:
    """Discount rate of the offer in each week (0 = no festive offer)."""
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    small, offer = festive_calendar(dates)["small_festival_week"].to_numpy() == 1, np.zeros(len(dates))
    weeks = [(diwali_week(y), OFFER["Diwali week"], True) for y in DIWALI]
    weeks += [(diwali_week(y) - pd.Timedelta(weeks=1), OFFER["Week before Diwali"], True) for y in DIWALI]
    weeks += [(shopping_week(d), OFFER[f], False) for f, (*_, days) in SMALL_FESTIVALS.items() for d in days]
    for week, rate, always in weeks:
        hit = (dates == week).to_numpy() & (always | small)
        offer[hit] = np.maximum(offer[hit], rate)
    return offer


def festival_weeks(dates: pd.Series) -> np.ndarray:
    """True in the week of any festival, in Diwali week and in the week before it."""
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    days = {shopping_week(d) for *_, festival in {**SMALL_FESTIVALS, **OTHER_FESTIVALS}.values() for d in festival}
    cal = festive_calendar(dates)
    return dates.isin(days).to_numpy() | (cal["diwali_week"] + cal["pre_diwali_week"]).to_numpy().astype(bool)


def normal(x: np.ndarray, festival: np.ndarray) -> np.ndarray:
    """A normal week: the median of the weeks without a festival among the 13 weeks around each week."""
    usual = pd.Series(np.where(festival, np.nan, x))
    return usual.rolling(13, center=True, min_periods=3).median().interpolate(limit_direction="both").to_numpy()


def level(x: np.ndarray, usual: np.ndarray) -> np.ndarray:
    """Usual weekly level: median of the 9 nearest usual weeks on a log scale, joined by straight lines across the season."""
    i = np.flatnonzero(usual)
    med = pd.Series(np.log(x[i])).rolling(9, center=True, min_periods=5).median().to_numpy()
    return np.exp(np.interp(np.arange(len(x)), i, med))


def plan(dates: pd.Series) -> pd.DataFrame:
    """For each week of the new series: the week its values come from, and how it is treated."""
    dates = pd.to_datetime(pd.Series(dates)).reset_index(drop=True)
    pos = {d: i for i, d in enumerate(dates)}
    source, kind = np.arange(len(dates)), np.array(["usual"] * len(dates), dtype=object)
    for year in range(dates.min().year, dates.max().year + 1):
        bf = pos.get(black_friday_week(year))
        if bf is None:
            continue
        if year in DIWALI:
            main = pos[diwali_week(year)]
            shift = bf - (main - 1)                                        # weeks the block moves earlier
            old = np.arange(bf - BEFORE, bf + AFTER + 1)
            new = old - shift
            slide = np.arange(new[0], old[0])                              # usual weeks that make room
            source[new], kind[new] = old, "festive"
            source[slide + len(old)], kind[slide + len(old)] = slide, "slid"
            source[[main - 1, main]] = source[[main, main - 1]]            # the peak is Diwali week, the week before is second
        else:
            kind[max(bf - BEFORE, 0):bf + AFTER + 1] = "flattened"
        kind[bf + AFTER + 1:bf + AFTER + 4] = "year_end"
    return pd.DataFrame({"week_start_date": dates, "source": source, "kind": kind})


def apply(weeks: pd.DataFrame, sales: pd.DataFrame, media: pd.DataFrame, pp: pd.DataFrame):
    """Adjusted copies of the sales, media and price tables, and a table that shows the change of each week."""
    dates = weeks.sort_values("week_id")["week_start_date"].reset_index(drop=True)
    order = {w: i for i, w in enumerate(sorted(weeks["week_id"]))}
    if sales["zone_id"].nunique() != 1:
        raise SystemExit("the Indian season is defined for the one-zone India dataset")
    s, p = sales.copy(), pp.copy()
    if not (s["week_id"].map(order).to_numpy() == np.arange(len(dates))).all():
        raise SystemExit("weekly sales are not in week order")
    m = plan(dates)
    src, kind = m["source"].to_numpy(), m["kind"].to_numpy()

    western = np.zeros(len(dates), dtype=bool)                             # weeks left out when measuring the level
    for year in range(dates.min().year, dates.max().year + 1):
        d = (dates - black_friday_week(year)).dt.days / 7
        western |= d.between(-BEFORE, AFTER + 3).to_numpy()
    usual = ~western
    net, spend = s["net_sales"].to_numpy(float), media.groupby("week_id")["spend"].sum().sort_index().to_numpy(float)
    L_net, L_spend, rate = level(net, usual), level(spend, usual), p["discount_rate"].to_numpy(float)
    L_rate = level(rate, usual)

    peak = [i for i, d in enumerate(dates) if d in {diwali_week(y) for y in DIWALI}]
    power = np.log(PEAK) / np.mean(np.log(net[src[peak]] / L_net[src[peak]]))
    k = np.select([np.isin(kind, ["festive", "year_end"]), kind == "flattened"], [power, KEEP_2020], 1.0)

    def reseason(x, L):
        """Ratio to the usual level of the source week, shrunk, times the usual level of the new week."""
        return (x[src] / L[src]) ** k * L

    new_net, new_spend, new_rate = reseason(net, L_net), reseason(spend, L_spend), reseason(rate, L_rate)
    offer = festive_offer(dates)
    offer_rate = np.maximum(new_rate, offer)                               # a real discount that is higher stays
    target, name = np.zeros(len(dates)), np.array([""] * len(dates), dtype=object)
    rng = np.random.default_rng([SEED, 28])
    for fest, (size, days) in {**SMALL_FESTIVALS, **OTHER_FESTIVALS}.items():
        for day in days:
            i, draw = order_of(dates, day), float(np.clip(rng.normal(1, 0.3), 0.5, 1.5))
            if i is not None:                                              # two festivals in one week: the larger target
                target[i] = max(target[i], size * draw)
                name[i] = f"{name[i]} + {fest}".strip(" +")
    before = new_net
    festival, cal = festival_weeks(dates), festive_calendar(dates)
    diwali = (cal["diwali_week"] + cal["pre_diwali_week"]).to_numpy() == 1
    target[diwali] = 0.0                                                   # the Diwali peak is set in step 2
    new_net = np.where(target > 0, np.maximum(new_net, normal(new_net, festival) * (1 + target)), new_net)
    new_spend = new_spend * new_net / before
    uplift = new_net / before - 1
    scale = spend.sum() / new_spend.sum()
    new_net, new_spend = new_net * scale, new_spend * scale

    f_net, f_spend = new_net / net[src], new_spend / spend[src]             # factor on the values of the source week
    for c in ("orders", "units"):
        more = (1 - new_rate) / (1 - offer_rate) if c == "units" else 1.0   # a lower price, so more units for the same sales
        s[c] = np.round(s[c].to_numpy()[src] * f_net * more).astype(int)
    new_rate = offer_rate
    s["net_sales"] = new_net.round(2)
    s["gross_sales"] = (new_net / (1 - new_rate)).round(2)
    p["discount_rate"] = new_rate.round(6)
    p["gross_discount"] = (s["gross_sales"] - s["net_sales"]).round(2)
    p["avg_selling_price"] = (s["net_sales"] / s["units"]).round(4)
    p["avg_unit_value"] = (s["gross_sales"] / s["units"]).round(4)

    ids = sorted(order)
    out = []
    for i, w in enumerate(ids):
        g = media[media["week_id"] == ids[src[i]]].copy()
        g["week_id"], g["spend"] = w, (g["spend"] * f_spend[i]).round(2)
        g["impressions"] = (g["impressions"] * f_spend[i]).round().astype(int)
        out.append(g)
    md = pd.concat(out).sort_values(["zone_id", "week_id", "channel_id"]).reset_index(drop=True)
    md["media_id"] = range(1, len(md) + 1)

    log = pd.DataFrame({"week_id": ids, "week_start_date": dates, "treatment": kind,
                        "values_from_week": dates.to_numpy()[src], "festival": name, "festival_uplift": uplift.round(4), "festive_offer": offer,
                        "original_net_sales": net.round(2), "net_sales": new_net.round(2),
                        "original_online_spend": spend.round(2), "online_spend": new_spend.round(2),
                        "usual_level_original": L_net.round(2)})
    log.attrs.update(power=float(power), scale=float(scale))
    return s, md, p, log


def order_of(dates: pd.Series, day: str):
    hit = np.flatnonzero((dates == shopping_week(day)).to_numpy())
    return int(hit[0]) if len(hit) else None
