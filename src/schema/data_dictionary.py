"""Data dictionary and SQL for the final ER diagram (er_simple.py).

Every column of the built tables (data/processed/<brand>/) is listed with its ER entity, key, type,
source code, source, unit, sensitivity and a plain description. Keys, types, source codes and
sensitivity are read from the ER spec, so the dictionary cannot disagree with the diagram; the script
stops if a column in the data has no ER attribute.

Run after `make dataset`: python src/schema/data_dictionary.py
-> docs/schema/data_dictionary.csv, docs/schema/schema.sql
"""
import csv
import os
import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "src" / "schema" / "er_simple.py"
OUT = ROOT / "docs" / "schema"
BRAND = os.environ.get("DATA_BRAND", "aquaveil_india")
DATA = ROOT / "data" / "processed" / BRAND

ns = {"__file__": str(SPEC)}
exec(SPEC.read_text().split("def esc")[0], ns)
T = ns["T"]

FILES = {"DIM_ZONE": "tables/dim_zone.csv", "DIM_WEEK": "tables/dim_week.csv", "DIM_CHANNEL": "tables/dim_channel.csv",
         "DIM_OUTLET": "tables/dim_outlet.csv",
         "DIM_FESTIVAL": "tables/dim_festival.csv", "FACT_WEEKLY_SALES": "tables/fact_weekly_sales.csv",
         "FACT_MEDIA": "tables/fact_media.csv", "FACT_PRICE_PROMOTION": "tables/fact_price_promotion.csv",
         "FACT_DISTRIBUTION": "tables/fact_distribution.csv", "FACT_COMPETITOR": "tables/fact_competitor.csv",
         "FACT_OUTLET_SALES": "tables/fact_outlet_sales.csv",
         "FACT_MACRO_MONTHLY": "tables/fact_macro_monthly.csv", "WEEKLY_MODELLING_DATASET": "weekly_modelling_dataset.csv"}
REF = {"zone_id": "DIM_ZONE", "week_id": "DIM_WEEK", "channel_id": "DIM_CHANNEL", "outlet_id": "DIM_OUTLET"}
SOURCE = {"D": "Conjura (15 brands, converted to INR)", "E": "Derived", "J": "Public data (India)", "S": "Synthetic",
          "D/S": "Conjura (online) / synthetic (offline)", "J/S": "Public data / synthetic for missing months"}
MODEL_GROUPS = ["google_search", "google_shopping", "google_pmax", "google_display_video", "meta_facebook", "meta_instagram",
                "tv", "outdoor", "sampling"]

# column -> (unit, description); keys are "TABLE.column" or "column" for the same meaning everywhere
DESC = {
    "zone_id": ("", "Sales zone key (DIM_ZONE)"),
    "week_id": ("", "Week key, ISO year and week of the Monday, YYYYWW (DIM_WEEK)"),
    "channel_id": ("", "Media channel key (DIM_CHANNEL)"),
    "festival_id": ("", "Festival row key (own ID)"),
    "sales_id": ("", "Sales row key (own ID)"),
    "media_id": ("", "Media row key (own ID)"),
    "price_promotion_id": ("", "Price and promotion row key (own ID)"),
    "distribution_id": ("", "Distribution row key (own ID)"),
    "competitor_activity_id": ("", "Competitor activity row key (own ID)"),
    "macro_id": ("", "Macro row key (own ID)"),
    "outlet_id": ("", "Outlet type key (DIM_OUTLET)"),
    "outlet_sales_id": ("", "Outlet sales row key (own ID)"),
    "month_start": ("date", "First day of the month; joins monthly macro data"),
    "DIM_ZONE.zone_name": ("", "Sales zone: India (15 Conjura brands combined)"),
    "DIM_ZONE.country_code": ("", "ISO country code of the zone; joins festivals and macro data"),
    "DIM_ZONE.currency_code": ("", "Currency of every money value in the zone (INR, converted at fixed rates)"),
    "DIM_WEEK.week_start_date": ("date", "Monday of the week; days are summed Monday to Sunday"),
    "DIM_WEEK.week_of_year": ("", "ISO week number 1–53"),
    "DIM_WEEK.month_of_year": ("", "Month of the Monday, 1–12"),
    "DIM_WEEK.quarter": ("", "Quarter of the Monday, 1–4"),
    "DIM_CHANNEL.channel_name": ("", "Channel: 9 Conjura online channels plus TV, OUTDOOR, SAMPLING"),
    "DIM_CHANNEL.media_type": ("", "Online or Offline"),
    "DIM_CHANNEL.channel_group": ("", "Channel type: search, shopping, cross_network, display, video, social, tv, outdoor, sampling"),
    "DIM_CHANNEL.model_group": ("", "Group used by the model; merges channels that cannot be estimated alone"),
    "DIM_OUTLET.outlet_name": ("", "Outlet type from the use case: KIRANA, SUPERMARKET or QUICK_COMMERCE"),
    "DIM_OUTLET.trade_type": ("", "Trade channel: General trade, Modern trade or E-commerce"),
    "DIM_FESTIVAL.festival_name": ("", "Gazetted holiday, e.g. Diwali, Holi, Eid, Christmas Day"),
    "DIM_FESTIVAL.festival_date": ("date", "Date of the festival (DoPT gazetted list)"),
    "DIM_FESTIVAL.festival_type": ("", "public_holiday (all Indian festivals are gazetted holidays)"),
    "orders": ("count", "Weekly orders: sum of ALL_PURCHASES over the 15 brands"),
    "units": ("count", "Weekly units sold: sum of ALL_PURCHASES_UNITS over the 15 brands"),
    "gross_sales": ("INR", "Weekly sales before discount: ALL_PURCHASES_ORIGINAL_PRICE converted to INR and summed"),
    "net_sales": ("INR", "Weekly sales after discount = gross_sales − gross_discount; the model target"),
    "FACT_MEDIA.spend": ("INR", "Weekly spend: <CHANNEL>_SPEND converted to INR and summed (online); generated (offline)"),
    "FACT_MEDIA.impressions": ("count", "Weekly impressions: sum of <CHANNEL>_IMPRESSIONS (online); spend ÷ cost per impression (offline); samples handed out (sampling)"),
    "list_price": ("INR", "Shelf price held for a quarter: the quarter's highest real price before discount, rounded up to a price ending in 9"),
    "gross_discount": ("INR", "Weekly discount given: ALL_PURCHASES_GROSS_DISCOUNT converted to INR and summed"),
    "avg_selling_price": ("INR", "Average price paid per unit = net_sales ÷ units"),
    "avg_unit_value": ("INR", "Average value per unit before discount = gross_sales ÷ units; product-mix control"),
    "discount_rate": ("share 0–1", "Share of sales given as discount = gross_discount ÷ gross_sales; price and promotion driver"),
    "promo_type": ("", "none, percent_off, bundle, free_shipping or seasonal_sale; label for real deep-discount weeks"),
    "numeric_distribution_pct": ("%", "Share of stores stocking the product"),
    "weighted_distribution_pct": ("%", "Share of category sales covered by stores stocking the product; ≥ numeric"),
    "stockout_days": ("days 0–7", "Days in the week the product was out of stock"),
    "competitor_name": ("", "Fictional rival: Competitor A, B or C"),
    "FACT_COMPETITOR.competitor_ad_spend": ("INR", "Rival's weekly ad spend"),
    "competitor_price": ("INR", "Rival's average selling price"),
    "competitor_promotion": ("0/1", "1 if the rival ran a promotion that week"),
    "FACT_OUTLET_SALES.sales_share": ("share 0–1", "Generated share of the week's net sales sold through the outlet type; the three shares add up to 1"),
    "FACT_OUTLET_SALES.net_sales": ("INR", "Weekly net_sales (FACT_WEEKLY_SALES) × sales_share; the three rows add up to the real total"),
    "cpi_index": ("index, 2015 = 100", "India consumer price index, OECD via FRED (INDCPIALLMINMEI)"),
    "unemployment_rate": ("%", "Urban unemployment rate, age 15+, PLFS quarterly bulletin (MoSPI), same value for each month of the quarter"),
    "consumer_confidence": ("index", "RBI Consumer Confidence Survey, current situation index (latest two-monthly round)"),
    "retail_sales_index": ("index, 2021 = 100", "Generated: no official monthly retail sales index in India"),
    "interest_rate_3m": ("%", "India 3-month interbank rate, OECD via FRED (INDIR3TIB01STM)"),
    "FACT_MACRO_MONTHLY.fuel_price": ("INR per litre", "Petrol at Delhi, monthly average: PPAC official prices from Dec 2021, generated before"),
    "FACT_MACRO_MONTHLY.covid_stringency": ("index 0–100", "Oxford COVID-19 stringency index, monthly average; 0 from 2023"),
    "model_row_id": ("", "Row key of the modelling dataset"),
    "WEEKLY_MODELLING_DATASET.distribution_pct": ("%", "weighted_distribution_pct from FACT_DISTRIBUTION"),
    "WEEKLY_MODELLING_DATASET.competitor_ad_spend": ("INR", "Sum of the three rivals' ad spend"),
    "festival_flag": ("0/1", "1 if a festival of the zone falls in the week"),
    "cpi": ("index", "cpi_index of the previous month (published after the month ends)"),
    "unemployment": ("%", "unemployment_rate of the previous month"),
    "confidence": ("index", "consumer_confidence of the previous month"),
    "retail_sales": ("index", "retail_sales_index of the previous month"),
    "interest_rate": ("%", "interest_rate_3m of the same month"),
    "WEEKLY_MODELLING_DATASET.fuel_price": ("INR per litre", "fuel_price of the same month"),
    "WEEKLY_MODELLING_DATASET.covid_stringency": ("index 0–100", "covid_stringency of the same month"),
    "trend": ("weeks", "Week number from 0"),
    "season_sin_1": ("", "sin(2π × week_of_year ÷ 52.18): main yearly cycle"),
    "season_cos_1": ("", "cos(2π × week_of_year ÷ 52.18): main yearly cycle"),
    "season_sin_2": ("", "sin(4π × week_of_year ÷ 52.18): second yearly cycle"),
    "season_cos_2": ("", "cos(4π × week_of_year ÷ 52.18): second yearly cycle"),
}
for g in MODEL_GROUPS:
    DESC[f"spend_{g}"] = ("INR", f"Weekly spend of model group {g} (FACT_MEDIA summed by model_group)")
    DESC[f"impressions_{g}"] = ("count", f"Weekly impressions of model group {g}")


def er_attribute(entity, column):
    """Return the ER row (key, attribute, type, src, sensitive) that a data column belongs to."""
    for key, attr, typ, src, sens in T[entity][2]:
        name = attr.split(" (")[0]
        if column == name:
            return key, attr, typ, src, sens
        if "<model_group>" in name and column.startswith(name.split("<")[0]):
            return key, attr, typ, src, sens
        if column in [x.strip() for x in name.split(",")]:
            return key, attr, typ, src, sens
        if name == "trend, seasonality" and column.startswith("season_"):
            return key, attr, typ, src, sens
    raise SystemExit(f"{entity}.{column} has no attribute in the ER diagram")


def main():
    rows, ddl = [], ["-- Final ER diagram (docs/schema/er_diagram_simple.png), generated by src/schema/data_dictionary.py",
                     "-- SQLite / PostgreSQL. Grain: zone × week (macro: zone × month).", ""]
    sql_type = {"INT": "INTEGER", "DECIMAL": "NUMERIC", "TEXT": "TEXT", "DATE": "DATE", "BOOL": "INTEGER"}
    for entity, rel in FILES.items():
        df = pd.read_csv(DATA / rel)
        grain = T[entity][1]
        defs, fks = [], []
        for col in df.columns:
            key, attr, typ, src, sens = er_attribute(entity, col)
            unit, desc = DESC.get(f"{entity}.{col}", DESC.get(col, ("", "")))
            if not desc:
                raise SystemExit(f"no description for {entity}.{col}")
            ref = REF.get(col, "") if "FK" in key else ""
            rows.append({"entity": entity, "file": Path(rel).name, "grain": grain,
                         "rows": len(df), "columns": df.shape[1], "column": col, "er_attribute": attr,
                         "type": typ, "key": key, "references": ref, "source_code": src, "source": SOURCE[src],
                         "unit": unit, "sensitive": "yes" if sens else "no", "description": desc})
            defs.append(f"  {col} {sql_type[typ]}" + (" PRIMARY KEY" if key == "PK" else " NOT NULL" if key else ""))
            if ref:
                fks.append(f"  FOREIGN KEY ({col}) REFERENCES {ref.lower()}({col})")
        ddl.append(f"-- {entity}: {grain}; {len(df)} rows × {df.shape[1]} columns")
        ddl.append(f"CREATE TABLE {entity.lower()} (\n" + ",\n".join(defs + fks) + "\n);\n")
    with open(OUT / "data_dictionary.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    (OUT / "schema.sql").write_text("\n".join(ddl), encoding="utf-8")
    print(f"written docs/schema/data_dictionary.csv ({len(rows)} columns in {len(FILES)} tables) and docs/schema/schema.sql")


if __name__ == "__main__":
    main()
