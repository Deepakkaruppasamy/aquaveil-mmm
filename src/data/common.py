"""Shared settings and helpers for building the Aquaveil MMM tables.

The tables follow the simple ER diagram (docs/schema/er_diagram_simple.png):
one CSV per entity, keyed by zone_id, week_id and channel_id.
"""
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RAW = ROOT / "data" / "raw" / "conjura_mmm_data.csv"
INTERIM = ROOT / "data" / "interim"        # real tables built from Conjura
SYNTHETIC = ROOT / "data" / "synthetic"    # generated stand-ins for missing data
PROCESSED = ROOT / "data" / "processed"    # final ER tables and the modelling dataset

BRAND = "df208255"   # Face & Body Care, US (Conjura ORGANISATION_ID prefix)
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

COUNTRY_CODES = {"US": "US", "UK": "GB", "Australia": "AU", "Canada": "CA", "Germany": "DE",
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
