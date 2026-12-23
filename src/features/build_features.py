"""Phase 4 feature engineering: weekly modelling dataset -> model-ready features.

Decisions come from the EDA (docs/eda/eda_findings.md):
  * a third yearly season wave (season_sin_3, season_cos_3): best validation MAPE in the screening test
  * events from dates (not week numbers; 2020 has a week 53): Black Friday week, Cyber Week,
    November build-up (the two weeks before Black Friday week), Diwali week, Christmas week
  * brand activity: share of days in the week that a brand joining or leaving had data
    (3ddd8315 joins in March 2021, 200b4005 stops in March 2024)
  * promotion type one-hot encoded ("none" is the baseline)
  * dropped: CPI, unemployment, consumer confidence, interest rate (move with the trend, VIF up to 74),
    avg_unit_value and the outlet split (computed from the week's own sales -> leakage),
    the general festival flag (mixes very different weeks), impressions (the model uses spend)
  * time split: first 170 weeks train, last 12 weeks holdout (MAPE test)
  * scaling fitted on the training weeks only: sales / train mean, spend / train max per channel,
    controls z-score; flags stay 0/1, trend 0-1, season terms already -1..1

Usage (after make dataset): make features
Output: data/processed/<dataset>/features/ (features.csv, train.csv, holdout.csv, scalers.json)
"""
import json
import sys
from datetime import date, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))
from common import BRAND, DATASETS, PROCESSED, RAW  # noqa: E402

OUT = PROCESSED / "features"
DOCS = Path(__file__).resolve().parents[2] / "docs" / "features"
HOLDOUT = 12
CHANNELS = ["google_shopping", "google_pmax", "meta_facebook", "meta_instagram", "google_search",
            "google_display_video", "tv", "outdoor", "sampling"]
CONTROLS = ["discount_rate", "distribution_pct", "stockout_days", "competitor_ad_spend", "covid_stringency"]
DROPPED = {"cpi": "moves with the trend (VIF)", "unemployment": "moves with the trend (VIF)",
           "confidence": "moves with the trend (VIF); holdout outside training range",
           "interest_rate": "moves with the trend (VIF)", "retail_sales": "synthetic, weak link; not needed",
           "fuel_price": "weak link to sales", "avg_unit_value": "computed from the week's own sales (leakage)",
           "festival_flag": "replaced by Diwali, Christmas and sale-week flags"}
PROMOS = ["percent_off", "bundle", "seasonal_sale", "free_shipping"]
STEP_BRANDS = ["3ddd8315", "200b4005"]


def black_friday(year: int) -> date:
    """Day after the 4th Thursday of November."""
    d = date(year, 11, 1)
    first_thu = d + timedelta(days=(3 - d.weekday()) % 7)
    return first_thu + timedelta(days=21 + 1)


def monday(d) -> pd.Timestamp:
    d = pd.Timestamp(d)
    return d - pd.Timedelta(days=d.weekday())


def event_flags(dates: pd.Series, festivals: pd.DataFrame, weeks: pd.DataFrame) -> pd.DataFrame:
    years = range(dates.min().year, dates.max().year + 1)
    bf = {monday(black_friday(y)) for y in years}
    out = pd.DataFrame(index=dates.index)
    out["black_friday_week"] = dates.isin(bf).astype(int)
    out["cyber_week"] = dates.isin({d + pd.Timedelta(weeks=1) for d in bf}).astype(int)
    out["nov_buildup"] = dates.isin({d - pd.Timedelta(weeks=k) for d in bf for k in (1, 2)}).astype(int)
    fw = festivals.merge(weeks[["week_id", "week_start_date"]], on="week_id")
    for name, col in [("Diwali", "diwali_week"), ("Christmas Day", "christmas_week")]:
        out[col] = dates.isin(set(fw.loc[fw["festival_name"] == name, "week_start_date"])).astype(int)
    return out


def brand_activity(dates: pd.Series) -> pd.DataFrame:
    """Share of days (0-1) in each week with data for the brands that join or leave."""
    raw = pd.read_csv(RAW, usecols=["ORGANISATION_ID", "TERRITORY_NAME", "DATE_DAY"])
    raw["b"] = raw["ORGANISATION_ID"].astype(str).str[:8]
    raw = raw[raw["b"].isin(STEP_BRANDS) & (raw["TERRITORY_NAME"] == "All Territories")]
    raw["week"] = pd.to_datetime(raw["DATE_DAY"]).map(monday)
    days = raw.groupby(["b", "week"])["DATE_DAY"].nunique().unstack(0).reindex(dates.values).fillna(0) / 7
    return pd.DataFrame({f"brand_{b}_active": days[b].clip(0, 1).round(4).to_numpy() for b in STEP_BRANDS},
                        index=dates.index)


def build() -> pd.DataFrame:
    m = pd.read_csv(PROCESSED / "weekly_modelling_dataset.csv")
    weeks = pd.read_csv(PROCESSED / "tables" / "dim_week.csv", parse_dates=["week_start_date"])
    festivals = pd.read_csv(PROCESSED / "tables" / "dim_festival.csv")
    price = pd.read_csv(PROCESSED / "tables" / "fact_price_promotion.csv")
    m = m.merge(weeks[["week_id", "week_start_date", "week_of_year"]], on="week_id").sort_values("week_id").reset_index(drop=True)
    n = len(m)

    f = pd.DataFrame({"week_id": m["week_id"], "week_start_date": m["week_start_date"].dt.strftime("%Y-%m-%d"),
                      "split": ["train"] * (n - HOLDOUT) + ["holdout"] * HOLDOUT, "net_sales": m["net_sales"]})
    for c in CHANNELS:
        f[f"spend_{c}"] = m[f"spend_{c}"]
    f["trend"] = (np.arange(n) / (n - 1)).round(6)
    for c in ["season_sin_1", "season_cos_1", "season_sin_2", "season_cos_2"]:
        f[c] = m[c]
    angle = 2 * np.pi * 3 * m["week_of_year"] / 52.1775          # third yearly wave (sharper season shape)
    f["season_sin_3"], f["season_cos_3"] = np.sin(angle).round(6), np.cos(angle).round(6)
    f = pd.concat([f, event_flags(m["week_start_date"], festivals, weeks)], axis=1)
    f = pd.concat([f, brand_activity(m["week_start_date"])], axis=1)
    promo = price.set_index("week_id").reindex(m["week_id"])["promo_type"].to_numpy()
    for p in PROMOS:
        f[f"promo_{p}"] = (promo == p).astype(int)
    for c in CONTROLS:
        f[c] = m[c]
    return f


def scale(f: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """Fit on the training weeks only, apply to all weeks."""
    train = f[f["split"] == "train"]
    sc = {"fitted_on": f"train weeks ({len(train)}): {train['week_start_date'].iloc[0]} to {train['week_start_date'].iloc[-1]}",
          "target_mean": float(train["net_sales"].mean()),
          "spend_max": {c: float(train[f"spend_{c}"].max()) for c in CHANNELS},
          "control_mean": {c: float(train[c].mean()) for c in CONTROLS},
          "control_sd": {c: float(train[c].std()) for c in CONTROLS}}
    out = f.copy()
    out["y_scaled"] = (f["net_sales"] / sc["target_mean"]).round(6)
    for c in CHANNELS:
        mx = sc["spend_max"][c]
        out[f"x_{c}"] = (f[f"spend_{c}"] / mx).round(6) if mx > 0 else 0.0
    for c in CONTROLS:
        sd = sc["control_sd"][c]
        out[f"z_{c}"] = ((f[c] - sc["control_mean"][c]) / sd).round(6) if sd > 0 else 0.0
    return out, sc


# Feature dictionary: column -> (group, role, scaling, reason)
#   role: target | model (selected by the screening test) | use-case control (kept with weak priors) |
#         raw (unscaled copy) | reference (kept in the file, not a model input) | id
MEDIA_ROLE = "model"
DICTIONARY = (
    [("week_id", "id", "id", "-", "Week key (ISO year × 100 + week)"),
     ("week_start_date", "id", "id", "-", "Monday of the week"),
     ("split", "id", "id", "-", "train (first 170 weeks) or holdout (last 12 weeks, MAPE test)"),
     ("net_sales", "target", "raw", "-", "Weekly net sales, INR"),
     ("y_scaled", "target", "target", "÷ train mean", "Net sales ÷ training-week mean (model target)")]
    + [(f"spend_{c}", "media", "raw", "-", "Weekly spend, INR") for c in CHANNELS]
    + [(f"x_{c}", "media", MEDIA_ROLE if c not in ("tv", "outdoor", "sampling") else "use-case control",
        "÷ train max", "Spend ÷ training-week maximum (0–1 in training); adstock and saturation applied in the model")
       for c in CHANNELS]
    + [("trend", "calendar", "model", "0–1", "Week number ÷ 181: growth not explained by ads")]
    + [(f"season_{f}_{k}", "calendar", "model", "none (−1 to 1)", f"Yearly season wave {k} (sine/cosine of week of year)")
       for k in (1, 2, 3) for f in ("sin", "cos")]
    + [("black_friday_week", "event", "model", "0/1", "Week containing Black Friday (≈ 2.7× normal sales)"),
       ("cyber_week", "event", "model", "0/1", "Week after Black Friday week (≈ 1.5×)"),
       ("nov_buildup", "event", "model", "0/1", "Two weeks before Black Friday week (≈ 1.2×)"),
       ("diwali_week", "event", "model", "0/1", "Diwali week (+11%)"),
       ("christmas_week", "event", "reference", "0/1", "Christmas week; worsened the validation MAPE"),
       ("brand_3ddd8315_active", "brand", "reference", "share of days 0–1", "Brand joining in March 2021; worsened the validation MAPE"),
       ("brand_200b4005_active", "brand", "reference", "share of days 0–1",
        "Brand stopping in March 2024 (0.9% of sales); constant in training, so it cannot be learnt")]
    + [(f"promo_{p}", "promotion", "model", "0/1 (one-hot; baseline none)", f"Promotion type {p}") for p in PROMOS]
    + [(c, "control", "raw", "-", "Raw control value") for c in CONTROLS]
    + [("z_discount_rate", "price", "model", "z-score (train)", "Discount ÷ gross sales: price driver"),
       ("z_distribution_pct", "control", "use-case control", "z-score (train)", "Weighted distribution % (synthetic)"),
       ("z_stockout_days", "control", "use-case control", "z-score (train)", "Stock-out days (synthetic)"),
       ("z_competitor_ad_spend", "control", "use-case control", "z-score (train)", "Competitor ad spend (synthetic)"),
       ("z_covid_stringency", "control", "reference", "z-score (train)", "COVID stringency; 0 from 2023; worsened the validation MAPE")]
)


def dictionary() -> pd.DataFrame:
    return pd.DataFrame(DICTIONARY, columns=["column", "group", "role", "scaling", "description"])


def main() -> None:
    f, sc = scale(build())
    d = dictionary()
    missing = set(f.columns) ^ set(d["column"])
    if missing:
        raise SystemExit(f"feature dictionary does not match the columns: {sorted(missing)}")
    f = f[d["column"].tolist()]                       # file columns in dictionary order
    sc["dataset"], sc["holdout_weeks"] = BRAND, HOLDOUT
    sc["dropped"] = DROPPED
    OUT.mkdir(parents=True, exist_ok=True)
    DOCS.mkdir(parents=True, exist_ok=True)
    f.to_csv(OUT / "features.csv", index=False)
    f[f["split"] == "train"].to_csv(OUT / "train.csv", index=False)
    f[f["split"] == "holdout"].to_csv(OUT / "holdout.csv", index=False)
    (OUT / "scalers.json").write_text(json.dumps(sc, indent=2))
    d.to_csv(DOCS / "feature_dictionary.csv", index=False)
    print(f"features: {f.shape[0]} weeks × {f.shape[1]} columns "
          f"(train {int((f['split'] == 'train').sum())}, holdout {int((f['split'] == 'holdout').sum())})")
    print(f"written {OUT}")


if __name__ == "__main__":
    main()
