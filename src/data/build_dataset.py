"""Combine real and synthetic tables and build the weekly modelling dataset.

data/interim (real) + data/synthetic (generated)
    -> data/processed/tables/<entity>.csv     one file per ER entity
    -> data/processed/weekly_modelling_dataset.csv

Macro factors with no free official monthly series (India: retail_sales_index, and fuel_price
before December 2021) are taken from data/synthetic/<dataset>/macro_synthetic.csv.
"""
import numpy as np
import pandas as pd

from common import INTERIM, PROCESSED, SYNTHETIC, write

TABLES = PROCESSED / "tables"
LAGGED = {"cpi_index": "cpi", "unemployment_rate": "unemployment",          # previous month
          "consumer_confidence": "confidence", "retail_sales_index": "retail_sales"}
SAME_MONTH = {"interest_rate_3m": "interest_rate", "fuel_price": "fuel_price",  # same month
              "covid_stringency": "covid_stringency"}


def read(folder, name, **kw):
    return pd.read_csv(folder / f"{name}.csv", **kw)


def main() -> None:
    zones, weeks, chans = read(INTERIM, "dim_zone"), read(INTERIM, "dim_week", parse_dates=["week_start_date", "month_start"]), read(INTERIM, "dim_channel")
    festival, macro = read(INTERIM, "dim_festival"), read(INTERIM, "fact_macro_monthly", parse_dates=["month_start"])
    msyn_path = SYNTHETIC / "macro_synthetic.csv"
    if msyn_path.exists():                                   # fill macro gaps with the generated values
        msyn = read(SYNTHETIC, "macro_synthetic", parse_dates=["month_start"]).set_index(["zone_id", "month_start"])
        macro = macro.set_index(["zone_id", "month_start"])
        for col in ["retail_sales_index", "fuel_price"]:
            macro[col] = macro[col].fillna(msyn[col])
        macro = macro.reset_index()[["macro_id", "zone_id", "month_start", "cpi_index", "unemployment_rate",
                                     "consumer_confidence", "retail_sales_index", "interest_rate_3m",
                                     "fuel_price", "covid_stringency"]]
    sales = read(INTERIM, "fact_weekly_sales")
    media = pd.concat([read(INTERIM, "fact_media"), read(SYNTHETIC, "fact_media_offline")], ignore_index=True)
    pp = (read(INTERIM, "fact_price_promotion").drop(columns=["list_price", "promo_type"])
          .merge(read(SYNTHETIC, "price_promotion_synthetic"), on="price_promotion_id"))
    pp = pp[["price_promotion_id", "zone_id", "week_id", "list_price", "gross_discount",
             "avg_selling_price", "avg_unit_value", "discount_rate", "promo_type"]]
    dist, comp = read(SYNTHETIC, "fact_distribution"), read(SYNTHETIC, "fact_competitor")
    outlets, osales = read(INTERIM, "dim_outlet"), read(SYNTHETIC, "fact_outlet_sales")

    for name, t in [("dim_zone", zones), ("dim_week", weeks), ("dim_channel", chans), ("dim_outlet", outlets),
                    ("dim_festival", festival),
                    ("fact_weekly_sales", sales), ("fact_media", media), ("fact_price_promotion", pp),
                    ("fact_distribution", dist), ("fact_competitor", comp), ("fact_outlet_sales", osales),
                    ("fact_macro_monthly", macro)]:
        write(t, TABLES, name)

    # ---- WEEKLY_MODELLING_DATASET: one row per zone and week ----
    keys = ["zone_id", "week_id"]
    m = sales[keys + ["net_sales"]].merge(weeks[["week_id", "week_start_date", "month_start", "week_of_year"]], on="week_id")

    named = media.merge(chans[["channel_id", "model_group"]], on="channel_id")   # grouped channels
    for col in ["spend", "impressions"]:
        wide = named.pivot_table(index=keys, columns="model_group", values=col, aggfunc="sum", fill_value=0)
        wide.columns = [f"{col}_{c.lower()}" for c in wide.columns]
        m = m.merge(wide.reset_index(), on=keys, how="left")

    # Price: discount_rate is the price/promotion driver (a %, not affected by which products sell);
    # avg_unit_value controls for the product mix. avg_selling_price mixes both, so it is not used.
    m = m.merge(pp[keys + ["avg_unit_value", "discount_rate"]], on=keys, how="left")
    m = m.merge(dist[keys + ["weighted_distribution_pct", "stockout_days"]]
                .rename(columns={"weighted_distribution_pct": "distribution_pct"}), on=keys, how="left")
    m = m.merge(comp.groupby(keys)["competitor_ad_spend"].sum().reset_index(), on=keys, how="left")

    fest_weeks = festival[keys].drop_duplicates().assign(festival_flag=1)
    m = m.merge(fest_weeks, on=keys, how="left")
    m["festival_flag"] = m["festival_flag"].fillna(0).astype(int) if len(festival) else pd.NA

    # Macro: previous month for factors published late, same month for the rest
    prev = macro[["zone_id", "month_start", *LAGGED]].rename(columns=LAGGED)
    prev["month_start"] = prev["month_start"] + pd.DateOffset(months=1)   # value of month M used in month M+1
    m = m.merge(prev, on=["zone_id", "month_start"], how="left")
    same = macro[["zone_id", "month_start", *SAME_MONTH]].rename(columns=SAME_MONTH)
    m = m.merge(same, on=["zone_id", "month_start"], how="left")

    # Trend and yearly seasonality (two harmonics of the week of the year)
    m = m.sort_values(keys).reset_index(drop=True)
    order = {w: i for i, w in enumerate(sorted(weeks["week_id"]))}       # same calendar for every zone
    m["trend"] = m["week_id"].map(order)
    angle = 2 * np.pi * m["week_of_year"] / 52.1775
    m["season_sin_1"], m["season_cos_1"] = np.sin(angle).round(6), np.cos(angle).round(6)
    m["season_sin_2"], m["season_cos_2"] = np.sin(2 * angle).round(6), np.cos(2 * angle).round(6)

    m.insert(0, "model_row_id", range(1, len(m) + 1))
    # week_start_date is in DIM_WEEK (join on week_id); the modelling dataset does not store it twice
    m = m.drop(columns=["week_start_date", "month_start", "week_of_year"])
    p = write(m, PROCESSED, "weekly_modelling_dataset")
    print(f"tables: {TABLES.relative_to(PROCESSED.parents[1])} (12 files)")
    print(f"{p.relative_to(PROCESSED.parents[1])}: {len(m)} rows x {m.shape[1]} columns")


if __name__ == "__main__":
    main()
