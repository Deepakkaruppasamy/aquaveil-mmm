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
make dataset     # real tables, synthetic tables, final tables and the modelling dataset
make check-data  # keys, totals and ranges -> docs/data/data_quality_report.md
```

Brand: `df208255` (Face & Body Care, US), 182 full weeks from 23 November 2020 to 19 May 2024.

| ER entity | File | Source |
|---|---|---|
| DIM_ZONE, DIM_WEEK, DIM_CHANNEL | `dim_zone.csv`, `dim_week.csv`, `dim_channel.csv` | Conjura (channels: 9 online from Conjura, 3 offline from the use case) |
| FACT_WEEKLY_SALES | `fact_weekly_sales.csv` | Conjura |
| FACT_MEDIA | `fact_media.csv` | Conjura for online channels; synthetic for TV, OUTDOOR, SAMPLING |
| FACT_PRICE_PROMOTION | `fact_price_promotion.csv` | Conjura; synthetic `list_price` and `promo_type` |
| FACT_DISTRIBUTION, FACT_COMPETITOR | `fact_distribution.csv`, `fact_competitor.csv` | Synthetic |
| DIM_FESTIVAL | `dim_festival.csv` | US federal holidays and retail events, calculated from their rules |
| FACT_MACRO_MONTHLY | `fact_macro_monthly.csv` | FRED monthly series (`data/raw/external/fred_*.csv`); COVID stringency from Our World in Data (`covid-stringency-index.csv`) |
| WEEKLY_MODELLING_DATASET | `weekly_modelling_dataset.csv` | Join of the tables above |

Synthetic data never changes real sales; how it is generated: [docs/data/synthetic_data_assumptions.md](../docs/data/synthetic_data_assumptions.md).

## Public macro data

`python scripts/download_external.py` saves the six FRED series and the COVID stringency file into `data/raw/external/`. `make dataset` then rebuilds everything. Sources are listed in `src/data/build_external.py`.
