# Schema and Data Design — Aquaveil MMM

**Objective 1 · 3 December 2026**

The weekly modelling dataset has **one row per brand × zone × week**. It is built from 15 tables:

- **Real sales and digital-media data** from Conjura.
- **Public holidays, CPI, competitor search interest and exchange rates**, joined by week and country.
- **Published research**, used as priors and lift benchmarks.

Every field is real. Fields with no public data (distribution; outdoor, sampling and quick-commerce media) stay in the schema and are marked "not available".

| File | What it is |
|---|---|
| `er_diagram.png` / `.svg` | ER diagram (sensitive fields in red) |
| `er_diagram.mmd` | Same diagram as Mermaid; GitHub renders it (Appendix) |
| `schema.sql` | Table definitions (SQLite and PostgreSQL) |
| `data_dictionary.csv` | All 114 columns: type, key, description, source, sensitivity, unit, status |
| `src/schema/schema_spec.py` | Single source that generates the files above (`make schema er`) |
| `src/schema/validate_schema.py` | Loads a real Conjura brand into the schema and checks keys and totals (`make validate`) |

---

## 1. Granularity and conventions

| Item | Decision | Why |
|---|---|---|
| Model grain | Brand × zone × week | The brief asks for weekly sales by zone |
| Media grain | Brand × zone × week × channel | Stored long; pivoted to one column per channel in the model view |
| Week | ISO week, **Monday start**; `week_id` = YYYYWW | Standard and unambiguous across years |
| Daily → weekly | Sum of daily values | Sales, spend, impressions and clicks are additive |
| Partial weeks | Dropped (`days_covered < 7`) | A 3-day week would look like a sales drop |
| Zone | Conjura territory: a country such as UK or US | Stands in for Aquaveil's Indian zones |
| "All Territories" | `zone_type = 'brand_total'`. **Never modelled together with country zones** | It is the brand total in GBP and appears to include countries not listed separately (it is larger than UK + US converted), so adding it to UK + US double-counts |
| Currency | Stored in each zone's own currency (GBP, USD…) | Avoids fake movement from exchange rates |
| Currency conversion | Only when zones with different currencies are modelled together; one **fixed period-average rate** (`ref_fx_rate`) | Weekly rates would add noise unrelated to sales |
| Missing media | A blank spend, click or impression cell is read as 0 (channel not running) | Conjura leaves inactive channels blank |
| History | At least 104 weeks; last 12 weeks held out for testing | Brief and MMM practice |

**Candidate brand** (Home & Interior Decor), loaded and checked:

| Zone | Type | Currency | Full weeks | Period |
|---|---|---|---|---|
| UK | Country | GBP | 154 | 14 Jun 2021 – 20 May 2024 |
| US | Country | USD | 100 | 4 Jul 2022 – 27 May 2024 |
| All Territories | Brand total | GBP | 155 | 14 Jun 2021 – 27 May 2024 |

---

## 2. Sources

| Source | Feeds table(s) | Native grain | Licence / terms | Status |
|---|---|---|---|---|
| [Conjura MMM dataset (Figshare 25314841, v3)](https://figshare.com/articles/dataset/Multi-Region_Marketing_Mix_Modeling_MMM_Dataset_for_Several_eCommerce_Brands/25314841) | `dim_brand`, `dim_zone`, `fact_sales_weekly`, `fact_media_weekly`, `fact_organic_weekly` | Daily, brand × territory | CC BY 4.0 | Loaded and checked |
| [Nager.Date](https://date.nager.at) | `dim_event`, `bridge_week_event` | Daily (event date), country | Free API | To load |
| [OECD Data Explorer – CPI](https://data-explorer.oecd.org) | `fact_macro_monthly` | Monthly, country | Free open data | To load |
| [Google Trends](https://trends.google.com) | `fact_competitor_weekly` | Weekly (Sunday start), country | Google terms | To load |
| [ECB reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) | `ref_fx_rate` | Daily | Free with attribution | To load |
| [Gordon et al. 2019](https://doi.org/10.1287/mksc.2018.1135) | `ref_lift_evidence` (Meta) | Study summary | Journal article | To record |
| [Shapiro et al. 2021](https://doi.org/10.3982/ECTA17674) | `ref_lift_evidence` (TV prior) | Study summary | Journal article | To record |
| Natural experiments in Conjura | `ref_lift_evidence` | Pause start / end week | CC BY 4.0 | Found in EDA |

---

## 3. Tables

| Table | Type | Grain | Primary key | Main source |
|---|---|---|---|---|
| `dim_week` | Dimension | ISO week | `week_id` | Derived |
| `dim_zone` | Dimension | Zone | `zone_id` | Conjura |
| `dim_brand` | Dimension | Brand | `brand_id` | Conjura |
| `dim_channel` | Dimension | Channel, **including** TV, outdoor, sampling, quick-commerce | `channel_id` | Mapping |
| `dim_event` | Dimension | Holiday or event per country | `event_id` | Nager.Date |
| `bridge_week_event` | Bridge | Event × week | `week_id, event_id` | Derived |
| `fact_sales_weekly` | Fact | Brand × zone × week | `brand_id, zone_id, week_id` | Conjura |
| `fact_media_weekly` | Fact | Brand × zone × week × channel | `+ channel_id` | Conjura |
| `fact_organic_weekly` | Fact | Brand × zone × week | `brand_id, zone_id, week_id` | Conjura |
| `fact_distribution_weekly` | Fact (**not populated**) | Brand × zone × week | `brand_id, zone_id, week_id` | No public data |
| `fact_competitor_weekly` | Fact | Brand × country × week × term | `brand_id, country_code, week_id, competitor_term` | Google Trends |
| `fact_macro_monthly` | Fact | Country × month | `country_code, month_start` | OECD |
| `ref_fx_rate` | Reference | Currency pair | `currency_code, reporting_currency` | ECB |
| `ref_lift_evidence` | Reference | Experiment or study result | `evidence_id` | Papers + Conjura pauses |
| `dim_source` | Reference | Data source (lineage) | `source_id` | Design |
| `mmm_model_weekly` | Model view | Brand × zone × week, wide | `brand_id, zone_id, week_id` | Built from the tables above |

### Channel mapping (`dim_channel`)

| Brief channel (Aquaveil) | Conjura channel(s) | `data_status` |
|---|---|---|
| YouTube | `GOOGLE_VIDEO` | observed |
| Instagram | `META_INSTAGRAM` (plus `META_FACEBOOK`, `META_OTHER` as Meta social) | observed |
| Retail media | `GOOGLE_SHOPPING`, `GOOGLE_PMAX`, `GOOGLE_PAID_SEARCH` (closest stand-in) | observed |
| — (extra in data) | `GOOGLE_DISPLAY`, `TIKTOK` | observed |
| TV | none | prior_only (Shapiro 2021) |
| Outdoor hoardings | none | not_available |
| Product sampling | none | not_available |
| Quick-commerce ads (Blinkit, Zepto) | none | not_available |

### The weekly modelling dataset (`mmm_model_weekly`)

| Column | Built from | Role |
|---|---|---|
| `brand_id`, `zone_id`, `week_id` | `fact_sales_weekly` | Keys |
| `net_revenue` | `gross_revenue − gross_discount` | **Target** |
| `spend_<channel>` | `fact_media_weekly`, pivoted | Driver |
| `impressions_<channel>` | `fact_media_weekly`, pivoted | Exposure (checks, cost per 1,000 impressions) |
| `avg_selling_price` | `net_revenue ÷ units` | Control (price) |
| `discount_rate` | `gross_discount ÷ gross_revenue` | Control (promotion) |
| `holiday_flag`, `pre_holiday_flag`, `black_friday_flag` | `bridge_week_event` | Control (festival calendar) |
| `competitor_index` | `fact_competitor_weekly` | Control (competitor activity) |
| `cpi_index_lag1m` | `fact_macro_monthly` | Control (macro) |
| `email_clicks` | `fact_organic_weekly` | Control (owned media) |
| `trend`, `sin_k`, `cos_k` (k = 1, 2) | `dim_week` | Trend and seasonality |

Full column definitions are in `data_dictionary.csv`.

---

## 4. ER diagram

![ER diagram](er_diagram.png)

Solid crow's-foot lines are stored foreign keys. Dashed lines join on a shared attribute (`country_code`, `month_start`, `currency_code`). Every table also carries `source_id` → `dim_source`; those lines are left out for clarity.

## 5. Relationships

| Parent | Child | Cardinality | Join |
|---|---|---|---|
| `dim_brand` | all `fact_*_weekly`, `fact_competitor_weekly` | 1 : N | `brand_id` |
| `dim_zone` | `fact_sales/media/organic/distribution_weekly` | 1 : N | `zone_id` |
| `dim_week` | all weekly facts, `bridge_week_event` | 1 : N | `week_id` |
| `dim_channel` | `fact_media_weekly`, `ref_lift_evidence` | 1 : N | `channel_id` |
| `dim_event` | `bridge_week_event` | 1 : N | `event_id` |
| `dim_zone` | `dim_event`, `fact_competitor_weekly`, `fact_macro_monthly` | 1 : N | `country_code` |
| `dim_week` | `fact_macro_monthly` | N : 1 | `month_start` (many weeks → one month) |
| `dim_zone` | `ref_fx_rate` | N : 1 | `currency_code` |
| `dim_brand` | `ref_lift_evidence` | 1 : N, optional | `brand_id` (NULL for published studies) |
| `fact_sales_weekly` | `mmm_model_weekly` | 1 : 1 | `brand_id, zone_id, week_id` |

**Rules**
- `bridge_week_event` resolves the many-to-many between weeks and events. One week can hold several holidays, and one event can span two weeks.
- `fact_media_weekly` is stored long, with one row per channel. Adding a channel adds rows, not columns.
- A model uses either country zones or the brand total, never both.

---

## 6. Lags and time alignment

| Driver | Native grain | Alignment to week | Lag in the model |
|---|---|---|---|
| Media spend | Daily | Sum to Monday week | **Carry-over (adstock)**: effect decays over up to 8 weeks; decay rate estimated per channel. Raw spend is stored unlagged |
| Impressions, clicks | Daily | Sum to Monday week | None; used for checks, not as drivers |
| Price (`avg_selling_price`) | Daily → weekly | Same week | 0 weeks |
| Promotion (`discount_rate`) | Daily → weekly | Same week | 0 weeks; optional 1-week lag for a post-promotion dip |
| Holidays | Event date | Week containing the date | 0 weeks, plus a **lead of 1 week** (`pre_holiday_flag`) for pre-Christmas buying |
| Black Friday | Event date | Week containing the date | 0 weeks (EDA shows a November peak every year) |
| Competitor search | Weekly, **Sunday start** | Shifted to the Monday week holding 6 of its 7 days | 0 weeks; 1-week lag tested |
| CPI | Monthly | Each week takes its month via `month_start` | **1 month**, because CPI is published after the month ends and the planner can only use known values |
| Email clicks | Daily | Sum to Monday week | 0 weeks |
| Distribution | Not available | — | Would be 0 weeks |
| Seasonality, trend | Derived | From `iso_week` | None |

**Not used as controls:** `direct_clicks`, `branded_search_clicks` and `organic_search_clicks`. Ads drive part of this traffic, so using it as a control would hide part of the ad effect. These columns are kept for EDA only.

---

## 7. Commercially sensitive fields

| Class | Meaning | Fields |
|---|---|---|
| **Confidential** (commercially sensitive) | Would reveal the brand's sales, margins, prices or media plan to competitors | `orders`, `units`, `gross_revenue`, `gross_discount`, `net_revenue`, `first_orders`, `first_net_revenue`, `spend`, `avg_selling_price`, `discount_rate`, distribution %, own-brand lift results; also every model output: ROI, contributions, response curves, recommended budget |
| **Internal** | Operational detail; low risk alone | Impressions, clicks, organic clicks, brand vertical, zone and currency, competitor term lists |
| **Public** | Already public | Calendar, holidays, CPI, exchange rates, Google Trends indices, published study results |

**Handling rules**
1. **Data dictionary:** flag every Confidential column (`sensitivity` column; red ■ in the ER diagram).
2. **API and dashboard:** return Confidential values only to signed-in users. Public demos show indexed or percentage values, such as "contribution %" or "ROI", not raw revenue or spend.
3. **Repository:** Conjura is public under CC BY 4.0, so the raw file can be stored with attribution. Real Aquaveil data would stay out of Git, kept in private storage, and loaded through environment variables.
4. **Logs:** never print row-level revenue or spend.

---

## 8. How the brief's data needs are covered

| Brief asks for | Table | Status |
|---|---|---|
| Sales by zone | `fact_sales_weekly` | Real (Conjura) |
| Media spend and impressions | `fact_media_weekly` | Real for 9 digital channels; TV as prior only; outdoor, sampling, quick-commerce not available |
| Price and promotions | `fact_sales_weekly` → `avg_selling_price`, `discount_rate` | Real (derived) |
| Distribution | `fact_distribution_weekly` | Not available (online-only brand; no public data) |
| Competitor activity | `fact_competitor_weekly` | Real (Google Trends proxy) |
| Festival calendar | `dim_event`, `bridge_week_event` | Real (Nager.Date + retail events) |
| Macro factors | `fact_macro_monthly` | Real (OECD CPI) |
| Lift tests | `ref_lift_evidence` | Real: natural experiments in Conjura + Gordon 2019 |

---

## 9. Checks run on real data

`python src/schema/validate_schema.py data/raw/conjura_mmm_data.csv f7e5ba` (or `make validate`) loads the candidate brand into the schema (SQLite). Results:

| Check | Result |
|---|---|
| Daily rows in | 2,880 |
| Weeks (`dim_week`) | 156 |
| `fact_sales_weekly` rows | 409 (3 zones) |
| `fact_media_weekly` rows | 3,681 (409 × 9 channels) |
| Partial weeks dropped | 4 |
| Net revenue, daily vs weekly | 22,375,359.96 = 22,375,359.96 (difference 0) |
| Spend, daily vs weekly | 3,381,844.09 = 3,381,844.09 (difference 0) |
| Duplicate primary keys | 0 |
| Foreign-key violations | 0 |

Revenue and spend totals mix GBP and USD zones. They test the loading logic, not a business total.

## 10. Assumptions and open points

- **Real data only.** No simulated values. Distribution and three offline channels stay empty and labelled.
- Google Trends, CPI, holidays and exchange rates are designed but **not loaded yet**. The workspace used today has no internet access, so they will be downloaded locally.
- **Competitor terms** for the candidate brand still need to be chosen. Conjura is anonymised, so category terms are used, for example "home decor" and named rival retailers.
- The 8-week maximum carry-over is a starting choice. The model estimates the actual decay.

---

## Appendix: ER diagram (Mermaid, renders on GitHub)

<details><summary>Show Mermaid source</summary>

```mermaid
erDiagram
    dim_week ||--o{ fact_sales_weekly : "1:N"
    dim_zone ||--o{ fact_sales_weekly : "1:N"
    dim_brand ||--o{ fact_sales_weekly : "1:N"
    dim_week ||--o{ fact_media_weekly : "1:N"
    dim_zone ||--o{ fact_media_weekly : "1:N"
    dim_brand ||--o{ fact_media_weekly : "1:N"
    dim_channel ||--o{ fact_media_weekly : "1:N"
    dim_week ||--o{ fact_organic_weekly : "1:N"
    dim_zone ||--o{ fact_organic_weekly : "1:N"
    dim_brand ||--o{ fact_organic_weekly : "1:N"
    dim_week ||--o{ fact_distribution_weekly : "1:N"
    dim_zone ||--o{ fact_distribution_weekly : "1:N"
    dim_brand ||--o{ fact_distribution_weekly : "1:N"
    dim_week ||--o{ fact_competitor_weekly : "1:N"
    dim_brand ||--o{ fact_competitor_weekly : "1:N"
    dim_zone ||--o{ fact_competitor_weekly : "1:N via country_code"
    dim_zone ||--o{ fact_macro_monthly : "1:N via country_code"
    dim_week }o--|| fact_macro_monthly : "N:1 via month_start"
    dim_week ||--o{ bridge_week_event : "1:N"
    dim_event ||--o{ bridge_week_event : "1:N"
    dim_zone ||--o{ dim_event : "1:N via country_code"
    dim_zone }o--|| ref_fx_rate : "N:1 via currency_code"
    dim_channel ||--o{ ref_lift_evidence : "1:N"
    dim_brand ||--o{ ref_lift_evidence : "1:N (optional)"
    fact_sales_weekly ||--|| mmm_model_weekly : "1:1"
    dim_week {
        integer week_id PK
        date week_start_date
        date week_end_date
        integer iso_year
        integer iso_week
        date month_start
        integer quarter
    }
    dim_zone {
        integer zone_id PK
        text source_territory_name
        text country_code
        text currency_code
        text zone_type
    }
    dim_brand {
        integer brand_id PK
        text source_org_id
        text vertical
        text subvertical
        text primary_country_code
        text reporting_currency
    }
    dim_channel {
        integer channel_id PK
        text channel_code
        text platform
        text channel_group
        text online_offline
        text aquaveil_channel
        text data_status
    }
    dim_event {
        integer event_id PK
        text country_code
        date event_date
        text event_name
        text event_type
    }
    bridge_week_event {
        integer week_id PK,FK
        integer event_id PK,FK
        integer days_in_week
    }
    fact_sales_weekly {
        integer brand_id PK,FK
        integer zone_id PK,FK
        integer week_id PK,FK
        integer orders "SENSITIVE"
        integer units "SENSITIVE"
        real gross_revenue "SENSITIVE"
        real gross_discount "SENSITIVE"
        real net_revenue "SENSITIVE"
        integer first_orders "SENSITIVE"
        real first_net_revenue "SENSITIVE"
        integer days_covered
    }
    fact_media_weekly {
        integer brand_id PK,FK
        integer zone_id PK,FK
        integer week_id PK,FK
        integer channel_id PK,FK
        real spend "SENSITIVE"
        integer impressions
        integer clicks
    }
    fact_organic_weekly {
        integer brand_id PK,FK
        integer zone_id PK,FK
        integer week_id PK,FK
        integer email_clicks
        integer direct_clicks
        integer branded_search_clicks
        integer organic_search_clicks
        integer referral_clicks
        integer other_clicks
    }
    fact_distribution_weekly {
        integer brand_id PK,FK
        integer zone_id PK,FK
        integer week_id PK,FK
        real numeric_distribution_pct "SENSITIVE"
        real weighted_distribution_pct "SENSITIVE"
    }
    fact_competitor_weekly {
        integer brand_id PK,FK
        text country_code PK
        integer week_id PK,FK
        text competitor_term PK
        real search_interest_index
    }
    fact_macro_monthly {
        text country_code PK
        date month_start PK
        real cpi_index
        real cpi_yoy_pct
    }
    ref_fx_rate {
        text currency_code PK
        text reporting_currency PK
        real rate
        date period_start
        date period_end
    }
    ref_lift_evidence {
        integer evidence_id PK
        integer channel_id FK
        integer brand_id FK
        integer zone_id FK
        integer control_zone_id FK
        text evidence_type
        integer start_week_id FK
        integer end_week_id FK
        text metric
        real value_low "SENSITIVE"
        real value_mid "SENSITIVE"
        real value_high "SENSITIVE"
        text use
    }
    mmm_model_weekly {
        integer brand_id PK,FK
        integer zone_id PK,FK
        integer week_id PK,FK
        real net_revenue "SENSITIVE"
        real spend_channel "SENSITIVE"
        integer impressions_channel
        real avg_selling_price "SENSITIVE"
        real discount_rate "SENSITIVE"
        integer holiday_flag
        integer pre_holiday_flag
        integer black_friday_flag
        real competitor_index
        real cpi_index_lag1m
        integer email_clicks
        integer trend
        real sin_k_cos_k
    }
```

</details>
