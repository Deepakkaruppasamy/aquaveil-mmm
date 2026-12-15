# Schema and data design: Aquaveil MMM

**Objective 1 · final design, 15 December 2026**

> *"Document the weekly modelling dataset and its sources: sales by zone, media spend and impressions, price and promotions, distribution, competitor activity, festival calendar and macro factors. Cover granularity, relationships and lags, draw an ER diagram, and flag commercially sensitive fields."*

![Final ER diagram](er_diagram_simple.png)

| File | What it is |
|---|---|
| [er_diagram_simple.png](er_diagram_simple.png) / [.svg](er_diagram_simple.svg) / [.drawio](er_diagram_simple.drawio) | Final ER diagram ([hosted](https://viewer.diagrams.net/?tags=%7B%7D&lightbox=1&viewer-ui=modern&highlight=0000ff&edit=_blank&layers=1&nav=1&title=Aquaveil_ER_Diagram_Simple.drawio&dark=auto#Uhttps%3A%2F%2Fdrive.google.com%2Fuc%3Fid%3D1CyTXwDiaYcBFxoPfPYKE0Szfb5mrGTss%26export%3Ddownload)) |
| [data_dictionary.csv](data_dictionary.csv) | All 104 columns of the built tables: entity, rows, key, type, source, unit, sensitivity, description |
| [schema.sql](schema.sql) | Table definitions with primary and foreign keys (SQLite / PostgreSQL) |
| [er_change_log.md](er_change_log.md) | Every change from the first schema to this design |
| `src/schema/er_simple.py` | Single source of the diagram (`make er-simple`); `validate_simple_er.py` checks its keys (`make validate-er`); `data_dictionary.py` writes the dictionary and SQL (`make dictionary`) |

## 1. Granularity

| Item | Decision | Why |
|---|---|---|
| Grain | **Zone × week**; media zone × week × channel; competitors zone × week × competitor; macro zone × month | The use case asks for weekly sales by zone |
| Week | Monday start; `week_id` = ISO year and week of the Monday (YYYYWW) | Unambiguous across years |
| Daily → weekly | Sum of the 7 days | Sales, spend and impressions add up |
| Partial weeks | Dropped | A 3-day week would look like a sales drop |
| Blank media cells | 0 (channel not running) | Conjura leaves inactive channels blank |
| Zone | A country; each zone keeps its own currency (`dim_zone.currency_code`) | No exchange-rate noise in sales |
| Built dataset | Brand df208255, one zone (US), 182 weeks, 23 Nov 2020 – 19 May 2024 | The only brand that meets MAPE ≤ 10% reliably; see [brand and zone choice](../data/brand_and_zone_choice.md). More zones only add rows |

## 2. Entities

| Entity | Grain | Rows × columns | Holds |
|---|---|---|---|
| DIM_ZONE | One row per zone | 1 × 4 | Zone, country, currency |
| DIM_WEEK | One row per week | 182 × 6 | Monday, month, week of year, month of year, quarter |
| DIM_CHANNEL | One row per channel | 12 × 5 | 9 online + 3 offline channels, media_type, channel_group, model_group |
| DIM_FESTIVAL | One row per festival per zone | 57 × 6 | Public holidays and retail events, linked to their week |
| FACT_WEEKLY_SALES | Zone × week | 182 × 7 | Orders, units, gross and net sales |
| FACT_MEDIA | Zone × week × channel | 2,002 × 6 | Spend and impressions, online and offline |
| FACT_PRICE_PROMOTION | Zone × week | 182 × 9 | List price, discount, selling price, unit value, discount rate, promotion type |
| FACT_DISTRIBUTION | Zone × week | 182 × 6 | Numeric and weighted distribution, stock-out days |
| FACT_COMPETITOR | Zone × week × competitor | 546 × 7 | Three rivals' ad spend, price and promotions |
| FACT_MACRO_MONTHLY | Zone × month | 45 × 10 | Seven macro factors |
| WEEKLY_MODELLING_DATASET | Zone × week (view) | 182 × 38 | Everything the model needs, one row per zone and week |

Every table has its own ID as primary key (e.g. `sales_id`, `media_id`, `price_promotion_id`). Full column list: [data_dictionary.csv](data_dictionary.csv).

## 3. Sources

Each ER attribute has a source code. Counts are for the 81 ER attributes.

| Code | Meaning | Attributes | Source |
|---|---|---|---|
| D | Direct from Conjura | 7 | [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841), CC BY 4.0 |
| E | Easy derivation: keys and formulas | 51 | Calculated in `src/data/` |
| J | Joined public data | 9 | FRED (BLS, Census, OECD, EIA, University of Michigan), Oxford COVID tracker, official holiday rules |
| S | Synthetic, generated like real-time data | 12 | `src/data/generate_synthetic.py`; [assumptions](../data/synthetic_data_assumptions.md) |
| D/S | Real for online channels, synthetic for offline | 2 | FACT_MEDIA spend and impressions |

Synthetic data fills what Conjura does not have: offline media, distribution, competitors, list price and promotion type. Real sales are never changed. Details per source: [data-sourcing note](../data_sourcing_note.md).

## 4. Relationships

16 foreign keys, all one-to-many:

| Parent (primary key) | Child tables (foreign key) | Count |
|---|---|---|
| DIM_ZONE.zone_id | DIM_FESTIVAL, FACT_WEEKLY_SALES, FACT_MEDIA, FACT_PRICE_PROMOTION, FACT_DISTRIBUTION, FACT_COMPETITOR, FACT_MACRO_MONTHLY, WEEKLY_MODELLING_DATASET | 8 |
| DIM_WEEK.week_id | DIM_FESTIVAL, FACT_WEEKLY_SALES, FACT_MEDIA, FACT_PRICE_PROMOTION, FACT_DISTRIBUTION, FACT_COMPETITOR, WEEKLY_MODELLING_DATASET | 7 |
| DIM_CHANNEL.channel_id | FACT_MEDIA | 1 |

FACT_MACRO_MONTHLY joins DIM_WEEK on `month_start` (a shared value, shown dashed), because macro data is monthly. `make validate-er` checks every key and line (0 problems); the data checks confirm no broken links in the built tables.

## 5. Lags

| What | Lag | Why |
|---|---|---|
| CPI, unemployment, consumer confidence, retail sales | Previous month | Published after the month ends, so a week only knows last month's value |
| Interest rate, fuel price, COVID stringency | Same month | Known straight away |
| Festivals | Week the festival falls in (`festival_flag`) | Mapped by date to its Monday week |
| Advertising | Estimated in the model (carry-over) | How long each channel's effect lasts is a result, not an input |

## 6. Commercially sensitive fields (■)

| Entity | Sensitive fields |
|---|---|
| FACT_WEEKLY_SALES | orders, units, gross_sales, net_sales |
| FACT_MEDIA | spend |
| FACT_PRICE_PROMOTION | list_price, gross_discount, avg_selling_price, avg_unit_value, discount_rate |
| FACT_DISTRIBUTION | numeric_distribution_pct, weighted_distribution_pct, stockout_days |
| WEEKLY_MODELLING_DATASET | net_sales, spend columns, avg_unit_value, discount_rate, distribution_pct, stockout_days |

These reveal a brand's revenue, margins, budgets and retail reach. Competitor, festival and macro fields are not sensitive (fictional or public).

## 7. Weekly modelling dataset

| Columns | Built from |
|---|---|
| model_row_id, zone_id, week_id, net_sales (target) | Keys and FACT_WEEKLY_SALES |
| spend\_ and impressions\_ for 8 model groups | FACT_MEDIA summed by DIM_CHANNEL.model_group: google_search, google_shopping_pmax, google_display_video, meta_facebook, meta_instagram, tv, outdoor, sampling |
| avg_unit_value, discount_rate | FACT_PRICE_PROMOTION (product mix kept apart from price and promotion) |
| distribution_pct, stockout_days | FACT_DISTRIBUTION (weighted distribution) |
| competitor_ad_spend | FACT_COMPETITOR, sum of the three rivals |
| festival_flag | DIM_FESTIVAL |
| cpi, unemployment, confidence, retail_sales; interest_rate, fuel_price, covid_stringency | FACT_MACRO_MONTHLY with the lags in section 5 |
| trend, season_sin_1, season_cos_1, season_sin_2, season_cos_2 | Week number; sine and cosine of the week of year (two yearly cycles) |

Quality: 35 of 35 checks passed ([report](../data/data_quality_report_df208255.md)).
