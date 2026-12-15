"""Build DIM_FESTIVAL and FACT_MACRO_MONTHLY from public data (Src J), by the zone's country.

India (zone India):
  Festivals: Government of India gazetted holidays (DoPT lists for Delhi, 2020-2024:
             Diwali, Holi, Dussehra, Eid, Christmas, national days ...) plus Black Friday
             (day after the 4th Thursday of November), the biggest online sale week.
  Macro factors (monthly), files in data/raw/external/:
    cpi_index            INDCPIALLMINMEI (OECD via FRED, 2015 = 100)
    unemployment_rate    PLFS quarterly bulletins (MoSPI), urban, age 15+, each month of the quarter
    consumer_confidence  RBI Consumer Confidence Survey, current situation index (every two months;
                         months between rounds take the latest round)
    interest_rate_3m     INDIR3TIB01STM (OECD via FRED, 3-month interbank rate)
    fuel_price           petrol at Delhi, Rs per litre (PPAC official prices, from December 2021;
                         earlier months are generated in generate_synthetic.py)
    retail_sales_index   no official monthly index in India: generated in generate_synthetic.py
    covid_stringency     Oxford COVID-19 stringency index via Our World in Data, daily averaged to
                         months; 0 from January 2023, when the tracker and the measures ended

US (single US brand): federal holidays and retail events from their rules; macro factors from FRED
(CPIAUCSL, UNRATE, UMCSENT, RSAFS 2021 = 100, IR3TIB01USM156N, GASREGW monthly average).
"""
from datetime import date, timedelta

import numpy as np
import pandas as pd

from common import INTERIM, ROOT, write

EXT = ROOT / "data" / "raw" / "external"
US_FRED = {"cpi_index": "CPIAUCSL", "unemployment_rate": "UNRATE", "consumer_confidence": "UMCSENT",
           "retail_sales_index": "RSAFS", "interest_rate_3m": "IR3TIB01USM156N", "fuel_price": "GASREGW"}
MACRO_COLS = ["cpi_index", "unemployment_rate", "consumer_confidence", "retail_sales_index",
              "interest_rate_3m", "fuel_price"]
COVID_CODE = {"US": "USA", "IN": "IND"}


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


def black_friday(year: int) -> date:
    return nth_weekday(year, 11, 3, 4) + timedelta(days=1)


def india_festivals(first: pd.Timestamp, last: pd.Timestamp) -> list:
    hol = pd.read_csv(EXT / "india_gazetted_holidays.csv", parse_dates=["date"])
    days = [(r.holiday, r.date.date(), "public_holiday") for r in hol.itertuples()]
    days += [("Black Friday", black_friday(y), "retail_event") for y in range(first.year, last.year + 1)]
    return days


def monthly_steps(points: pd.DataFrame, date_col: str, value_col: str, months: pd.DatetimeIndex) -> pd.Series:
    """Value in force in each month: the latest observation at or before the month (survey rounds, quarters)."""
    p = points[[date_col, value_col]].sort_values(date_col)
    return pd.merge_asof(pd.DataFrame({"month_start": months}), p, left_on="month_start",
                         right_on=date_col)[value_col]


def india_petrol(months: pd.DatetimeIndex) -> pd.Series:
    """Monthly average of the official Delhi petrol price where PPAC prices are known (from Dec 2021).

    Days between two official prices that changed in steps (22-31 Mar 2022, 4-5 Apr 2022) are
    interpolated; months before December 2021 are left empty for generate_synthetic.py.
    """
    pts = pd.read_csv(EXT / "ppac_petrol_delhi_official.csv", parse_dates=["effective_date"])
    days = pd.date_range(pts["effective_date"].min(), months.max() + pd.offsets.MonthEnd(0), freq="D")
    s = pd.Series(pts.set_index("effective_date")["petrol_rs_per_litre"]).reindex(days).ffill()
    s.loc["2022-03-22":"2022-03-31"] = np.nan                        # daily hikes towards 101.81 on 1 Apr
    s.loc["2022-04-04":"2022-04-05"] = np.nan                        # between 103.41 (3 Apr) and 105.41 (6 Apr)
    s = s.interpolate()
    m = s.groupby(s.index.to_period("M").to_timestamp()).mean().round(2)
    return m.reindex(months).reset_index(drop=True)


def india_macro(months: pd.DatetimeIndex) -> pd.DataFrame:
    cpi = fred("INDCPIALLMINMEI", "cpi_index")
    rate = fred("INDIR3TIB01STM", "interest_rate_3m")
    plfs = pd.read_csv(EXT / "plfs_urban_unemployment_quarterly.csv", parse_dates=["quarter_start"])
    csi = pd.read_csv(EXT / "rbi_consumer_confidence_csi.csv", parse_dates=["survey_month"])
    macro = pd.DataFrame({"month_start": months})
    macro = macro.merge(cpi, on="month_start", how="left").merge(rate, on="month_start", how="left")
    macro["unemployment_rate"] = monthly_steps(plfs, "quarter_start", "unemployment_rate", months)
    macro["consumer_confidence"] = monthly_steps(csi, "survey_month", "current_situation_index", months)
    macro["fuel_price"] = india_petrol(months)
    macro["retail_sales_index"] = np.nan                               # generated (Src S)
    macro["interest_rate_3m"] = macro["interest_rate_3m"].round(3)
    return macro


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
        elif z["country_code"] == "IN":
            days = india_festivals(first, last)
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
        if cc == "IN":
            months = pd.date_range(weeks["month_start"].min() - pd.DateOffset(months=2),
                                   weeks["month_start"].max(), freq="MS")
            m = india_macro(months)
        else:
            m = us_macro()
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
