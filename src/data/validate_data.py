"""Check the built tables and write docs/data/data_quality_report.md.

Checks: primary keys unique, foreign keys valid (in SQLite), one row per grain,
weekly totals equal the raw daily totals, no negative values, synthetic values
in sensible ranges, modelling dataset consistent with the tables.
"""
import sqlite3

import pandas as pd

from common import BRAND, DATASETS, PROCESSED, ROOT, load_days

T = PROCESSED / "tables"
REPORT = ROOT / "docs" / "data" / f"data_quality_report_{BRAND}.md"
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


def main() -> None:
    t = {n: pd.read_csv(T / f"{n}.csv") for n in PK}
    model = pd.read_csv(PROCESSED / "weekly_modelling_dataset.csv")
    results = []   # (check, passed, detail)

    def check(name, ok, detail=""):
        results.append((name, bool(ok), detail))

    # Keys in SQLite
    con = sqlite3.connect(":memory:")
    for n, df in t.items():
        df.to_sql(n, con, index=False)
    model.to_sql("weekly_modelling_dataset", con, index=False)
    for n, k in PK.items():
        dup = con.execute(f"SELECT COUNT(*) - COUNT(DISTINCT {k}) FROM {n}").fetchone()[0]
        nul = con.execute(f"SELECT COUNT(*) FROM {n} WHERE {k} IS NULL").fetchone()[0]
        check(f"PK {n}.{k} unique and not empty", dup == 0 and nul == 0, f"{len(t[n])} rows")
    bad_fk = 0
    for child, col, parent in FK:
        bad = con.execute(f"SELECT COUNT(*) FROM {child} c LEFT JOIN {parent} p ON c.{col} = p.{col} "
                          f"WHERE p.{col} IS NULL").fetchone()[0]
        bad_fk += bad
    check(f"All {len(FK)} foreign keys point to an existing primary key", bad_fk == 0, f"{bad_fk} broken links")
    for n, cols in GRAIN.items():
        check(f"{n}: one row per {' + '.join(cols)}", not t[n].duplicated(cols).any())

    # Weekly totals equal raw daily totals (same days)
    raw = load_days(BRAND)                     # same rows and exchange rates as the build
    raw["week_start_date"] = raw["week_start_date"].dt.strftime("%Y-%m-%d")
    kept = (t["fact_weekly_sales"].merge(t["dim_zone"], on="zone_id").merge(t["dim_week"], on="week_id")
            [["zone_name", "week_start_date"]])
    raw = raw.merge(kept, on=["zone_name", "week_start_date"])       # same full weeks as the tables
    s = t["fact_weekly_sales"]
    pairs = [("orders", raw["ALL_PURCHASES"].sum(), s["orders"].sum()),
             ("units", raw["ALL_PURCHASES_UNITS"].sum(), s["units"].sum()),
             ("gross_sales", raw["ALL_PURCHASES_ORIGINAL_PRICE"].sum(), s["gross_sales"].sum()),
             ("net_sales", (raw["ALL_PURCHASES_ORIGINAL_PRICE"] - raw["ALL_PURCHASES_GROSS_DISCOUNT"]).sum(), s["net_sales"].sum())]
    online = t["fact_media"].merge(t["dim_channel"], on="channel_id").query("media_type == 'Online'")
    pairs += [("online spend", raw.filter(like="_SPEND").fillna(0).sum().sum(), online["spend"].sum()),
              ("online impressions", raw.filter(like="_IMPRESSIONS").fillna(0).sum().sum(), online["impressions"].sum())]
    for name, a, b in pairs:
        check(f"Weekly {name} total equals raw daily total", abs(a - b) <= max(1.0, 1e-6 * abs(a)),
              f"raw {a:,.2f} vs weekly {b:,.2f}")

    # No negative values
    can_be_negative = {"consumer_confidence"}      # confidence surveys reported as net balances can be below 0
    neg = {n: int((df.select_dtypes("number").drop(columns=list(can_be_negative & set(df.columns))) < 0).sum().sum())
           for n, df in t.items()}
    check("No negative values (except consumer confidence net balances)", sum(neg.values()) == 0)

    # Synthetic values in sensible ranges
    d, p = t["fact_distribution"], t["fact_price_promotion"]
    check("Distribution % between 0 and 100, weighted >= numeric",
          d[["numeric_distribution_pct", "weighted_distribution_pct"]].stack().between(0, 100).all()
          and (d["weighted_distribution_pct"] >= d["numeric_distribution_pct"]).all())
    check("stockout_days between 0 and 7", d["stockout_days"].between(0, 7).all())
    check("list_price never below avg_selling_price", (p["list_price"] >= p["avg_selling_price"]).all())
    check("discount_rate between 0 and 1", p["discount_rate"].between(0, 1).all())
    check("avg_selling_price = avg_unit_value x (1 - discount_rate)",
          (p["avg_selling_price"] - p["avg_unit_value"] * (1 - p["discount_rate"])).abs().max() < 0.01)

    # Outlet split: shares add up to 1 and outlet sales add up to the real weekly net sales
    o = t["fact_outlet_sales"]
    check("Outlet sales shares add up to 1 every week",
          (o.groupby(["zone_id", "week_id"])["sales_share"].sum() - 1).abs().max() < 0.0002,
          f"{o['outlet_id'].nunique()} outlet types")
    osum = o.groupby(["zone_id", "week_id"])["net_sales"].sum().reindex(s.set_index(["zone_id", "week_id"]).index)
    check("Outlet net sales add up to FACT_WEEKLY_SALES net_sales every week",
          (osum.to_numpy() - s["net_sales"].to_numpy()).__abs__().max() < 0.02)

    # Modelling dataset consistent with the tables
    check("Modelling dataset: one row per zone and week, same weeks as sales",
          not model.duplicated(["zone_id", "week_id"]).any() and len(model) == len(s))
    check("Modelling net_sales equals FACT_WEEKLY_SALES", abs(model["net_sales"].sum() - s["net_sales"].sum()) < 1)
    spend_cols = [c for c in model.columns if c.startswith("spend_")]
    check("Modelling spend columns equal FACT_MEDIA total", abs(model[spend_cols].sum().sum() - t["fact_media"]["spend"].sum()) < 1)

    # Synthetic drivers must not line up with real sales, trend, festivals or season
    syn = ["spend_tv", "spend_outdoor", "spend_sampling", "distribution_pct", "stockout_days", "competitor_ad_spend"]
    if (t["dim_zone"]["country_code"] == "IN").any():
        syn.append("retail_sales")              # generated macro factor (no official monthly index)
    ref = ["net_sales", "trend", "festival_flag", "season_sin_1", "season_cos_1", "season_sin_2", "season_cos_2"]
    r = pd.concat([g[syn + ref].corr().loc[syn, ref].abs() for _, g in model.groupby("zone_id")]).groupby(level=0).max()
    worst = r.stack().idxmax()
    check("Synthetic drivers unrelated to sales, trend, festivals and season (all |r| < 0.3)",
          (r < 0.3).all().all(), f"largest |r| = {r.max().max():.2f} ({worst[0]} vs {worst[1]})")

    # Public data coverage
    macro_cols = ["cpi", "unemployment", "confidence", "retail_sales", "interest_rate", "fuel_price", "covid_stringency"]
    gaps = {c: int(model[c].isna().sum()) for c in macro_cols if c in model}
    check("Every week has its macro values (previous or same month)", sum(gaps.values()) == 0,
          ", ".join(f"{c}: {n} empty" for c, n in gaps.items() if n) or "all filled")
    f = t["dim_festival"]
    check("Every festival falls in a week of DIM_WEEK", f["week_id"].isin(t["dim_week"]["week_id"]).all(),
          f"{len(f)} festivals in {f['week_id'].nunique()} weeks")

    # ---- Report ----
    w = pd.to_datetime(t["dim_week"]["week_start_date"])
    lines = ["# Data quality report", "",
             (f"Dataset `{BRAND}` ({len(DATASETS[BRAND]['brands'])} Conjura brands, converted to INR at fixed rates)"
              if BRAND in DATASETS else f"Brand `{BRAND}`") + f" · {len(t['dim_zone'])} zone(s): {', '.join(t['dim_zone']['zone_name'])} · {len(w)} full weeks "
             f"({w.min():%d %b %Y} – {(w.max() + pd.Timedelta(days=6)):%d %b %Y}) · generated by `src/data/validate_data.py`", "",
             "## Tables", "", "| Table | Rows | Source |", "|---|---|---|"]
    india = (t["dim_zone"]["country_code"] == "IN").any()
    conj = "Conjura, 15 brands converted to INR" if india else "Conjura"
    src = {"dim_zone": "Defined (India, INR)" if india else "Conjura", "dim_week": "Conjura (dates)",
           "dim_channel": "Conjura (9 online) + use case (3 offline)",
           "dim_outlet": "Use case (kirana, supermarket, quick-commerce)",
           "dim_festival": ("Government of India gazetted holidays (DoPT) + Black Friday" if india
                            else "US federal holidays and retail events, calculated from their rules"),
           "fact_weekly_sales": conj, "fact_media": f"{conj} (online) + synthetic (offline)",
           "fact_price_promotion": f"{conj} + synthetic list_price, promo_type",
           "fact_distribution": "Synthetic", "fact_competitor": "Synthetic",
           "fact_outlet_sales": f"Synthetic split of the real net sales ({conj})",
           "fact_macro_monthly": ("OECD via FRED (CPI, 3-month rate), MoSPI PLFS (unemployment), RBI (consumer confidence), "
                                  "PPAC (petrol from Dec 2021), Oxford tracker (COVID); synthetic retail sales and earlier petrol"
                                  if india else "FRED (BLS, Census, OECD, EIA, Univ. of Michigan); COVID stringency: Oxford tracker")}
    lines += [f"| {n} | {len(df):,} | {src[n]} |" for n, df in t.items()]
    lines += [f"| weekly_modelling_dataset | {len(model):,} ({model.shape[1]} columns) | Join of the tables above |", "",
              "## Checks", "", "| Check | Result | Detail |", "|---|---|---|"]
    lines += [f"| {c} | {'Pass' if ok else '**FAIL**'} | {d} |" for c, ok, d in results]
    empty = [f"{c} ({int(model[c].isna().sum())} of {len(model)} weeks)" for c in model.columns if model[c].isna().any()]
    lines += ["", f"**Passed {sum(ok for _, ok, _ in results)} of {len(results)} checks.**", "",
              "## Columns still empty", "", ", ".join(f"`{c}`" for c in empty) or "None", ""]
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text("\n".join(lines))
    for c, ok, d in results:
        print(("PASS " if ok else "FAIL ") + c + (f"  ({d})" if d else ""))
    print(f"report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
