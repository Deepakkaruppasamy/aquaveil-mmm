# Data

The raw and processed files of the final dataset (`aquaveil_india`, about 37 MB) are in Git, so a clone is ready to use. To download the raw Conjura file again from its source: `bash scripts/download_data.sh`.

**Real or generated:** `raw/` holds real public data. `synthetic/` is generated and is not real market data; `processed/` combines both (see the source of each table below).

**Attribution:** the Conjura data is by Anthony Anderson (CC BY 4.0). `raw/conjura_mmm_data.csv` is unchanged; `interim/` and `processed/` are adapted from it: 15 brands selected, summed by week and converted to INR. The files in `raw/external/` come from FRED (exchange rates; OECD price index and interest rate for India), the Oxford COVID-19 Government Response Tracker, and official Indian releases (DoPT, PLFS, RBI, PPAC); each source keeps its own terms.

| Folder | Contents |
|---|---|
| `raw/` | Files exactly as downloaded (read-only) |
| `interim/` | Real ER tables built from Conjura |
| `synthetic/` | Generated stand-ins for data Conjura does not have (source code S) |
| `processed/` | Final ER tables (`tables/`), `weekly_modelling_dataset.csv` and the Phase 4 features (`features/`: features.csv, train.csv, holdout.csv, scalers.json; `make features`) |

## Main dataset

**Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands**, by Anthony Anderson (Conjura), Figshare, version 3, published 3 June 2024. Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
<https://doi.org/10.6084/m9.figshare.25314841>

| File | Size | Link |
|---|---|---|
| `conjura_mmm_data.csv` | 36.7 MB | <https://ndownloader.figshare.com/files/46779652> |
| `conjura_mmm_data_dictionary.xlsx` | 19 KB | <https://ndownloader.figshare.com/files/44743624> |

## Building the dataset

```bash
python scripts/download_external.py   # FRED exchange rates and Indian series, COVID index
python scripts/india_reference_data.py # Indian holidays, PLFS, RBI, PPAC tables (official releases)
make dataset                      # dataset aquaveil_india (15 brands, zone India, INR)
make check-data                   # 135 data-quality checks -> docs/data/data_quality_report_aquaveil_india.md
make lift                         # Meta lift evidence -> data/processed/lift_evidence.csv
```

Output folders: `data/interim/aquaveil_india/`, `data/synthetic/aquaveil_india/`, `data/processed/aquaveil_india/`.

| Dataset | Brands | Zone | Weeks | Currency |
|---|---|---|---|---|
| `aquaveil_india` | 15 Conjura brands, each as its brand-total series ("All Territories") | India | 182 (23 Nov 2020 – 19 May 2024) | INR |

Each brand's USD or GBP values are converted at one fixed rate (₹78.71 per $, ₹100.94 per £: averages of the monthly FRED rates over the period) and the brands are summed day by day. Online ad spend is ₹80 crore a year, as in the use case. Why this dataset: [brand and zone choice](../docs/data/brand_and_zone_choice.md).

| ER entity | File | Source |
|---|---|---|
| DIM_ZONE, DIM_WEEK, DIM_CHANNEL | `dim_zone.csv`, `dim_week.csv`, `dim_channel.csv` | Zone India (INR); weeks from Conjura dates; channels: 9 online from Conjura, 3 offline from the use case |
| FACT_WEEKLY_SALES | `fact_weekly_sales.csv` | Conjura, 15 brands summed, in INR |
| FACT_MEDIA | `fact_media.csv` | Conjura for online channels; synthetic for TV, OUTDOOR, SAMPLING |
| FACT_PRICE_PROMOTION | `fact_price_promotion.csv` | Conjura; synthetic `list_price` and `promo_type` |
| FACT_DISTRIBUTION, FACT_COMPETITOR | `fact_distribution.csv`, `fact_competitor.csv` | Synthetic |
| DIM_OUTLET | `dim_outlet.csv` | Use case: KIRANA, SUPERMARKET, QUICK_COMMERCE |
| FACT_OUTLET_SALES | `fact_outlet_sales.csv` | Synthetic split of the real weekly net sales by outlet type (adds up to `fact_weekly_sales`) |
| DIM_FESTIVAL | `dim_festival.csv` | Government of India gazetted holidays (DoPT lists) |
| FACT_MACRO_MONTHLY | `fact_macro_monthly.csv` | India: OECD CPI and 3-month rate (FRED), PLFS unemployment, RBI consumer confidence, PPAC petrol (from Dec 2021), Oxford COVID index; retail sales and earlier petrol generated (`macro_synthetic.csv`); sources in `src/data/build_external.py` |
| WEEKLY_MODELLING_DATASET | `weekly_modelling_dataset.csv` | Join of the tables above; spend and impressions per `model_group` |
| (supporting, not an ER entity) | `lift_evidence.csv` | Meta lift measured on brand f7e5ba, for the ROI check |

The season of sales and online ads is adjusted to India (peak in Diwali week instead of Black Friday, with festive offers): [docs/data/indian_season.md](../docs/data/indian_season.md); the original weekly values are in `processed/aquaveil_india/season_adjustment.csv`. How synthetic data is generated: [docs/data/synthetic_data_assumptions.md](../docs/data/synthetic_data_assumptions.md).

## Public data

`python scripts/download_external.py` saves the FRED exchange rates, India CPI and 3-month rate, and India's COVID stringency index into `data/raw/external/`. `python scripts/india_reference_data.py` writes the tables compiled from official Indian releases (gazetted holidays, PLFS unemployment, RBI consumer confidence, PPAC petrol prices), with the source on every row.

## Modelling dataset columns

One row per zone and week, matching WEEKLY_MODELLING_DATASET in the ER diagram. The week's date is in `dim_week` (join on `week_id`), so it is not stored twice. The ER row "trend, seasonality" is stored as `trend` (week number, same calendar for every zone) and four season columns: `season_sin_1`, `season_cos_1`, `season_sin_2`, `season_cos_2` = sine and cosine of `week_of_year`, two harmonics (one main yearly peak plus a smaller second one).

## Channel groups for the model

`dim_channel.model_group` merges channels that cannot be estimated on their own:

| model_group | Channels | Why |
|---|---|---|
| google_search | GOOGLE_PAID_SEARCH | – |
| google_shopping | GOOGLE_SHOPPING | Runs in all 182 weeks |
| google_pmax | GOOGLE_PMAX | A **campaign type** that runs across many channels, not a channel, so it is its own input. Runs from April 2022 (109 weeks); 11 of the 15 brands moved most of their shopping spend to it, 4 kept Shopping |
| google_display_video | GOOGLE_DISPLAY, GOOGLE_VIDEO | Under 1% of spend each |
| meta_facebook | META_FACEBOOK, META_OTHER | META_OTHER is about 0% of spend |
| meta_instagram | META_INSTAGRAM | – |
| tv, outdoor, sampling | Offline (synthetic) | – |

## Lift evidence

`make lift` measures a real Meta effect for the ROI check. Brand f7e5ba's US Meta spend went from about USD 100 a week (16 Jan – 12 Feb 2023) to about USD 3,100 a week (13 Feb – 26 Mar 2023) while the UK stayed steady. With the UK as control: **iROAS 1.86** (each extra dollar of Meta spend brought USD 1.86 of net sales), **90% range −1.28 to 4.99** from 37 placebo windows. The earlier "pause" (three weeks at 0) is not usable on its own: spend before it was only USD 40–270 a week.

## Data validation

`make check-data` (`src/data/validate_data.py`) runs **135 checks in 11 data-quality dimensions** and writes the [quality report](../docs/data/data_quality_report_aquaveil_india.md). A **Fail** check stops the build (exit code 1); a **Warning** is only flagged and explained in the report.

| Dimension | What it checks | Checks |
|---|---|---|
| Completeness | No empty cells; 182 continuous weeks; every channel, competitor and outlet has every week | 21 |
| Uniqueness | Primary keys, one row per grain, unique names and dates | 25 |
| Validity | Monday dates, ISO week ids, allowed category values, ranges (%, ₹, rates) | 20 |
| Schema conformity | Tables, columns, order, types and sizes match the ER and data dictionary | 5 |
| Referential integrity | Each of the 19 foreign keys | 19 |
| Accuracy | Totals equal the raw Conjura data in rupees; exchange rates equal the FRED averages; all 15 brands found | 8 |
| Consistency | Price and discount formulas, net ≤ gross, units ≥ orders, spend ⇔ impressions, outlet split, modelling file = tables | 18 |
| Timeliness and coverage | Planned period, at least 2 years plus a 12-week holdout, macro months, festivals, Diwali every year | 7 |
| Synthetic data | Unrelated to sales, trend, festivals and season; offline bursts; outlet shares in range | 3 |
| Privacy | No personal columns or values; weekly totals only | 3 |
| Outliers and anomalies | Sales and spend peaks, big weekly jumps, idle channels, brands joining or leaving (warnings) | 5 |

Result: **132 passed, 5 warnings, 0 failed.** The warnings are expected (offline ads with festival campaigns, the peak in Diwali week and single sale weeks, campaign bursts, TikTok without spend, two brands joining or leaving) and are explained in the report. The report also has a data profile of the modelling dataset and MD5 checksums of every file (a clean rebuild gives the same checksums).

## Known limits

- The sales are presented as Aquaveil's home-care sales (detergents, dishwash, surface cleaners); the numbers come from 15 Conjura brands in other categories.
- Sales by outlet type are a generated split of the real total; the model uses total sales.
- One zone (India) built from 15 brands of different products and countries; ROI per channel is an average across them. Indian festivals and macro factors did not shape these sales. The design supports more zones: they only add rows.
- Price and product mix: `avg_selling_price` moved almost entirely with the product mix (correlation 0.99 with the average item value). It is split into `discount_rate` (price and promotion driver, a percentage that does not depend on which products sell) and `avg_unit_value` (gross_sales ÷ units, a product-mix control); the modelling dataset uses these two. Shelf-price changes inside `avg_unit_value` cannot be separated from mix without product-level data.
- Online channels grew together over time (e.g. PMAX vs trend 0.88); the model needs priors and the lift evidence to separate them.
