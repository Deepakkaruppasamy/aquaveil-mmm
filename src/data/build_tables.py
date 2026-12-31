"""Build the real ER tables from the Conjura file (data/raw -> data/interim).

Rows of the chosen dataset (common.load_days: 15 brands converted to rupees and combined
into one zone, India, or a single brand) are summed into Monday weeks;
incomplete first and last weeks are dropped. A blank spend, click or
impression value means the channel was not running that day and is read as 0.

The India dataset then gets an Indian sales season (indian_season.py): the Black Friday peak moves to Diwali
week and becomes smaller, and festive weeks get offers. The original weekly values are kept in data/processed/<dataset>/season_adjustment.csv.

Tables with no real data (distribution, competitor) and tables that need
public downloads (festival, macro) are written with headers only.
"""
import pandas as pd

import indian_season
from common import (BRAND, COUNTRY_CODES, INTERIM, MODEL_GROUP, OFFLINE_CHANNELS, ONLINE_CHANNELS, OUTLETS, PROCESSED, ROOT,
                    load_days, week_id, write)


def full_weeks(df: pd.DataFrame) -> pd.DataFrame:
    """Keep only weeks with all 7 days for that zone."""
    days = df.groupby(["zone_name", "week_start_date"])["DATE_DAY"].nunique()
    keep = days[days == 7].index
    return df.set_index(["zone_name", "week_start_date"]).loc[keep].reset_index()


def main(brand: str = BRAND) -> None:
    df = full_weeks(load_days(brand))

    # DIM_ZONE
    zones = (df.groupby("zone_name")["CURRENCY_CODE"].first().reset_index()
               .rename(columns={"CURRENCY_CODE": "currency_code"}))
    zones.insert(0, "zone_id", range(1, len(zones) + 1))
    zones["country_code"] = zones["zone_name"].map(COUNTRY_CODES)
    zones = zones[["zone_id", "zone_name", "country_code", "currency_code"]]

    # DIM_WEEK
    mondays = pd.Series(sorted(df["week_start_date"].unique()), name="week_start_date")
    weeks = pd.DataFrame({"week_id": week_id(mondays), "week_start_date": mondays})
    weeks["month_start"] = weeks["week_start_date"].dt.to_period("M").dt.to_timestamp()
    weeks["week_of_year"] = weeks["week_start_date"].dt.isocalendar()["week"].astype(int)
    weeks["month_of_year"] = weeks["week_start_date"].dt.month
    weeks["quarter"] = weeks["week_start_date"].dt.quarter

    # DIM_CHANNEL: 9 Conjura channels (online) + 3 use-case channels (offline)
    chans = {**ONLINE_CHANNELS, **OFFLINE_CHANNELS}
    channels = pd.DataFrame([(i + 1, name, mt, grp) for i, (name, (mt, grp)) in enumerate(chans.items())],
                            columns=["channel_id", "channel_name", "media_type", "channel_group"])
    channels["model_group"] = channels["channel_name"].map(MODEL_GROUP)

    # DIM_OUTLET: the use case's three outlet types
    outlets = pd.DataFrame([(i + 1, name, trade) for i, (name, trade) in enumerate(OUTLETS.items())],
                           columns=["outlet_id", "outlet_name", "trade_type"])

    zid = dict(zip(zones["zone_name"], zones["zone_id"]))
    wid = dict(zip(weeks["week_start_date"], weeks["week_id"]))
    df["zone_id"] = df["zone_name"].map(zid)
    df["week_id"] = df["week_start_date"].map(wid)
    keys = ["zone_id", "week_id"]

    # FACT_WEEKLY_SALES
    s = df.groupby(keys)[["ALL_PURCHASES", "ALL_PURCHASES_UNITS", "ALL_PURCHASES_ORIGINAL_PRICE",
                          "ALL_PURCHASES_GROSS_DISCOUNT"]].sum().reset_index()
    sales = pd.DataFrame({"sales_id": range(1, len(s) + 1), "zone_id": s["zone_id"], "week_id": s["week_id"],
                          "orders": s["ALL_PURCHASES"].round().astype(int),
                          "units": s["ALL_PURCHASES_UNITS"].round().astype(int),
                          "gross_sales": s["ALL_PURCHASES_ORIGINAL_PRICE"].round(2),
                          "net_sales": (s["ALL_PURCHASES_ORIGINAL_PRICE"] - s["ALL_PURCHASES_GROSS_DISCOUNT"]).round(2)})

    # FACT_PRICE_PROMOTION (list_price and promo_type have no real data)
    pp = pd.DataFrame({"price_promotion_id": range(1, len(s) + 1), "zone_id": s["zone_id"], "week_id": s["week_id"],
                       "list_price": pd.NA,
                       "gross_discount": s["ALL_PURCHASES_GROSS_DISCOUNT"].round(2),
                       "avg_selling_price": (sales["net_sales"] / sales["units"]).round(4),
                       # value of an item before discount: moves with the product mix, not with promotions
                       "avg_unit_value": (s["ALL_PURCHASES_ORIGINAL_PRICE"] / s["ALL_PURCHASES_UNITS"]).round(4),
                       "discount_rate": (s["ALL_PURCHASES_GROSS_DISCOUNT"] / s["ALL_PURCHASES_ORIGINAL_PRICE"]).round(6),
                       "promo_type": pd.NA})

    # FACT_MEDIA (online, real): one row per zone, week and active channel
    rows = []
    for name in ONLINE_CHANNELS:
        sp, im = f"{name}_SPEND", f"{name}_IMPRESSIONS"
        used = df.groupby("zone_id")[[sp, im]].sum().fillna(0).sum(axis=1)
        zones_used = used[used > 0].index         # zones where the channel was ever used (e.g. no TikTok)
        if zones_used.empty:
            continue
        g = df[df["zone_id"].isin(zones_used)].groupby(keys)[[sp, im]].sum(min_count=0).fillna(0).reset_index()
        g["channel_id"] = int(channels.loc[channels["channel_name"] == name, "channel_id"].iloc[0])
        rows.append(g.rename(columns={sp: "spend", im: "impressions"}))
    media = pd.concat(rows, ignore_index=True).sort_values(keys + ["channel_id"]).reset_index(drop=True)
    media.insert(0, "media_id", range(1, len(media) + 1))
    media["spend"] = media["spend"].round(2)
    media["impressions"] = media["impressions"].round().astype(int)
    media = media[["media_id", "zone_id", "week_id", "channel_id", "spend", "impressions"]]

    # Indian sales season: sales, online media and discounts move together (India dataset only)
    if brand == "aquaveil_india" and indian_season.ON:
        sales, media, pp, change = indian_season.apply(weeks, sales, media, pp)
        write(change, PROCESSED, "season_adjustment")

    # Headers only: no real data / waiting for public downloads
    dist = pd.DataFrame(columns=["distribution_id", "zone_id", "week_id", "numeric_distribution_pct",
                                 "weighted_distribution_pct", "stockout_days"])
    comp = pd.DataFrame(columns=["competitor_activity_id", "zone_id", "week_id", "competitor_name",
                                 "competitor_ad_spend", "competitor_price", "competitor_promotion"])
    fest = pd.DataFrame(columns=["festival_id", "zone_id", "week_id", "festival_name", "festival_date",
                                 "festival_type"])
    macro = pd.DataFrame(columns=["macro_id", "zone_id", "month_start", "cpi_index", "unemployment_rate",
                                  "consumer_confidence", "retail_sales_index", "interest_rate_3m",
                                  "fuel_price", "covid_stringency"])

    for name, t in [("dim_zone", zones), ("dim_week", weeks), ("dim_channel", channels),
                    ("dim_outlet", outlets), ("dim_festival", fest), ("fact_weekly_sales", sales), ("fact_media", media),
                    ("fact_price_promotion", pp), ("fact_distribution", dist),
                    ("fact_competitor", comp), ("fact_macro_monthly", macro)]:
        p = write(t, INTERIM, name)
        print(f"{p.relative_to(ROOT)}: {len(t)} rows")


if __name__ == "__main__":
    main()
