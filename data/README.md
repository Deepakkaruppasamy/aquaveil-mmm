# Data

Raw data is **not committed** to Git. Download it with:

```bash
bash scripts/download_data.sh
```

| Folder | Contents |
|---|---|
| `raw/` | Files exactly as downloaded (read-only) |
| `interim/` | Real ER tables built from Conjura |
| `synthetic/` | Generated stand-ins for data Conjura does not have (source code S) |
| `processed/` | Final ER tables (`tables/`) and `weekly_modelling_dataset.csv` |

## Main dataset

**Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands**, by Anthony Anderson (Conjura), Figshare, version 3, published 3 June 2024. Licence: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
<https://doi.org/10.6084/m9.figshare.25314841>

| File | Size | Link |
|---|---|---|
| `conjura_mmm_data.csv` | 36.7 MB | <https://ndownloader.figshare.com/files/46779652> |
| `conjura_mmm_data_dictionary.xlsx` | 19 KB | <https://ndownloader.figshare.com/files/44743624> |

## Building the dataset

```bash
make dataset                      # main brand df208255
make dataset DATA_BRAND=f7e5ba    # two-zone example (UK + US)
make check-data [DATA_BRAND=...]  # keys, totals and ranges -> docs/data/data_quality_report_<brand>.md
make lift                         # Meta lift evidence -> data/processed/lift_evidence.csv
```

Output folders: `data/interim/<brand>/`, `data/synthetic/<brand>/`, `data/processed/<brand>/`.

| Brand | Role | Zones | Weeks | Currency |
|---|---|---|---|---|
| `df208255` (Face & Body Care) | Main model and spend planner | US | 182 (23 Nov 2020 – 19 May 2024) | USD |
| `f7e5ba` (Home & Interior Decor) | Source of the Meta lift evidence; shows the same code building real zones | UK, US | UK 154 (14 Jun 2021 – 26 May 2024), US 100 (4 Jul 2022 – 2 Jun 2024) | GBP, USD |

For a brand with real zones, Conjura's "All Territories" series is their total and is left out, so nothing is counted twice. Each zone keeps its own currency and units; the model compares values within a zone.

| ER entity | File | Source |
|---|---|---|
| DIM_ZONE, DIM_WEEK, DIM_CHANNEL | `dim_zone.csv`, `dim_week.csv`, `dim_channel.csv` | Conjura (channels: 9 online from Conjura, 3 offline from the use case) |
| FACT_WEEKLY_SALES | `fact_weekly_sales.csv` | Conjura |
| FACT_MEDIA | `fact_media.csv` | Conjura for online channels; synthetic for TV, OUTDOOR, SAMPLING |
| FACT_PRICE_PROMOTION | `fact_price_promotion.csv` | Conjura; synthetic `list_price` and `promo_type` |
| FACT_DISTRIBUTION, FACT_COMPETITOR | `fact_distribution.csv`, `fact_competitor.csv` | Synthetic |
| DIM_FESTIVAL | `dim_festival.csv` | US: federal holidays and retail events, calculated from their rules. UK: official gov.uk bank holidays (including the 2022 Jubilee, the 2022 State Funeral and the 2023 coronation) plus retail events |
| FACT_MACRO_MONTHLY | `fact_macro_monthly.csv` | US and UK monthly series from FRED (`data/raw/external/fred_*.csv`), UK petrol prices from gov.uk, COVID stringency from Our World in Data; sources per country in `src/data/build_external.py` |
| WEEKLY_MODELLING_DATASET | `weekly_modelling_dataset.csv` | Join of the tables above; spend and impressions per `model_group` |
| (supporting, not an ER entity) | `lift_evidence.csv` | Meta lift measured on brand f7e5ba, for the ROI check |

Synthetic data never changes real sales; how it is generated: [docs/data/synthetic_data_assumptions.md](../docs/data/synthetic_data_assumptions.md).

## Public macro data

`python scripts/download_external.py` saves the US and UK FRED series, the COVID stringency file and the UK bank holidays into `data/raw/external/` (UK petrol prices: see the note it prints). Sources are listed in `src/data/build_external.py`. UK consumer confidence is a survey net balance, so it is often below 0.

## Modelling dataset columns

One row per zone and week, matching WEEKLY_MODELLING_DATASET in the ER diagram. The week's date is in `dim_week` (join on `week_id`), so it is not stored twice. The ER row "trend, seasonality" is stored as `trend` (week number, same calendar for every zone) and four season columns: `season_sin_1`, `season_cos_1`, `season_sin_2`, `season_cos_2` = sine and cosine of `week_of_year`, two harmonics (one main yearly peak plus a smaller second one).

## Channel groups for the model

`dim_channel.model_group` merges channels that cannot be estimated on their own:

| model_group | Channels | Why |
|---|---|---|
| google_search | GOOGLE_PAID_SEARCH | – |
| google_shopping_pmax | GOOGLE_SHOPPING, GOOGLE_PMAX | Google moved Smart Shopping campaigns into Performance Max in 2022: shopping spend stops as PMAX starts |
| google_display_video | GOOGLE_DISPLAY, GOOGLE_VIDEO | Spend in only 15 and 53 of 182 weeks |
| meta_facebook | META_FACEBOOK, META_OTHER | META_OTHER is about 0% of spend |
| meta_instagram | META_INSTAGRAM | – |
| tv, outdoor, sampling | Offline (synthetic) | – |

## Lift evidence

`make lift` measures a real Meta effect for the ROI check. Brand f7e5ba's US Meta spend went from about USD 100 a week (16 Jan – 12 Feb 2023) to about USD 3,100 a week (13 Feb – 26 Mar 2023) while the UK stayed steady. With the UK as control: **iROAS 1.86** (each extra dollar of Meta spend brought USD 1.86 of net sales), **90% range −1.28 to 4.99** from 37 placebo windows. The earlier "pause" (three weeks at 0) is not usable on its own: spend before it was only USD 40–270 a week.

## Known limits

- One zone (US) in the main brand: no multi-zone brand meets MAPE ≤ 10% reliably ([brand and zone choice](../docs/data/brand_and_zone_choice.md)). The design and code support more zones; `make dataset DATA_BRAND=f7e5ba` builds real UK and US tables.
- Price and product mix: `avg_selling_price` moved almost entirely with the product mix (correlation 0.97 with the average item value). It is split into `discount_rate` (price and promotion driver, a percentage that does not depend on which products sell) and `avg_unit_value` (gross_sales ÷ units, a product-mix control); the modelling dataset uses these two. Shelf-price changes inside `avg_unit_value` cannot be separated from mix without product-level data.
- Online channels grew together over time (e.g. PMAX vs trend 0.90); the model needs priors and the lift evidence to separate them.
