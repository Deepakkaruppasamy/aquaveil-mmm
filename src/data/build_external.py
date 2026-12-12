"""Build DIM_FESTIVAL and FACT_MACRO_MONTHLY from public data (Src J), for every zone.

Festivals
  US: federal holiday calendar (5 U.S.C. 6103) and the main US retail events,
      calculated from their fixed rules (e.g. Thanksgiving = 4th Thursday of November).
  UK: official England and Wales bank holidays from gov.uk (including the 2022
      Platinum Jubilee, the 2022 State Funeral and the 2023 coronation), plus retail
      events (Valentine's Day, Mothering Sunday, Father's Day, Black Friday, Cyber Monday).

Macro factors (monthly), files in data/raw/external/ (scripts/download_external.py):
  attribute            US                                   UK
  cpi_index            CPIAUCSL (BLS)                       GBRCPIALLMINMEI (OECD, 2015 = 100)
  unemployment_rate    UNRATE (BLS)                         LRHUTTTTGBM156S (OECD)
  consumer_confidence  UMCSENT (University of Michigan)     CSCICP02GBM460S (OECD consumer survey, net balance)
  retail_sales_index   RSAFS (Census), 2021 average = 100   GBRSLRTTO01GPSAM monthly volume growth (OECD),
                                                            chained, 2021 average = 100
  interest_rate_3m     IR3TIB01USM156N (OECD)               IR3TIB01GBM156N (OECD)
  fuel_price           GASREGW, USD per gallon (EIA)        weekly unleaded petrol, pence per litre (gov.uk)
  covid_stringency     OxCGRT stringency index via Our World in Data, daily averaged to months;
                       0 from January 2023, when the tracker and the measures ended
Each zone keeps its own units; the model compares them within a zone.
"""
from datetime import date, timedelta

import pandas as pd

from common import INTERIM, ROOT, write

EXT = ROOT / "data" / "raw" / "external"
US_FRED = {"cpi_index": "CPIAUCSL", "unemployment_rate": "UNRATE", "consumer_confidence": "UMCSENT",
           "retail_sales_index": "RSAFS", "interest_rate_3m": "IR3TIB01USM156N", "fuel_price": "GASREGW"}
GB_FRED = {"cpi_index": "GBRCPIALLMINMEI", "unemployment_rate": "LRHUTTTTGBM156S",
           "consumer_confidence": "CSCICP02GBM460S", "interest_rate_3m": "IR3TIB01GBM156N"}
MACRO_COLS = ["cpi_index", "unemployment_rate", "consumer_confidence", "retail_sales_index",
              "interest_rate_3m", "fuel_price"]
COVID_CODE = {"US": "USA", "GB": "GBR"}


def nth_weekday(year: int, month: int, weekday: int, n: int) -> date:
    """n-th given weekday of a month (weekday: Monday=0); n=-1 means the last one."""
    if n > 0:
        d = date(year, month, 1)
        d += timedelta(days=(weekday - d.weekday()) % 7)
        return d + timedelta(weeks=n - 1)
    d = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
    return d - timedelta(days=(d.weekday() - weekday) % 7)


def us_festivals(year: int) -> list:
    thanksgiving = nth_weekday(year, 11, 3, 4)
    days = [
        ("New Year's Day", date(year, 1, 1), "public_holiday"),
        ("Martin Luther King Jr. Day", nth_weekday(year, 1, 0, 3), "public_holiday"),
        ("Valentine's Day", date(year, 2, 14), "retail_event"),
        ("Presidents' Day", nth_weekday(year, 2, 0, 3), "public_holiday"),
        ("Mother's Day", nth_weekday(year, 5, 6, 2), "retail_event"),
        ("Memorial Day", nth_weekday(year, 5, 0, -1), "public_holiday"),
        ("Father's Day", nth_weekday(year, 6, 6, 3), "retail_event"),
        ("Independence Day", date(year, 7, 4), "public_holiday"),
        ("Labor Day", nth_weekday(year, 9, 0, 1), "public_holiday"),
        ("Columbus Day", nth_weekday(year, 10, 0, 2), "public_holiday"),
        ("Veterans Day", date(year, 11, 11), "public_holiday"),
        ("Thanksgiving Day", thanksgiving, "public_holiday"),
        ("Black Friday", thanksgiving + timedelta(days=1), "retail_event"),
        ("Cyber Monday", thanksgiving + timedelta(days=4), "retail_event"),
        ("Christmas Day", date(year, 12, 25), "public_holiday"),
    ]
    if year >= 2021:   # federal holiday since 17 June 2021
        days.append(("Juneteenth", date(year, 6, 19), "public_holiday"))
    return days


def gb_festivals() -> list:
    bh = pd.read_csv(EXT / "govuk_bank_holidays_england_and_wales.csv", parse_dates=["date"])
    days = [(r.title, r.date.date(), "public_holiday") for r in bh.itertuples()]
    for r in bh[bh["title"] == "Easter Monday"].itertuples():           # Mothering Sunday = Easter Sunday - 21 days
        days.append(("Mothering Sunday", (r.date - pd.Timedelta(days=22)).date(), "retail_event"))
    for year in sorted(bh["date"].dt.year.unique()):
        thanksgiving = nth_weekday(year, 11, 3, 4)
        days += [("Valentine's Day", date(year, 2, 14), "retail_event"),
                 ("Father's Day", nth_weekday(year, 6, 6, 3), "retail_event"),
                 ("Black Friday", thanksgiving + timedelta(days=1), "retail_event"),
                 ("Cyber Monday", thanksgiving + timedelta(days=4), "retail_event")]
    return days


def fred(sid: str, col: str) -> pd.DataFrame:
    s = pd.read_csv(EXT / f"fred_{sid}.csv", parse_dates=["observation_date"])
    return s.rename(columns={"observation_date": "month_start", sid: col})


def covid(code: str) -> pd.DataFrame:
    path = EXT / "covid-stringency-index.csv"
    if not path.exists():
        return pd.DataFrame(columns=["month_start", "covid_stringency"])
    c = pd.read_csv(path)
    value = c.columns[-1]                   # columns: Entity, Code, Day, ..., weighted average (last)
    c = c[c["Code"] == code]
    c = c.assign(month_start=pd.to_datetime(c["Day"]).dt.to_period("M").dt.to_timestamp())
    return c.groupby("month_start")[value].mean().round(2).rename("covid_stringency").reset_index()


def us_macro() -> pd.DataFrame:
    macro = None
    for col, sid in US_FRED.items():
        s = fred(sid, col)
        macro = s if macro is None else macro.merge(s, on="month_start", how="outer")
    base = macro.loc[macro["month_start"].dt.year == 2021, "retail_sales_index"].mean()
    macro["retail_sales_index"] = (macro["retail_sales_index"] / base * 100).round(2)
    return macro


def gb_macro() -> pd.DataFrame:
    macro = None
    for col, sid in GB_FRED.items():
        s = fred(sid, col)
        macro = s if macro is None else macro.merge(s, on="month_start", how="outer")
    g = fred("GBRSLRTTO01GPSAM", "growth")                  # monthly % change in retail volume
    g["retail_sales_index"] = (1 + g["growth"] / 100).cumprod()
    base = g.loc[g["month_start"].dt.year == 2021, "retail_sales_index"].mean()
    g["retail_sales_index"] = (g["retail_sales_index"] / base * 100).round(2)
    macro = macro.merge(g[["month_start", "retail_sales_index"]], on="month_start", how="left")
    f = pd.read_csv(EXT / "govuk_weekly_road_fuel_prices.csv")
    f["month_start"] = pd.to_datetime(f["Date"], format="%d/%m/%Y").dt.to_period("M").dt.to_timestamp()
    fuel = f.groupby("month_start")["ULSP_pence_per_litre"].mean().round(2).rename("fuel_price").reset_index()
    return macro.merge(fuel, on="month_start", how="left")


def main() -> None:
    zones = pd.read_csv(INTERIM / "dim_zone.csv")
    weeks = pd.read_csv(INTERIM / "dim_week.csv", parse_dates=["week_start_date", "month_start"])
    sales = pd.read_csv(INTERIM / "fact_weekly_sales.csv")

    # ---- DIM_FESTIVAL ----
    rows = []
    wid = dict(zip(weeks["week_start_date"], weeks["week_id"]))
    for _, z in zones.iterrows():
        zw = weeks[weeks["week_id"].isin(sales.loc[sales["zone_id"] == z["zone_id"], "week_id"])]
        first, last = zw["week_start_date"].min(), zw["week_start_date"].max() + pd.Timedelta(days=6)
        if z["country_code"] == "US":
            days = [f for y in range(first.year, last.year + 1) for f in us_festivals(y)]
        elif z["country_code"] == "GB":
            days = gb_festivals()
        else:
            days = []
        for name, d, kind in days:
            d = pd.Timestamp(d)
            if first <= d <= last:
                rows.append((int(z["zone_id"]), wid[d - pd.Timedelta(days=d.weekday())], name, d.date(), kind))
    fest = pd.DataFrame(rows, columns=["zone_id", "week_id", "festival_name", "festival_date", "festival_type"])
    fest = fest.sort_values(["zone_id", "festival_date"], kind="stable").reset_index(drop=True)
    fest.insert(0, "festival_id", range(1, len(fest) + 1))
    fest = fest[["festival_id", "zone_id", "week_id", "festival_name", "festival_date", "festival_type"]]

    # ---- FACT_MACRO_MONTHLY ----
    parts = []
    for _, z in zones.iterrows():
        cc = z["country_code"]
        if cc not in COVID_CODE:
            continue
        m = us_macro() if cc == "US" else gb_macro()
        m = m.merge(covid(COVID_CODE[cc]), on="month_start", how="left")
        m.loc[m["month_start"] >= "2023-01-01", "covid_stringency"] = 0.0
        parts.append(m.assign(zone_id=int(z["zone_id"])))
    macro = pd.concat(parts, ignore_index=True).sort_values(["zone_id", "month_start"]).reset_index(drop=True)
    macro.insert(0, "macro_id", range(1, len(macro) + 1))
    macro["month_start"] = macro["month_start"].dt.date
    macro = macro[["macro_id", "zone_id", "month_start", *MACRO_COLS, "covid_stringency"]]

    for name, t in [("dim_festival", fest), ("fact_macro_monthly", macro)]:
        p = write(t, INTERIM, name)
        print(f"{p.relative_to(ROOT)}: {len(t)} rows")
    missing = int(macro["covid_stringency"].isna().sum())
    if missing:
        print(f"covid_stringency empty for {missing} months: add data/raw/external/covid-stringency-index.csv")


if __name__ == "__main__":
    main()
