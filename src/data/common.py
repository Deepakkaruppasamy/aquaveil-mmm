"""Shared settings and helpers for building the Aquaveil MMM tables.

The tables follow the simple ER diagram (docs/schema/er_diagram_simple.png):
one CSV per entity, keyed by zone_id, week_id and channel_id.

Dataset `aquaveil_india` (default): 15 Conjura brands combined into one zone, India.
Each brand's own brand-total series ("All Territories", in USD or GBP) is converted to
rupees at one fixed rate per currency (the average of the monthly FRED exchange rates
over the dataset's months) and the brands are summed day by day. One fixed rate changes
only the unit, not the weekly pattern.
"""
import os
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "conjura_mmm_data.csv"
EXTERNAL = ROOT / "data" / "raw" / "external"

# Combined datasets: Conjura brands summed into one zone, converted to one currency.
# The 13 brands with daily data for the whole period plus 200b4005 (data until March 2024) and
# 3ddd8315 (data from March 2021), which bring average online ad spend to Rs 80 crore a year (docs/data/brand_and_zone_choice.md).
DATASETS = {
    "aquaveil_india": {
        "brands": ["09113a73", "098228bb", "2b15eedf", "7059e30b", "70f3b9fb", "72a86a20", "75d7dc60",
                   "76d1d35d", "882ce7e2", "aec6d5de", "ba773ebd", "bfb6f6a3", "df208255", "200b4005", "3ddd8315"],
        "zone": "India", "country_code": "IN", "currency": "INR",
        "start": "2020-11-23", "end": "2024-05-19",
    },
}

# Dataset to build: a name in DATASETS, or one Conjura brand (ORGANISATION_ID prefix).
BRAND = os.environ.get("DATA_BRAND", "aquaveil_india")
INTERIM = ROOT / "data" / "interim" / BRAND        # real tables built from Conjura
SYNTHETIC = ROOT / "data" / "synthetic" / BRAND    # generated stand-ins for missing data
PROCESSED = ROOT / "data" / "processed" / BRAND    # final ER tables and the modelling dataset
LIFT = ROOT / "data" / "processed" / "lift_evidence.csv"
SEED = 20261212      # fixed seed: the synthetic data is the same on every run

# Conjura channel prefix -> (media_type, channel_group)
ONLINE_CHANNELS = {
    "GOOGLE_PAID_SEARCH": ("Online", "search"),
    "GOOGLE_SHOPPING": ("Online", "shopping"),
    "GOOGLE_PMAX": ("Online", "cross_network"),
    "GOOGLE_DISPLAY": ("Online", "display"),
    "GOOGLE_VIDEO": ("Online", "video"),
    "META_FACEBOOK": ("Online", "social"),
    "META_INSTAGRAM": ("Online", "social"),
    "META_OTHER": ("Online", "social"),
    "TIKTOK": ("Online", "social"),
}
OFFLINE_CHANNELS = {
    "TV": ("Offline", "tv"),
    "OUTDOOR": ("Offline", "outdoor"),
    "SAMPLING": ("Offline", "sampling"),
}

# Outlet types of the use case (Aquaveil sells through kirana stores, supermarkets and
# quick-commerce apps) -> trade channel. Conjura has no sales by outlet: the split is synthetic.
OUTLETS = {
    "KIRANA": "General trade",
    "SUPERMARKET": "Modern trade",
    "QUICK_COMMERCE": "E-commerce",
}

# Media inputs of the model. PMAX (Performance Max) is a campaign type that runs across many channels, not a channel;
# it has its own spend, so it is a separate input next to Shopping. Display and video are too sparse on their own,
# and META_OTHER is about 0% of spend.
MODEL_GROUP = {
    "GOOGLE_PAID_SEARCH": "google_search", "GOOGLE_SHOPPING": "google_shopping",
    "GOOGLE_PMAX": "google_pmax", "GOOGLE_DISPLAY": "google_display_video",
    "GOOGLE_VIDEO": "google_display_video", "META_FACEBOOK": "meta_facebook", "META_OTHER": "meta_facebook",
    "META_INSTAGRAM": "meta_instagram", "TIKTOK": "tiktok", "TV": "tv", "OUTDOOR": "outdoor",
    "SAMPLING": "sampling",
}

COUNTRY_CODES = {"India": "IN", "US": "US", "UK": "GB", "Australia": "AU", "Canada": "CA", "Germany": "DE",
                 "France": "FR", "Spain": "ES", "Italy": "IT", "Ireland": "IE"}


def week_start(dates: pd.Series) -> pd.Series:
    """Monday of the week each date falls in."""
    return (dates - pd.to_timedelta(dates.dt.weekday, unit="D")).dt.normalize()


def week_id(monday: pd.Series) -> pd.Series:
    """ISO year and week as one number, e.g. 2024-03-11 -> 202411."""
    iso = monday.dt.isocalendar()
    return (iso["year"].astype(int) * 100 + iso["week"].astype(int)).astype(int)


def write(df: pd.DataFrame, folder: Path, name: str) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{name}.csv"
    df.to_csv(path, index=False)
    return path


MONEY = ["ALL_PURCHASES_ORIGINAL_PRICE", "ALL_PURCHASES_GROSS_DISCOUNT"]


def inr_rates(start: str, end: str) -> dict:
    """Rupees per unit of each currency: average of the monthly FRED rates over the period."""
    inr_usd = pd.read_csv(EXTERNAL / "fred_DEXINUS.csv", parse_dates=["observation_date"])
    usd_gbp = pd.read_csv(EXTERNAL / "fred_DEXUSUK.csv", parse_dates=["observation_date"])
    fx = inr_usd.merge(usd_gbp, on="observation_date")
    months = fx["observation_date"].between(pd.Timestamp(start).to_period("M").to_timestamp(), pd.Timestamp(end))
    fx = fx[months]
    return {"INR": 1.0, "USD": float(fx["DEXINUS"].mean()), "GBP": float((fx["DEXINUS"] * fx["DEXUSUK"]).mean())}


def load_days(name: str = BRAND) -> pd.DataFrame:
    """Daily Conjura rows for the dataset, with zone_name, CURRENCY_CODE and week_start_date.

    A combined dataset is one daily series: each brand's brand-total series converted to the
    dataset currency at a fixed rate, then summed over brands. A single brand keeps its own
    zones (or its primary territory when it has only a brand-total series).
    """
    df = pd.read_csv(RAW)
    df["DATE_DAY"] = pd.to_datetime(df["DATE_DAY"])
    if name in DATASETS:
        cfg = DATASETS[name]
        df = df[df["ORGANISATION_ID"].astype(str).str[:8].isin(cfg["brands"])
                & (df["TERRITORY_NAME"] == "All Territories")
                & df["DATE_DAY"].between(cfg["start"], cfg["end"])].copy()
        rate = df["CURRENCY_CODE"].map(inr_rates(cfg["start"], cfg["end"]))
        if rate.isna().any():
            raise SystemExit(f"no exchange rate for {sorted(df.loc[rate.isna(), 'CURRENCY_CODE'].unique())}")
        spend = [c for c in df.columns if c.endswith("_SPEND")]
        df[MONEY + spend] = df[MONEY + spend].mul(rate, axis=0)
        numeric = [c for c in df.columns if c.startswith("ALL_PURCHASES") or c.endswith(("_SPEND", "_IMPRESSIONS", "_CLICKS"))]
        df = df.groupby("DATE_DAY")[numeric].sum(min_count=1).reset_index()
        df["zone_name"], df["CURRENCY_CODE"] = cfg["zone"], cfg["currency"]
    else:
        df = df[df["ORGANISATION_ID"].astype(str).str.startswith(name)].copy()
        if df.empty:
            raise SystemExit(f"No rows for brand {name}")
        if (df["TERRITORY_NAME"] != "All Territories").any():
            # brand with real zones: "All Territories" is their total, so it is left out
            df = df[df["TERRITORY_NAME"] != "All Territories"].copy()
        # a brand with only a brand-total series: the real market is the primary territory
        df["zone_name"] = df["TERRITORY_NAME"].where(df["TERRITORY_NAME"] != "All Territories",
                                                     df["ORGANISATION_PRIMARY_TERRITORY_NAME"])
    df["week_start_date"] = week_start(df["DATE_DAY"])
    return df
