"""Check the built tables and write docs/data/data_quality_report_<dataset>.md.

Checks are grouped by data-quality dimension:
  completeness, uniqueness, validity, schema conformity, referential integrity, accuracy,
  consistency, timeliness and coverage, synthetic data, privacy, outliers and anomalies.
Each check is a Fail check (a failure stops `make check-data` with exit code 1) or a Warning
check (flagged for review only). The report also has a data profile and file checksums.
"""
import hashlib
import re
import sqlite3
import sys

import numpy as np
import pandas as pd

import indian_season
from common import BRAND, DATASETS, EXTERNAL, OUTLETS, PROCESSED, RAW, ROOT, inr_rates, load_days

T = PROCESSED / "tables"
REPORT = ROOT / "docs" / "data" / f"data_quality_report_{BRAND}.md"
DICTIONARY = ROOT / "docs" / "schema" / "data_dictionary.csv"
PK = {"dim_zone": "zone_id", "dim_week": "week_id", "dim_channel": "channel_id", "dim_outlet": "outlet_id",
      "dim_festival": "festival_id",
      "fact_weekly_sales": "sales_id", "fact_media": "media_id", "fact_price_promotion": "price_promotion_id",
      "fact_distribution": "distribution_id", "fact_competitor": "competitor_activity_id",
      "fact_outlet_sales": "outlet_sales_id", "fact_macro_monthly": "macro_id"}
FK = [(t, "zone_id", "dim_zone") for t in ["dim_festival", "fact_weekly_sales", "fact_media", "fact_price_promotion",
                                           "fact_distribution", "fact_competitor", "fact_outlet_sales",
                                           "fact_macro_monthly"]]
FK += [(t, "week_id", "dim_week") for t in ["dim_festival", "fact_weekly_sales", "fact_media", "fact_price_promotion",
                                            "fact_distribution", "fact_competitor", "fact_outlet_sales"]]
FK += [("fact_media", "channel_id", "dim_channel"), ("fact_outlet_sales", "outlet_id", "dim_outlet"),
       ("weekly_modelling_dataset", "zone_id", "dim_zone"), ("weekly_modelling_dataset", "week_id", "dim_week")]
GRAIN = {"fact_weekly_sales": ["zone_id", "week_id"], "fact_media": ["zone_id", "week_id", "channel_id"],
         "fact_price_promotion": ["zone_id", "week_id"], "fact_distribution": ["zone_id", "week_id"],
         "fact_competitor": ["zone_id", "week_id", "competitor_name"],
         "fact_outlet_sales": ["zone_id", "week_id", "outlet_id"], "fact_macro_monthly": ["zone_id", "month_start"]}
MODEL_PK = ("weekly_modelling_dataset", "model_row_id")
WEEKLY = ["fact_weekly_sales", "fact_price_promotion", "fact_distribution"]   # one row per zone and week
PROMO_TYPES = {"none", "percent_off", "bundle", "seasonal_sale", "free_shipping"}
OFFLINE = {"TV", "OUTDOOR", "SAMPLING"}
PERSONAL = re.compile(r"email|phone|mobile|address|customer|person|first_name|last_name|birth|aadhaar|\bpan\b", re.I)

# Dimension key -> (title, one-line explanation for the report)
DIMENSIONS = {
    "completeness": ("Completeness", "Nothing is missing: no empty cells, no missing weeks, and every channel, "
                                     "competitor and outlet has every week."),
    "uniqueness": ("Uniqueness", "No duplicates: every key is unique and every table has one row per grain."),
    "validity": ("Validity", "Values have the right format and range: Monday dates, week ids, allowed "
                             "category values and sensible numbers."),
    "schema": ("Schema conformity", "The files match the ER diagram and the data dictionary: same tables, "
                                    "columns, types and row counts."),
    "integrity": ("Referential integrity", "Every foreign key points to an existing row of its dimension table."),
    "accuracy": ("Accuracy", "Original totals equal the raw Conjura data after conversion to rupees, the Indian season changes only what "
                             "it should, and the exchange "
                             "rates equal the FRED averages."),
    "consistency": ("Consistency", "Business rules hold inside each table and between tables, including "
                                   "the modelling dataset."),
    "coverage": ("Timeliness and coverage", "The data covers the planned period, long enough for an MMM, and "
                                            "every week has its festivals and macro values."),
    "synthetic": ("Synthetic data", "Generated data stays in its planned ranges and does not copy the "
                                    "patterns of the real sales."),
    "privacy": ("Privacy", "No personal data: only weekly totals, no customer-level rows or contact details."),
    "anomalies": ("Outliers and anomalies (warnings)", "Unusual weeks are flagged for review; they do not "
                                                       "fail the build."),
}

# Why each warning is acceptable (shown in the report next to the warnings)
WARNING_REVIEW = {
    "TV, Outdoor and Sampling are not tied to the festivals":
        "By choice: these three have campaigns before every festival, with the largest one in Diwali week. Their link with "
        "sales is therefore an assumption, not a finding. OFFLINE_PLAN=random gives campaigns at random times.",
    "Every channel in DIM_CHANNEL has media data":
        "TikTok is in the Conjura channel list but none of the 15 brands spent on it. Kept so the channel "
        "list stays complete; the model has no TikTok column.",
    "Weekly net sales without unusual weeks":
        "The festive peak in Diwali week (moved there from Black Friday, see indian_season.py) and real sale weeks of the "
        "brands, for example in July 2022. They are not errors; the model has Diwali features and season terms.",
    "No week-on-week change in net sales above 50%":
        "The rise around Diwali and single sale weeks of the brands.",
    "Online spend per model group without unusual weeks":
        "Real campaign bursts (mostly around the festive season and sale weeks). Carry-over and saturation in the "
        "model are meant for exactly this; no value is removed.",
    "All brands cover the whole period (no sales steps from brands joining or leaving)":
        "3ddd8315 starts in March 2021 and 200b4005 stops in March 2024, so total sales and spend step at "
        "those dates. Both brands are needed to reach ₹80 crore a year; the steps are noted as a limit and "
        "the screening MAPE still passes.",
}


def is_type(series: pd.Series, kind: str) -> bool:
    s = series.dropna()
    if kind == "INT":
        return pd.api.types.is_integer_dtype(s) or (pd.api.types.is_numeric_dtype(s) and (s % 1 == 0).all())
    if kind == "DECIMAL":
        return pd.api.types.is_numeric_dtype(s)
    if kind == "DATE":
        return pd.to_datetime(s, format="%Y-%m-%d", errors="coerce").notna().all()
    if kind == "BOOL":
        return set(s.astype(str).str.lower()) <= {"0", "1", "true", "false"}
    return pd.api.types.is_string_dtype(s) or s.dtype == object


def unusual_weeks(values: pd.Series, dates: pd.Series, window: int = 13, limit: float = 3.5) -> list:
    """Weeks far from the local level: |log value - rolling median| > limit x robust spread."""
    v = np.log(values.clip(lower=1))
    dev = v - v.rolling(window, center=True, min_periods=5).median()
    mad = 1.4826 * (dev - dev.median()).abs().median()
    out = dev.abs() > limit * max(mad, 1e-9)
    return list(pd.to_datetime(dates[out]).dt.strftime("%d %b %Y"))


def md5(path) -> str:
    return hashlib.md5(path.read_bytes()).hexdigest()


def main() -> None:
    t = {n: pd.read_csv(T / f"{n}.csv") for n in PK}
    model = pd.read_csv(PROCESSED / "weekly_modelling_dataset.csv")
    results = []   # (dimension, check, status, detail)
    india = (t["dim_zone"]["country_code"] == "IN").any()
    cfg = DATASETS.get(BRAND, {})

    def check(dim, name, ok, detail="", level="fail"):
        status = "Pass" if ok else ("FAIL" if level == "fail" else "Warning")
        results.append((dim, name, status, detail))

    weeks = t["dim_week"].copy()
    weeks["date"] = pd.to_datetime(weeks["week_start_date"])
    n_weeks, n_zones = len(weeks), len(t["dim_zone"])
    s, media, chan = t["fact_weekly_sales"], t["fact_media"], t["dim_channel"]
    mc = media.merge(chan, on="channel_id")
    p, d, comp, o, mac, fest = (t["fact_price_promotion"], t["fact_distribution"], t["fact_competitor"],
                                t["fact_outlet_sales"], t["fact_macro_monthly"], t["dim_festival"])

    # ---------------- Completeness ----------------
    for n, df in list(t.items()) + [("weekly_modelling_dataset", model)]:
        empty = int(df.isna().sum().sum())
        cols = [c for c in df.columns if df[c].isna().any()]
        check("completeness", f"{n}: no empty cells", empty == 0,
              f"{df.shape[0]:,} × {df.shape[1]}" + (f"; empty in {', '.join(cols)}" if empty else ""))
    gaps = weeks["date"].diff().dropna().dt.days
    check("completeness", "Weeks are continuous (every Monday, no gaps)", (gaps == 7).all(),
          f"{n_weeks} weeks, largest gap {int(gaps.max()) if len(gaps) else 0} days")
    for n in WEEKLY:
        check("completeness", f"{n} has every week for every zone", len(t[n]) == n_weeks * n_zones
              and set(t[n]["week_id"]) == set(weeks["week_id"]), f"{len(t[n])} rows")
    per_chan = mc.groupby("channel_name")["week_id"].nunique()
    check("completeness", "Every channel in FACT_MEDIA has all weeks", (per_chan == n_weeks).all(),
          f"{len(per_chan)} channels × {n_weeks} weeks")
    no_rows = sorted(set(chan["channel_name"]) - set(per_chan.index))
    check("completeness", "Every channel in DIM_CHANNEL has media data", not no_rows,
          (f"{', '.join(no_rows)}: no spend in these brands (kept for the full channel list)" if no_rows else ""),
          level="warning")
    check("completeness", "Every competitor has all weeks",
          (comp.groupby("competitor_name")["week_id"].nunique() == n_weeks).all(),
          f"{comp['competitor_name'].nunique()} competitors")
    check("completeness", "Every outlet type has all weeks",
          (o.groupby("outlet_id")["week_id"].nunique() == n_weeks).all(), f"{o['outlet_id'].nunique()} outlet types")

    # ---------------- Uniqueness ----------------
    con = sqlite3.connect(":memory:")
    for n, df in t.items():
        df.to_sql(n, con, index=False)
    model.to_sql("weekly_modelling_dataset", con, index=False)
    for n, k in list(PK.items()) + [MODEL_PK]:
        dup = con.execute(f"SELECT COUNT(*) - COUNT(DISTINCT {k}) FROM {n}").fetchone()[0]
        nul = con.execute(f"SELECT COUNT(*) FROM {n} WHERE {k} IS NULL").fetchone()[0]
        check("uniqueness", f"PK {n}.{k} unique and not empty", dup == 0 and nul == 0,
              f"{con.execute(f'SELECT COUNT(*) FROM {n}').fetchone()[0]:,} rows")
    for n, cols in GRAIN.items():
        check("uniqueness", f"{n}: one row per {' + '.join(cols)}", not t[n].duplicated(cols).any())
    check("uniqueness", "weekly_modelling_dataset: one row per zone_id + week_id",
          not model.duplicated(["zone_id", "week_id"]).any())
    for n, cols in [("dim_week", ["week_start_date"]), ("dim_channel", ["channel_name"]),
                    ("dim_outlet", ["outlet_name"]), ("dim_festival", ["zone_id", "festival_name", "festival_date"])]:
        check("uniqueness", f"{n}: {' + '.join(cols)} unique", not t[n].duplicated(cols).any())

    # ---------------- Validity ----------------
    check("validity", "week_start_date is always a Monday", (weeks["date"].dt.dayofweek == 0).all())
    iso = weeks["date"].dt.isocalendar()
    check("validity", "week_id = ISO year × 100 + ISO week of week_start_date",
          (weeks["week_id"] == iso["year"].astype(int) * 100 + iso["week"].astype(int)).all())
    check("validity", "month_start is the 1st of the month of the week (DIM_WEEK)",
          (pd.to_datetime(weeks["month_start"]) == weeks["date"].dt.to_period("M").dt.to_timestamp()).all())
    check("validity", "week_of_year, month_of_year and quarter match the date",
          ((weeks["week_of_year"] == iso["week"].astype(int)) & (weeks["month_of_year"] == weeks["date"].dt.month)
           & (weeks["quarter"] == weeks["date"].dt.quarter)).all())
    check("validity", "FACT_MACRO_MONTHLY month_start is the 1st of a month",
          (pd.to_datetime(mac["month_start"]).dt.day == 1).all())
    if india:
        z = t["dim_zone"]
        check("validity", "Zone is India in rupees (country IN, currency INR)",
              ((z["country_code"] == "IN") & (z["currency_code"] == "INR")).all(), ", ".join(z["zone_name"]))
    check("validity", "media_type is Online or Offline; offline channels are TV, OUTDOOR, SAMPLING",
          set(chan["media_type"]) <= {"Online", "Offline"}
          and set(chan.loc[chan["media_type"] == "Offline", "channel_name"]) == OFFLINE)
    check("validity", "promo_type only from the allowed list", set(p["promo_type"]) <= PROMO_TYPES,
          ", ".join(sorted(set(p["promo_type"]))))
    check("validity", "Outlet types and trade types from the use case",
          dict(zip(t["dim_outlet"]["outlet_name"], t["dim_outlet"]["trade_type"])) == OUTLETS,
          ", ".join(t["dim_outlet"]["outlet_name"]))
    allowed_fest = {"public_holiday"} if india else {"public_holiday", "retail_event"}
    check("validity", "festival_type only from the allowed list", set(fest["festival_type"]) <= allowed_fest,
          ", ".join(sorted(set(fest["festival_type"]))))
    fw = fest.merge(weeks[["week_id", "date"]], on="week_id")
    fdate = pd.to_datetime(fw["festival_date"])
    check("validity", "Every festival_date falls inside its week",
          ((fdate >= fw["date"]) & (fdate <= fw["date"] + pd.Timedelta(days=6))).all())
    check("validity", "competitor_promotion is true or false", is_type(comp["competitor_promotion"], "BOOL"))
    can_be_negative = {"consumer_confidence"}
    neg = {n: int((df.select_dtypes("number").drop(columns=list(can_be_negative & set(df.columns))) < 0).sum().sum())
           for n, df in t.items()}
    check("validity", "No negative values (except consumer confidence net balances)", sum(neg.values()) == 0,
          ", ".join(f"{n}: {k}" for n, k in neg.items() if k))
    check("validity", "Distribution % between 0 and 100",
          d[["numeric_distribution_pct", "weighted_distribution_pct"]].stack().between(0, 100).all(),
          f"{d['numeric_distribution_pct'].min():.1f}–{d['weighted_distribution_pct'].max():.1f}")
    check("validity", "stockout_days between 0 and 7", d["stockout_days"].between(0, 7).all())
    check("validity", "discount_rate and sales_share between 0 and 1",
          p["discount_rate"].between(0, 1).all() and o["sales_share"].between(0, 1).all())
    check("validity", "COVID stringency and unemployment between 0 and 100",
          mac["covid_stringency"].between(0, 100).all() and mac["unemployment_rate"].between(0, 100).all())
    check("validity", "Interest rate 0–20%, CPI above 0", mac["interest_rate_3m"].between(0, 20).all()
          and (mac["cpi_index"] > 0).all(),
          f"rate {mac['interest_rate_3m'].min():.2f}–{mac['interest_rate_3m'].max():.2f}%")
    if india:
        check("validity", "Petrol price between ₹50 and ₹150 a litre", mac["fuel_price"].between(50, 150).all(),
              f"₹{mac['fuel_price'].min():.2f}–{mac['fuel_price'].max():.2f}")
        check("validity", "list_price is an Indian price point (ends in 9)", (p["list_price"] % 10 == 9).all(),
              f"₹{p['list_price'].min():,.0f}–{p['list_price'].max():,.0f}")

    # ---------------- Schema conformity ----------------
    dic = pd.read_csv(DICTIONARY)
    files = {n.upper(): df for n, df in t.items()} | {"WEEKLY_MODELLING_DATASET": model}
    check("schema", "Every ER entity has a file and every file is an ER entity",
          set(dic["entity"]) == set(files), f"{len(files)} entities")
    bad_cols, bad_types, bad_rows = [], [], []
    for ent, g in dic.groupby("entity", sort=False):
        df = files.get(ent)
        if df is None:
            continue
        if list(g["column"]) != list(df.columns):
            bad_cols.append(ent)
        bad_types += [f"{ent}.{c}" for c, k in zip(g["column"], g["type"]) if c in df and not is_type(df[c], k)]
        if int(g["rows"].iloc[0]) != len(df) or int(g["columns"].iloc[0]) != df.shape[1]:
            bad_rows.append(ent)
    check("schema", "Columns and their order match the data dictionary", not bad_cols,
          ", ".join(bad_cols) or f"{len(dic)} columns")
    check("schema", "Data types match the dictionary (INT, DECIMAL, DATE, TEXT, BOOL)", not bad_types,
          ", ".join(bad_types) or "all columns")
    check("schema", "Rows × columns match the data dictionary", not bad_rows, ", ".join(bad_rows))
    keys = dic[dic["key"].fillna("").str.contains("PK")]
    check("schema", "Primary keys in the dictionary are the PK columns checked here",
          {(e.lower(), c) for e, c in zip(keys["entity"], keys["column"])} == set(PK.items()) | {MODEL_PK})

    # ---------------- Referential integrity ----------------
    for child, col, parent in FK:
        bad = con.execute(f"SELECT COUNT(*) FROM {child} c LEFT JOIN {parent} p ON c.{col} = p.{col} "
                          f"WHERE p.{col} IS NULL").fetchone()[0]
        check("integrity", f"{child}.{col} → {parent}", bad == 0, f"{bad} broken links" if bad else "")

    # ---------------- Accuracy (raw data, exchange rates) ----------------
    raw = load_days(BRAND)                     # same rows and exchange rates as the build
    raw["week_start_date"] = raw["week_start_date"].dt.strftime("%Y-%m-%d")
    kept = (s.merge(t["dim_zone"], on="zone_id").merge(t["dim_week"], on="week_id")[["zone_name", "week_start_date"]])
    raw = raw.merge(kept, on=["zone_name", "week_start_date"])       # same full weeks as the tables
    online = mc.query("media_type == 'Online'")
    pairs = [("orders", raw["ALL_PURCHASES"].sum(), s["orders"].sum()),
             ("units", raw["ALL_PURCHASES_UNITS"].sum(), s["units"].sum()),
             ("gross_sales", raw["ALL_PURCHASES_ORIGINAL_PRICE"].sum(), s["gross_sales"].sum()),
             ("net_sales", (raw["ALL_PURCHASES_ORIGINAL_PRICE"] - raw["ALL_PURCHASES_GROSS_DISCOUNT"]).sum(),
              s["net_sales"].sum()),
             ("online spend", raw.filter(like="_SPEND").fillna(0).sum().sum(), online["spend"].sum()),
             ("online impressions", raw.filter(like="_IMPRESSIONS").fillna(0).sum().sum(), online["impressions"].sum())]
    adjusted = PROCESSED / "season_adjustment.csv"
    if india and adjusted.exists():            # sales, ads and discounts follow an Indian season (indian_season.py)
        z = pd.read_csv(adjusted, parse_dates=["week_start_date"])
        by_week = online.groupby("week_id")["spend"].sum()
        for name, a, b in [("net_sales", pairs[3][1], z["original_net_sales"].sum()), ("online spend", pairs[4][1], z["original_online_spend"].sum())]:
            check("accuracy", f"Original weekly {name} (before the Indian season) equals raw daily total",
                  abs(a - b) <= max(1.0, 1e-6 * abs(a)), f"raw {a:,.2f} vs weekly {b:,.2f}")
        check("accuracy", "Adjusted sales and online spend equal the season table",
              np.allclose(s["net_sales"], z["net_sales"], atol=0.02) and np.allclose(by_week.to_numpy(), z["online_spend"], atol=0.1))
        a, b = pairs[4][1], online["spend"].sum()
        check("accuracy", "Indian season keeps total online spend", abs(a - b) <= 1e-6 * a, f"raw {a:,.0f} vs adjusted {b:,.0f}")
        a, b = pairs[3][1], s["net_sales"].sum()
        check("accuracy", "Indian season changes total net sales by less than 3%", abs(b / a - 1) < 0.03, f"{(b / a - 1) * 100:+.1f}%")
        untouched = z["treatment"].eq("usual") & z["festival_uplift"].eq(0)
        ratio = z.loc[untouched, "net_sales"] / z.loc[untouched, "original_net_sales"]
        check("accuracy", "Usual weeks keep their sales, times one common factor", ratio.std() < 1e-6,
              f"{int(untouched.sum())} of {len(z)} weeks × {ratio.mean():.4f}")
        moved = z.loc[z["treatment"].isin(["festive", "slid"])]
        check("accuracy", "Every week of the original data is used once",
              sorted(z["values_from_week"]) == sorted(z["week_start_date"].dt.strftime("%Y-%m-%d")), f"{len(moved)} weeks moved")
        idx = z["net_sales"] / z["net_sales"].rolling(27, center=True, min_periods=13).median()
        peak = z["week_start_date"].isin([indian_season.diwali_week(y) for y in indian_season.DIWALI])
        pre = z["week_start_date"].isin([indian_season.diwali_week(y) - pd.Timedelta(weeks=1) for y in indian_season.DIWALI])
        bf = z["week_start_date"].isin([indian_season.black_friday_week(y) for y in range(2020, 2025)])
        check("accuracy", "Diwali week is the festive peak and Black Friday week is a usual week",
              idx[peak].min() > 1.2 and (idx[peak].to_numpy() > idx[pre].to_numpy()).all() and idx[bf].max() < 1.2,
              f"Diwali week {idx[peak].mean():.2f} times a usual week, the week before {idx[pre].mean():.2f}, Black Friday {idx[bf].mean():.2f}")
        pairs = []
    for name, a, b in pairs:
        check("accuracy", f"Weekly {name} total equals raw daily total", abs(a - b) <= max(1.0, 1e-6 * abs(a)),
              f"raw {a:,.2f} vs weekly {b:,.2f}")
    if cfg:
        usd = pd.read_csv(EXTERNAL / "fred_DEXINUS.csv", parse_dates=["observation_date"])
        gbp = pd.read_csv(EXTERNAL / "fred_DEXUSUK.csv", parse_dates=["observation_date"])
        fx = usd.merge(gbp, on="observation_date")
        fx = fx[fx["observation_date"].between(pd.Timestamp(cfg["start"]).replace(day=1), pd.Timestamp(cfg["end"]))]
        rates = inr_rates(cfg["start"], cfg["end"])
        exp_usd, exp_gbp = fx["DEXINUS"].mean(), (fx["DEXINUS"] * fx["DEXUSUK"]).mean()
        check("accuracy", "Exchange rates equal the average of the monthly FRED rates",
              abs(rates["USD"] - exp_usd) < 1e-6 and abs(rates["GBP"] - exp_gbp) < 1e-6,
              f"₹{rates['USD']:.4f} per $, ₹{rates['GBP']:.4f} per £ ({len(fx)} months)")
        ids = pd.read_csv(RAW, usecols=["ORGANISATION_ID", "TERRITORY_NAME", "CURRENCY_CODE", "DATE_DAY"])
        ids["b"] = ids["ORGANISATION_ID"].astype(str).str[:8]
        ids = ids[ids["b"].isin(cfg["brands"]) & (ids["TERRITORY_NAME"] == "All Territories")]
        cur = ids.groupby("b")["CURRENCY_CODE"].unique()
        check("accuracy", "All configured brands found, each in one currency with a known rate",
              len(cur) == len(cfg["brands"]) and all(len(c) == 1 and c[0] in rates for c in cur),
              f"{len(cur)} brands: " + ", ".join(f"{k} {v}" for k, v in
                                                 ids.groupby("CURRENCY_CODE")["b"].nunique().items()))

    # ---------------- Consistency ----------------
    sp = s.merge(p, on=["zone_id", "week_id"])
    check("consistency", "net_sales ≤ gross_sales", (s["net_sales"] <= s["gross_sales"]).all())
    check("consistency", "units ≥ orders (an order has at least one unit)", (s["units"] >= s["orders"]).all())
    check("consistency", "gross_discount = gross_sales − net_sales",
          (sp["gross_discount"] - (sp["gross_sales"] - sp["net_sales"])).abs().max() < 0.02)
    check("consistency", "avg_unit_value = gross_sales ÷ units",
          (sp["avg_unit_value"] - sp["gross_sales"] / sp["units"]).abs().max() < 0.01)
    check("consistency", "discount_rate = gross_discount ÷ gross_sales",
          (sp["discount_rate"] - sp["gross_discount"] / sp["gross_sales"]).abs().max() < 1e-5)
    check("consistency", "avg_selling_price = avg_unit_value × (1 − discount_rate)",
          (p["avg_selling_price"] - p["avg_unit_value"] * (1 - p["discount_rate"])).abs().max() < 0.01)
    check("consistency", "list_price never below avg_selling_price", (p["list_price"] >= p["avg_selling_price"]).all())
    check("consistency", "Weighted distribution ≥ numeric distribution",
          (d["weighted_distribution_pct"] >= d["numeric_distribution_pct"]).all())
    mismatch = mc[(mc["spend"] > 0) != (mc["impressions"] > 0)]
    check("consistency", "Spend and impressions are both zero or both above zero", mismatch.empty,
          f"{len(mismatch)} rows" if len(mismatch) else "")
    check("consistency", "Every channel has a model group", chan["model_group"].notna().all())
    check("consistency", "Outlet sales shares add up to 1 every week",
          (o.groupby(["zone_id", "week_id"])["sales_share"].sum() - 1).abs().max() < 0.0002)
    osum = o.groupby(["zone_id", "week_id"])["net_sales"].sum().reindex(s.set_index(["zone_id", "week_id"]).index)
    check("consistency", "Outlet net sales add up to FACT_WEEKLY_SALES net_sales every week",
          np.abs(osum.to_numpy() - s["net_sales"].to_numpy()).max() < 0.02)
    mm = model.merge(s[["zone_id", "week_id", "net_sales"]], on=["zone_id", "week_id"], suffixes=("", "_t"))
    check("consistency", "Modelling dataset has the same weeks as FACT_WEEKLY_SALES", len(mm) == len(s) == len(model))
    check("consistency", "Modelling net_sales equals FACT_WEEKLY_SALES every week",
          (mm["net_sales"] - mm["net_sales_t"]).abs().max() < 0.01)
    spend_cols = [c for c in model.columns if c.startswith("spend_")]
    groups = mc.groupby(["week_id", "model_group"])["spend"].sum().unstack(fill_value=0)
    gm = model.set_index("week_id")
    worst = max(abs(gm[f"spend_{g}"] - groups[g].reindex(gm.index)).max() for g in groups if f"spend_{g}" in gm)
    check("consistency", "Modelling spend per model group equals FACT_MEDIA every week",
          worst < 0.01 and abs(model[spend_cols].sum().sum() - media["spend"].sum()) < 1, f"{len(spend_cols)} groups")
    fw_ids = set(fest["week_id"])
    check("consistency", "Modelling festival_flag = 1 exactly in festival weeks",
          (model["festival_flag"] == model["week_id"].isin(fw_ids).astype(int)).all(),
          f"{int(model['festival_flag'].sum())} festival weeks")
    dd = model.merge(d, on=["zone_id", "week_id"], suffixes=("", "_d"))
    check("consistency", "Modelling distribution_pct and stockout_days equal FACT_DISTRIBUTION",
          (dd["distribution_pct"] - dd["weighted_distribution_pct"]).abs().max() < 1e-6
          and (dd["stockout_days"] - dd["stockout_days_d"]).abs().max() < 1e-6)
    cs = comp.groupby(["zone_id", "week_id"])["competitor_ad_spend"].sum().rename("c").reset_index()
    cm = model.merge(cs, on=["zone_id", "week_id"])
    check("consistency", "Modelling competitor_ad_spend equals the sum over competitors",
          (cm["competitor_ad_spend"] - cm["c"]).abs().max() < 0.01)

    # ---------------- Timeliness and coverage ----------------
    first, last = weeks["date"].min(), weeks["date"].max() + pd.Timedelta(days=6)
    if cfg:
        check("coverage", "Data covers the planned period",
              first >= pd.Timestamp(cfg["start"]) and last <= pd.Timestamp(cfg["end"])
              and (first - pd.Timestamp(cfg["start"])).days < 7 and (pd.Timestamp(cfg["end"]) - last).days < 7,
              f"{first:%d %b %Y} – {last:%d %b %Y}")
    check("coverage", "At least two years of weeks (needed for yearly season in an MMM)", n_weeks >= 104,
          f"{n_weeks} weeks ≈ {n_weeks / 52.18:.1f} years")
    check("coverage", "Last 12 weeks available for the MAPE holdout", n_weeks - 12 >= 104,
          f"train {n_weeks - 12} weeks, holdout 12")
    months = pd.to_datetime(mac["month_start"])
    need = pd.period_range(first.to_period("M") - 1, weeks["date"].max().to_period("M"), freq="M")
    check("coverage", "Macro months cover every week (and the month before, for the 1-month lag)",
          set(need.to_timestamp()) <= set(months), f"{len(mac)} months, {months.min():%b %Y} – {months.max():%b %Y}")
    macro_cols = ["cpi", "unemployment", "confidence", "retail_sales", "interest_rate", "fuel_price", "covid_stringency"]
    gaps_m = {c: int(model[c].isna().sum()) for c in macro_cols if c in model}
    check("coverage", "Every week has its macro values", sum(gaps_m.values()) == 0,
          ", ".join(f"{c}: {k} empty" for c, k in gaps_m.items() if k) or "all filled")
    check("coverage", "Every festival falls in a week of DIM_WEEK", fest["week_id"].isin(weeks["week_id"]).all(),
          f"{len(fest)} festivals in {fest['week_id'].nunique()} weeks")
    if india:
        years = range(first.year + 1, last.year)               # full calendar years in the data
        dyears = set(pd.to_datetime(fest.loc[fest["festival_name"] == "Diwali", "festival_date"]).dt.year)
        check("coverage", "Diwali is in every full year", set(years) <= dyears, ", ".join(map(str, sorted(dyears))))

    # ---------------- Synthetic data ----------------
    syn = ["spend_tv", "spend_outdoor", "spend_sampling", "distribution_pct", "stockout_days", "competitor_ad_spend"]
    if india:
        syn.append("retail_sales")              # generated macro factor (no official monthly index)
    ref = ["net_sales", "trend", "festival_flag", "season_sin_1", "season_cos_1", "season_sin_2", "season_cos_2"]
    r = pd.concat([g[syn + ref].corr().loc[syn, ref].abs() for _, g in model.groupby("zone_id")]).groupby(level=0).max()
    offline = ["spend_tv", "spend_outdoor", "spend_sampling"]
    planned, r = r.loc[offline], r.drop(index=offline)         # they follow the festivals by choice: checked apart
    worst_pair = r.stack().idxmax()
    check("synthetic", "Synthetic drivers other than offline ads unrelated to sales, trend, festivals and season (all |r| < 0.3)",
          (r < 0.3).all().all(), f"largest |r| = {r.max().max():.2f} ({worst_pair[0]} vs {worst_pair[1]})")
    when = model.merge(t["dim_week"][["week_id", "week_start_date"]], on="week_id")["week_start_date"]
    cal = indian_season.festive_calendar(when)
    fest_week = (cal["diwali_week"] + cal["pre_diwali_week"] + cal["small_festival_week"]) > 0
    times = {c: model.loc[fest_week, c].mean() / model.loc[~fest_week, c].mean() for c in offline}
    check("synthetic", "TV, Outdoor and Sampling are not tied to the festivals", max(times.values()) < 1.5,
          "Spend in festival weeks against the other weeks: " + ", ".join(f"{c[6:].capitalize() if c != 'spend_tv' else 'TV'} {v:.1f} times" for c, v in times.items())
          + f"; largest |r| with net sales {planned['net_sales'].max():.2f}", level="warn")
    off = mc[mc["media_type"] == "Offline"]
    on_weeks = off.assign(on=off["spend"] > 0).groupby("channel_name")["on"].mean()
    check("synthetic", "Offline channels run in bursts (some weeks on, some off)", on_weeks.between(0.02, 0.9).all(),
          ", ".join(f"{k} {v:.0%} of weeks" for k, v in on_weeks.items()))
    share = o.merge(t["dim_outlet"], on="outlet_id").groupby("outlet_name")["sales_share"].agg(["min", "max"])
    plan = {"KIRANA": (0.75, 0.92), "SUPERMARKET": (0.09, 0.16), "QUICK_COMMERCE": (0.0, 0.08)}
    check("synthetic", "Outlet shares in their planned ranges (kirana 75–92%, supermarket 9–16%, quick-commerce 0–8%)",
          all(plan[k][0] <= share.loc[k, "min"] and share.loc[k, "max"] <= plan[k][1] for k in plan),
          ", ".join(f"{k} {share.loc[k, 'min']:.1%}–{share.loc[k, 'max']:.1%}" for k in plan))

    # ---------------- Privacy ----------------
    all_cols = [c for df in files.values() for c in df.columns]
    check("privacy", "No personal-data columns (email, phone, address, customer …)",
          not [c for c in all_cols if PERSONAL.search(c)])
    text = pd.concat([df.select_dtypes(exclude="number").astype(str).stack() for df in files.values()])
    found = text.str.contains(r"@|\b\d{10}\b", regex=True)
    check("privacy", "No text value looks like an email address or phone number", not found.any())
    check("privacy", "Sales are weekly totals (no customer- or order-level rows)", len(s) == n_weeks * n_zones,
          f"{len(s)} rows = {n_weeks} weeks × {n_zones} zone(s)")

    # ---------------- Outliers and anomalies (warnings) ----------------
    sw = s.merge(weeks[["week_id", "date"]], on="week_id").sort_values("date").reset_index(drop=True)
    odd = unusual_weeks(sw["net_sales"], sw["date"])
    check("anomalies", "Weekly net sales without unusual weeks", not odd,
          f"{len(odd)} weeks: {', '.join(odd)}" if odd else "", level="warning")
    jump = sw["net_sales"].pct_change().abs()
    big = list(sw.loc[jump > 0.5, "date"].dt.strftime("%d %b %Y"))
    check("anomalies", "No week-on-week change in net sales above 50%", not big,
          f"{len(big)} weeks: {', '.join(big)}" if big else "", level="warning")
    grp = mc[mc["media_type"] == "Online"].groupby(["week_id", "model_group"])["spend"].sum().unstack(fill_value=0)
    grp = grp.reindex(weeks["week_id"]).fillna(0)
    flagged = {}
    for g in grp:
        active = grp[g] > 0
        if active.mean() > 0.5:
            u = unusual_weeks(grp.loc[active, g].reset_index(drop=True),
                              weeks.set_index("week_id").loc[active[active].index, "date"].reset_index(drop=True))
            if u:
                flagged[g] = len(u)
    check("anomalies", "Online spend per model group without unusual weeks", not flagged,
          ", ".join(f"{g}: {k} weeks" for g, k in flagged.items()), level="warning")
    zero = (grp == 0).mean()
    sparse = zero[zero > 0.5]
    check("anomalies", "Online channel groups spend in most weeks", sparse.empty,
          ", ".join(f"{g}: zero in {v:.0%} of weeks" for g, v in sparse.items()), level="warning")
    if cfg:
        span = ids.assign(day=pd.to_datetime(ids["DATE_DAY"])).groupby("b")["day"].agg(["min", "max"])
        late = span[span["min"] > first + pd.Timedelta(days=6)]
        early = span[span["max"] < last - pd.Timedelta(days=6)]
        steps = [f"{b} joins {v:%d %b %Y}" for b, v in late["min"].items()]
        steps += [f"{b} stops {v:%d %b %Y}" for b, v in early["max"].items()]
        check("anomalies", "All brands cover the whole period (no sales steps from brands joining or leaving)",
              not steps, "; ".join(steps), level="warning")

    # ---------------- Report ----------------
    w = weeks["date"]
    head = ((f"Dataset `{BRAND}` ({len(cfg['brands'])} Conjura brands, converted to INR at fixed rates)"
             if cfg else f"Brand `{BRAND}`") + f" · {n_zones} zone(s): {', '.join(t['dim_zone']['zone_name'])} · "
            f"{len(w)} full weeks ({w.min():%d %b %Y} – {(w.max() + pd.Timedelta(days=6)):%d %b %Y}) · "
            "generated by `src/data/validate_data.py` (`make check-data`)")
    n_pass = sum(r[2] == "Pass" for r in results)
    n_warn = sum(r[2] == "Warning" for r in results)
    n_fail = sum(r[2] == "FAIL" for r in results)
    lines = ["# Data quality report", "", head, "",
             f"**{len(results)} checks: {n_pass} passed, {n_warn} warnings, {n_fail} failed.** "
             "A failed check stops the build; a warning is only flagged for review.", "",
             "## Summary by dimension", "", "| Dimension | What it checks | Checks | Pass | Warning | Fail |",
             "|---|---|---|---|---|---|"]
    for k, (title, brief) in DIMENSIONS.items():
        rs = [r for r in results if r[0] == k]
        if rs:
            lines.append(f"| {title} | {brief} | {len(rs)} | {sum(r[2] == 'Pass' for r in rs)} | "
                         f"{sum(r[2] == 'Warning' for r in rs)} | {sum(r[2] == 'FAIL' for r in rs)} |")
    conj = f"Conjura, {len(cfg.get('brands', []))} brands converted to INR" if india else "Conjura"
    src = {"dim_zone": "Defined (India, INR)" if india else "Conjura", "dim_week": "Conjura (dates)",
           "dim_channel": "Conjura (9 online) + use case (3 offline)",
           "dim_outlet": "Use case (kirana, supermarket, quick-commerce)",
           "dim_festival": ("Government of India gazetted holidays (DoPT)" if india
                            else "US federal holidays and retail events, calculated from their rules"),
           "fact_weekly_sales": conj, "fact_media": f"{conj} (online) + synthetic (offline)",
           "fact_price_promotion": f"{conj} + synthetic list_price, promo_type",
           "fact_distribution": "Synthetic", "fact_competitor": "Synthetic",
           "fact_outlet_sales": f"Synthetic split of the real net sales ({conj})",
           "fact_macro_monthly": ("OECD via FRED (CPI, 3-month rate), MoSPI PLFS (unemployment), RBI (consumer confidence), "
                                  "PPAC (petrol from Dec 2021), Oxford tracker (COVID); synthetic retail sales and earlier petrol"
                                  if india else "FRED (BLS, Census, OECD, EIA, Univ. of Michigan); COVID stringency: Oxford tracker")}
    lines += ["", "## Tables", "", "| Table | Rows × columns | Source |", "|---|---|---|"]
    lines += [f"| {n} | {len(df):,} × {df.shape[1]} | {src[n]} |" for n, df in t.items()]
    lines += [f"| weekly_modelling_dataset | {len(model):,} × {model.shape[1]} | Join of the tables above |"]
    for i, (k, (title, brief)) in enumerate(DIMENSIONS.items(), 1):
        rs = [r for r in results if r[0] == k]
        if not rs:
            continue
        lines += ["", f"## {i}. {title}", "", brief, "", "| Check | Result | Detail |", "|---|---|---|"]
        lines += [f"| {c} | {'**FAIL**' if st == 'FAIL' else st} | {det} |" for _, c, st, det in rs]
    warns = [r for r in results if r[2] == "Warning"]
    if warns:
        lines += ["", "## Review of the warnings", "", "| Warning | Why it is acceptable |", "|---|---|"]
        lines += [f"| {c} | {WARNING_REVIEW.get(c, 'To review.')} |" for _, c, _, _ in warns]
    num = model.drop(columns=["model_row_id", "zone_id", "week_id"]).select_dtypes("number")
    lines += ["", "## Data profile (weekly modelling dataset)", "",
              "Each numeric column of the file the model uses: range, average, spread, share of zero weeks and "
              "empty cells.", "", "| Column | Min | Max | Mean | Std | Zero weeks | Empty |", "|---|---|---|---|---|---|---|"]
    fmt = lambda v: f"{v:,.4f}" if abs(v) < 10 else f"{v:,.0f}"
    for c in num:
        x = num[c]
        lines.append(f"| {c} | {fmt(x.min())} | {fmt(x.max())} | {fmt(x.mean())} | {fmt(x.std())} | "
                     f"{(x == 0).mean():.0%} | {x.isna().mean():.0%} |")
    lines += ["", "## File checksums (MD5)", "",
              "A clean rebuild (`make dataset`) gives the same checksums: the build is reproducible "
              "(fixed random seed, fixed exchange rates).", "", "| File | MD5 |", "|---|---|"]
    lines += [f"| tables/{n}.csv | `{md5(T / f'{n}.csv')}` |" for n in t]
    lines += [f"| weekly_modelling_dataset.csv | `{md5(PROCESSED / 'weekly_modelling_dataset.csv')}` |", ""]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines))
    for _, c, st, det in results:
        print({"Pass": "PASS ", "Warning": "WARN ", "FAIL": "FAIL "}[st] + c + (f"  ({det})" if det else ""))
    print(f"{len(results)} checks: {n_pass} passed, {n_warn} warnings, {n_fail} failed")
    print(f"report: {REPORT.relative_to(ROOT)}")
    if n_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
