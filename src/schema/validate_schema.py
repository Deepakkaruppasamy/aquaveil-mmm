"""Load one Conjura brand into the schema (SQLite) and check keys, grain and totals.

Usage: python src/schema/validate_schema.py <path/to/conjura_mmm_data.csv> [org_id_prefix]
"""
import sqlite3
import sys
from pathlib import Path

import pandas as pd

SCHEMA_SQL = Path(__file__).resolve().parents[2] / "docs" / "schema" / "schema.sql"
CSV = sys.argv[1]
ORG = sys.argv[2] if len(sys.argv) > 2 else "f7e5ba"
CHANNELS = ["GOOGLE_PAID_SEARCH", "GOOGLE_SHOPPING", "GOOGLE_PMAX", "GOOGLE_DISPLAY", "GOOGLE_VIDEO",
            "META_FACEBOOK", "META_INSTAGRAM", "META_OTHER", "TIKTOK"]
COUNTRY = {"UK": "GB", "US": "US", "Australia": "AU", "Germany": "DE", "Spain": "ES", "Canada": "CA", "Austria": "AT",
           "Hong Kong": "HK", "France": "FR", "Italy": "IT", "Ireland": "IE", "New Zealand": "NZ", "Netherlands": "NL",
           "Sweden": "SE", "Denmark": "DK", "Norway": "NO", "Switzerland": "CH", "Japan": "JP", "All Territories": None}

raw = pd.read_csv(CSV, parse_dates=["DATE_DAY"])
d = raw[raw.ORGANISATION_ID.str.startswith(ORG)].copy()
money_cols = [c for c in d.columns if c.endswith(("_SPEND", "_CLICKS", "_IMPRESSIONS"))]
d[money_cols] = d[money_cols].fillna(0)

con = sqlite3.connect(":memory:")
con.execute("PRAGMA foreign_keys = ON")
con.executescript(SCHEMA_SQL.read_text())

# dims
d["week_start"] = d.DATE_DAY - pd.to_timedelta(d.DATE_DAY.dt.weekday, unit="D")
iso = d.week_start.dt.isocalendar()
d["week_id"] = iso.year * 100 + iso.week
weeks = d[["week_id", "week_start"]].drop_duplicates().sort_values("week_id")
for _, r in weeks.iterrows():
    ws = r.week_start
    con.execute("INSERT INTO dim_week VALUES (?,?,?,?,?,?,?)", (int(r.week_id), str(ws.date()), str((ws + pd.Timedelta(days=6)).date()),
                int(ws.isocalendar().year), int(ws.isocalendar().week), str(ws.replace(day=1).date()), (ws.month - 1) // 3 + 1))
zones = d[["TERRITORY_NAME", "CURRENCY_CODE"]].drop_duplicates().reset_index(drop=True)
zone_id = {}
for i, r in zones.iterrows():
    zone_id[r.TERRITORY_NAME] = i + 1
    con.execute("INSERT INTO dim_zone VALUES (?,?,?,?,?)", (i + 1, r.TERRITORY_NAME, COUNTRY[r.TERRITORY_NAME], r.CURRENCY_CODE,
                "brand_total" if r.TERRITORY_NAME == "All Territories" else "country"))
b = d.iloc[0]
con.execute("INSERT INTO dim_brand VALUES (1,?,?,?,?,?)", (b.ORGANISATION_ID, b.ORGANISATION_VERTICAL, b.ORGANISATION_SUBVERTICAL,
            COUNTRY.get(b.ORGANISATION_PRIMARY_TERRITORY_NAME, b.ORGANISATION_PRIMARY_TERRITORY_NAME),
            d[d.TERRITORY_NAME == "All Territories"].CURRENCY_CODE.iloc[0]))
for i, ch in enumerate(CHANNELS, start=1):
    con.execute("INSERT INTO dim_channel (channel_id, channel_code, data_status) VALUES (?,?, 'observed')", (i, ch))

# facts: daily -> weekly
d["zone_id"] = d.TERRITORY_NAME.map(zone_id)
g = d.groupby(["zone_id", "week_id"])
sales = g.agg(orders=("ALL_PURCHASES", "sum"), units=("ALL_PURCHASES_UNITS", "sum"),
              gross_revenue=("ALL_PURCHASES_ORIGINAL_PRICE", "sum"), gross_discount=("ALL_PURCHASES_GROSS_DISCOUNT", "sum"),
              first_orders=("FIRST_PURCHASES", "sum"), fop=("FIRST_PURCHASES_ORIGINAL_PRICE", "sum"),
              fgd=("FIRST_PURCHASES_GROSS_DISCOUNT", "sum"), days=("DATE_DAY", "nunique")).reset_index()
sales["net_revenue"] = sales.gross_revenue - sales.gross_discount
sales["first_net_revenue"] = sales.fop - sales.fgd
full = sales[sales.days == 7]
for _, r in full.iterrows():
    con.execute("INSERT INTO fact_sales_weekly VALUES (1,?,?,?,?,?,?,?,?,?,?)",
                (int(r.zone_id), int(r.week_id), int(r.orders), int(r.units), r.gross_revenue, r.gross_discount,
                 r.net_revenue, int(r.first_orders), r.first_net_revenue, int(r.days)))
med = g[[f"{c}_{m}" for c in CHANNELS for m in ("SPEND", "IMPRESSIONS", "CLICKS")]].sum().reset_index()
med = med.merge(full[["zone_id", "week_id"]])
for _, r in med.iterrows():
    for i, ch in enumerate(CHANNELS, start=1):
        con.execute("INSERT INTO fact_media_weekly VALUES (1,?,?,?,?,?,?)",
                    (int(r.zone_id), int(r.week_id), i, r[f"{ch}_SPEND"], int(r[f"{ch}_IMPRESSIONS"]), int(r[f"{ch}_CLICKS"])))

# checks
print(f"Brand {ORG}: {len(d):,} daily rows -> weekly")
for name, q in [("weeks in dim_week", "SELECT COUNT(*) FROM dim_week"),
                ("fact_sales_weekly rows", "SELECT COUNT(*) FROM fact_sales_weekly"),
                ("fact_media_weekly rows", "SELECT COUNT(*) FROM fact_media_weekly")]:
    print(f"  {name}: {con.execute(q).fetchone()[0]:,}")
print("  partial weeks dropped:", int((sales.days < 7).sum()))
print(con.execute("""SELECT z.source_territory_name, z.zone_type, z.currency_code, COUNT(*) AS weeks,
                     MIN(w.week_start_date), MAX(w.week_start_date)
                     FROM fact_sales_weekly s JOIN dim_zone z USING (zone_id) JOIN dim_week w USING (week_id)
                     GROUP BY 1,2,3""").fetchall())
# reconcile weekly totals against daily source for the full weeks
keep = d.merge(full[["zone_id", "week_id"]])
daily_rev = (keep.ALL_PURCHASES_ORIGINAL_PRICE - keep.ALL_PURCHASES_GROSS_DISCOUNT).sum()
daily_spend = keep[[f"{c}_SPEND" for c in CHANNELS]].sum().sum()
wk_rev = con.execute("SELECT SUM(net_revenue) FROM fact_sales_weekly").fetchone()[0]
wk_spend = con.execute("SELECT SUM(spend) FROM fact_media_weekly").fetchone()[0]
print(f"  revenue daily vs weekly: {daily_rev:,.2f} vs {wk_rev:,.2f}  diff={abs(daily_rev - wk_rev):.6f}")
print(f"  spend   daily vs weekly: {daily_spend:,.2f} vs {wk_spend:,.2f}  diff={abs(daily_spend - wk_spend):.6f}")
dup = con.execute("SELECT COUNT(*) FROM (SELECT brand_id, zone_id, week_id, COUNT(*) c FROM fact_sales_weekly GROUP BY 1,2,3 HAVING c>1)").fetchone()[0]
orphans = con.execute("PRAGMA foreign_key_check").fetchall()
print("  duplicate sales keys:", dup, "| foreign-key violations:", len(orphans))
