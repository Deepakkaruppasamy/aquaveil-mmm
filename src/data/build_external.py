"""Build DIM_FESTIVAL and FACT_MACRO_MONTHLY from public data (Src J).

Festivals: the US federal holiday calendar (5 U.S.C. 6103) and the main US
retail events, calculated from their fixed rules (e.g. Thanksgiving = 4th
Thursday of November), so the dates are exact.

Macro factors (US, monthly), from FRED (Federal Reserve Bank of St. Louis),
saved in data/raw/external/fred_<series>.csv by scripts/download_external.py:
  cpi_index           CPIAUCSL         CPI, all urban consumers (BLS), 1982-84 = 100
  unemployment_rate   UNRATE           unemployment rate, % (BLS)
  consumer_confidence UMCSENT          University of Michigan consumer sentiment
                                       (the OECD confidence series ends January 2024)
  retail_sales_index  RSAFS            retail and food services sales (Census), 2021 average = 100
  interest_rate_3m    IR3TIB01USM156N  3-month interbank rate, % (OECD)
  fuel_price          GASREGW          regular petrol, USD per gallon (EIA), weekly averaged to months
  covid_stringency    OxCGRT stringency index, weighted average of vaccinated and
                      non-vaccinated (Our World in Data, data/raw/external/covid-stringency-index.csv),
                      daily averaged to months;
                      0 from January 2023, when the tracker and the measures ended
"""
from datetime import date, timedelta

import pandas as pd

from common import INTERIM, ROOT, write

EXT = ROOT / "data" / "raw" / "external"
FRED = {"cpi_index": "CPIAUCSL", "unemployment_rate": "UNRATE", "consumer_confidence": "UMCSENT",
        "retail_sales_index": "RSAFS", "interest_rate_3m": "IR3TIB01USM156N", "fuel_price": "GASREGW"}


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


def main() -> None:
    zones = pd.read_csv(INTERIM / "dim_zone.csv")
    weeks = pd.read_csv(INTERIM / "dim_week.csv", parse_dates=["week_start_date", "month_start"])

    # ---- DIM_FESTIVAL ----
    rows = []
    first, last = weeks["week_start_date"].min(), weeks["week_start_date"].max() + pd.Timedelta(days=6)
    wid = dict(zip(weeks["week_start_date"], weeks["week_id"]))
    for _, z in zones[zones["country_code"] == "US"].iterrows():
        for year in range(first.year, last.year + 1):
            for name, d, kind in us_festivals(year):
                d = pd.Timestamp(d)
                if first <= d <= last:
                    rows.append((int(z["zone_id"]), wid[d - pd.Timedelta(days=d.weekday())], name, d.date(), kind))
    fest = pd.DataFrame(rows, columns=["zone_id", "week_id", "festival_name", "festival_date", "festival_type"])
    fest = fest.sort_values(["zone_id", "festival_date"]).reset_index(drop=True)
    fest.insert(0, "festival_id", range(1, len(fest) + 1))
    fest = fest[["festival_id", "zone_id", "week_id", "festival_name", "festival_date", "festival_type"]]

    # ---- FACT_MACRO_MONTHLY (US) ----
    macro = None
    for col, sid in FRED.items():
        s = pd.read_csv(EXT / f"fred_{sid}.csv", parse_dates=["observation_date"])
        s = s.rename(columns={"observation_date": "month_start", sid: col})
        macro = s if macro is None else macro.merge(s, on="month_start", how="outer")
    base = macro.loc[macro["month_start"].dt.year == 2021, "retail_sales_index"].mean()
    macro["retail_sales_index"] = (macro["retail_sales_index"] / base * 100).round(2)

    covid_file = EXT / "covid-stringency-index.csv"
    if covid_file.exists():
        c = pd.read_csv(covid_file)
        value = c.columns[-1]                   # columns: Entity, Code, Day, ..., weighted average (last)
        c = c[c["Code"] == "USA"]
        c = c.assign(month_start=pd.to_datetime(c["Day"]).dt.to_period("M").dt.to_timestamp())
        monthly = c.groupby("month_start")[value].mean().round(2).rename("covid_stringency")
        macro = macro.merge(monthly.reset_index(), on="month_start", how="left")
    else:
        macro["covid_stringency"] = pd.NA
    macro.loc[macro["month_start"] >= "2023-01-01", "covid_stringency"] = 0.0

    us = zones.loc[zones["country_code"] == "US", "zone_id"]
    macro = pd.concat([macro.assign(zone_id=int(z)) for z in us], ignore_index=True)
    macro = macro.sort_values(["zone_id", "month_start"]).reset_index(drop=True)
    macro.insert(0, "macro_id", range(1, len(macro) + 1))
    macro["month_start"] = macro["month_start"].dt.date
    macro = macro[["macro_id", "zone_id", "month_start", *FRED, "covid_stringency"]]

    for name, t in [("dim_festival", fest), ("fact_macro_monthly", macro)]:
        p = write(t, INTERIM, name)
        print(f"{p.relative_to(ROOT)}: {len(t)} rows")
    missing = int(macro["covid_stringency"].isna().sum())
    if missing:
        print(f"covid_stringency empty for {missing} months: add data/raw/external/covid-stringency-index.csv")


if __name__ == "__main__":
    main()
