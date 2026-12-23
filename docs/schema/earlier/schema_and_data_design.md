# Schema and Data Design — Aquaveil MMM

**Objective 1 · 3 December 2026 · updated 4 December 2026 after mentor review**

The weekly modelling dataset has **one row per brand × zone × week**. It is built from 15 tables:

- **Real sales and digital-media data** from Conjura.
- **Public holidays, seven macro indicators, competitor search interest and exchange rates**, joined by week and country. The macro indicators are CPI, unemployment, consumer confidence, retail sales, interest rate, fuel price and COVID restrictions.
- **Published research**, used as priors and lift benchmarks.

Every field is real. Fields with no public data (distribution; outdoor, sampling and quick-commerce media) stay in the schema and are marked "not available".

| File | What it is |
|---|---|
| `er_diagram.png` / `.svg` | ER diagram (sensitive fields in red) |
| `er_diagram.mmd` | Same diagram as Mermaid; GitHub renders it (Appendix) |
| `schema.sql` | Table definitions (SQLite and PostgreSQL) |
| `data_dictionary.csv` | All 116 columns: type, key, description, source, sensitivity, unit, status |
| `data_by_table.md` | For each table: columns present in Conjura, derived, downloaded, keys and not available |
| `er_changes.png` | ER diagram changes after the mentor review (duplicates removed, macro factors added) |
| `src/schema/schema_spec.py` | Single source that generates the files above (`make schema er`) |
| `src/schema/validate_schema.py` | Loads a real Conjura brand into the schema and checks keys and totals (`make validate`) |

---

## 1. Granularity and conventions

| Item | Decision | Why |
|---|---|---|
| Model grain | Brand × zone × week | The brief asks for weekly sales by zone |
| Media grain | Brand × zone × week × channel | Stored long; pivoted to one column per channel in the model view |
| Week | ISO week, **Monday start**; `week_id` = YYYYWW | Standard and unambiguous across years |
| Daily → weekly | Sum of daily values | Sales, spend and impressions are additive |
| Partial weeks | Dropped (fewer than 7 days; checked at load, not stored) | A 3-day week would look like a sales drop |
| Zone | Conjura territory: a country such as UK or US | Stands in for Aquaveil's Indian zones |
| "All Territories" | `zone_type = 'brand_total'`. **Never modelled together with country zones** | It is the brand total in GBP and appears to include countries not listed separately (it is larger than UK + US converted), so adding it to UK + US double-counts |
| Currency | Stored in each zone's own currency (GBP, USD…) | Avoids fake movement from exchange rates |
| Currency conversion | Only when zones with different currencies are modelled together; one **fixed period-average rate** (`ref_fx_rate`) | Weekly rates would add noise unrelated to sales |
| Missing media | A blank spend or impression cell is read as 0 (channel not running) | Conjura leaves inactive channels blank |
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
| [OECD Data Explorer – Main Economic Indicators](https://data-explorer.oecd.org) | `fact_macro_monthly`: CPI, unemployment, consumer confidence, retail trade volume, 3-month interest rate | Monthly, country | Free open data | To load |
| [Oxford COVID-19 Government Response Tracker](https://github.com/OxCGRT/covid-policy-dataset) | `fact_macro_monthly`: COVID stringency index | Daily, country, 1 Jan 2020 – 31 Dec 2022 | CC BY 4.0 | To load |
| [US EIA gasoline prices](https://www.eia.gov/petroleum/gasdiesel/) / [UK weekly road fuel prices](https://www.gov.uk/government/statistics/weekly-road-fuel-prices) | `fact_macro_monthly`: fuel price | Weekly, country | US public domain / UK Open Government Licence | To load |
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
| `cpi_index_lag1m`, `unemployment_rate_lag1m`, `consumer_confidence_lag1m`, `retail_sales_index_lag1m` | `fact_macro_monthly`, previous month | Control (macro) |
| `interest_rate_3m`, `fuel_price`, `covid_stringency` | `fact_macro_monthly`, same month | Control (macro) |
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
- `bridge_week_event` links weeks and events, because one week can hold several holidays. Holidays are single dates, so each falls in one week; multi-day events would need start and end dates.
- `fact_media_weekly` is stored long, with one row per channel. Adding a channel adds rows, not columns.
- A model uses either country zones or the brand total, never both.

---

## 6. Lags and time alignment

| Driver | Native grain | Alignment to week | Lag in the model |
|---|---|---|---|
| Media spend | Daily | Sum to Monday week | **Carry-over (adstock)**: effect decays over up to 8 weeks; decay rate estimated per channel. Raw spend is stored unlagged |
| Impressions | Daily | Sum to Monday week | None; used for checks, not as drivers |
| Price (`avg_selling_price`) | Daily → weekly | Same week | 0 weeks |
| Promotion (`discount_rate`) | Daily → weekly | Same week | 0 weeks; optional 1-week lag for a post-promotion dip |
| Holidays | Event date | Week containing the date | 0 weeks, plus a **lead of 1 week** (`pre_holiday_flag`) for pre-Christmas buying |
| Black Friday | Event date | Week containing the date | 0 weeks (EDA shows a November peak every year) |
| Competitor search | Weekly, **Sunday start** | Shifted to the Monday week holding 6 of its 7 days | 0 weeks; 1-week lag tested |
| CPI, unemployment, consumer confidence, retail sales | Monthly | Each week takes its month via `month_start` | **1 month**, because they are published after the month ends and the planner can only use known values |
| Interest rate, fuel price | Monthly average | Each week takes its month | 0 months; known in real time |
| COVID stringency | Daily → monthly average | Each week takes its month | 0 months; 0 after Dec 2022 |
| Email clicks | Daily | Sum to Monday week | 0 weeks |
| Distribution | Not available | — | Would be 0 weeks |
| Seasonality, trend | Derived | From `week_id` (ISO week = `week_id % 100`) | None |

**Not used as a control:** `branded_search_clicks`. Ads drive part of this traffic, so using it as a control would hide part of the ad effect; it is kept for EDA only. Direct, organic-search, referral and other clicks are also kept for EDA only (traffic mix), not as controls.

---

## 7. Commercially sensitive fields

| Class | Meaning | Fields |
|---|---|---|
| **Confidential** (commercially sensitive) | Would reveal the brand's sales, margins, prices or media plan to competitors | `orders`, `units`, `gross_revenue`, `gross_discount`, `first_orders`, `first_net_revenue`, `spend`, distribution %, own-brand lift results, and in the model table `net_revenue`, `spend_<channel>`, `avg_selling_price`, `discount_rate`; also every model output: ROI, contributions, response curves, recommended budget (16 columns) |
| **Internal** | Operational detail; low risk alone | Impressions, ad clicks, organic and email clicks, days covered, brand vertical, zone and currency, competitor term lists |
| **Public** | Already public | Calendar, holidays, macro indicators (CPI, unemployment, consumer confidence, retail sales, interest rate, fuel price, COVID stringency), exchange rates, Google Trends indices, published study results |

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
| Macro factors | `fact_macro_monthly` | Real: CPI, unemployment, consumer confidence, retail sales, interest rate (OECD); fuel price (EIA / UK); COVID stringency (OxCGRT) |
| Lift tests | `ref_lift_evidence` | Real: natural experiments in Conjura + Gordon 2019 |

---

## 9. Checks run on real data

`python src/schema/validate_schema.py data/raw/conjura_mmm_data.csv <brand>` (or `make validate`) loads a brand into the schema (SQLite). Re-run on 4 December after the column changes:

| Check | df208255 (Face & Body Care, US) | f7e5ba (Home & Interior Decor) |
|---|---|---|
| Daily rows in | 1,276 | 2,880 |
| `fact_sales_weekly` rows | 182 (brand total, USD) | 409 (UK, US, brand total) |
| `fact_media_weekly` rows | 1,638 (182 × 9 channels) | 3,681 (409 × 9 channels) |
| Partial weeks dropped | 1 | 4 |
| Net revenue, daily = weekly | 29,001,571.13 = 29,001,571.13 | 22,375,359.96 = 22,375,359.96 |
| Spend, daily = weekly | 9,063,943.04 = 9,063,943.04 | 3,381,844.09 = 3,381,844.09 |
| Duplicate primary keys | 0 | 0 |
| Foreign-key violations | 0 | 0 |

For f7e5ba, revenue and spend totals mix GBP and USD zones. They test the loading logic, not a business total.

## 10. Assumptions and open points

- **Real data only.** No simulated values. Distribution and three offline channels stay empty and labelled.
- Google Trends, CPI, holidays and exchange rates are designed but **not loaded yet**. The workspace used today has no internet access, so they will be downloaded locally.
- **Competitor terms** for the candidate brand still need to be chosen. Conjura is anonymised, so category terms are used, for example "home decor" and named rival retailers.
- The 8-week maximum carry-over is a starting choice. The model estimates the actual decay.
- **Not every macro indicator will enter the model.** With about 180 weeks, the model keeps only the few that add information, chosen by correlation and variance-inflation (VIF) checks in Objective 4. The schema stores all seven so the choice can be tested.

---

## 11. Changes after mentor review (4 December 2026)

The mentor asked for **more macro factors** and **fewer repeated attributes**. Only true duplicates were removed; columns that add value were kept. Columns went from 114 to **116**: 12 added, 10 removed. Confidential columns went from 17 to 16.

**Added: six macro factors** (`fact_macro_monthly`, plus lagged copies in `mmm_model_weekly`)

| Column | What it captures | Source | Lag |
|---|---|---|---|
| `unemployment_rate_pct` | Job security; less spending when unemployment rises | OECD | 1 month |
| `consumer_confidence_index` | How optimistic shoppers feel | OECD | 1 month |
| `retail_sales_volume_index` | Overall shopping demand in the country | OECD | 1 month |
| `interest_rate_3m_pct` | Cost of borrowing; affects spending | OECD | 0 |
| `fuel_price` | Household budget pressure | US EIA / UK weekly road fuel prices | 0 |
| `covid_stringency_index` | Lockdowns that moved shopping online in 2020–2022 | OxCGRT (CC BY 4.0) | 0 |

**What changed in the ER diagram:** red struck-through attributes are the duplicates removed, green attributes are the new macro factors, and bold borders mark the 7 changed entities.

![ER diagram changes, 3 Dec to 4 Dec 2026](er_changes.png)

**Removed: duplicate attributes** (each can be calculated from another attribute)

| Table | Removed | Duplicate of |
|---|---|---|
| `dim_week` | `week_end_date`, `iso_year`, `iso_week`, `quarter` | `week_start_date` (+6 days, month) and `week_id` (YYYYWW) |
| `dim_brand` | `reporting_currency` | `currency_code` of the brand-total zone in `dim_zone` |
| `dim_channel` | `platform`, `online_offline` | Prefix of `channel_code`; `channel_group` |
| `bridge_week_event` | `days_in_week` | Always 1, because holidays are single dates |
| `fact_sales_weekly` | `net_revenue` | `gross_revenue` − `gross_discount` (built in the model table) |
| `fact_macro_monthly` | `cpi_yoy_pct` | `cpi_index` (this month ÷ same month last year − 1) |

**Kept because they add value** (not duplicates, though not model inputs)

| Table | Columns | Value |
|---|---|---|
| `fact_sales_weekly` | `first_orders`, `first_net_revenue` | New-customer analysis: share of sales from new buyers, cost per new customer |
| `fact_sales_weekly` | `days_covered` | Data-quality check: flags partial weeks |
| `fact_media_weekly` | `clicks` | Click-through rate and cost per click in EDA |
| `fact_organic_weekly` | `direct_clicks`, `organic_search_clicks`, `referral_clicks`, `other_clicks` | Traffic mix in EDA; shows how ads lift organic visits |

**Kept on purpose** (they look similar but carry different information): `gross_revenue` and `gross_discount` (both needed for net revenue and discount rate); `spend` and `impressions` (money vs exposure); numeric and weighted distribution (different measures); `value_low`, `value_mid`, `value_high` (a range, not repeats).

---

## 12. Simple ER diagram (Objective 1 view, 10 December 2026)

After the mentor asked for a simpler diagram, the ER diagram was redrawn to follow Objective 1 word for word. It lists every attribute the use case needs. Attributes the Conjura dataset lacks were first marked **M** (missing); on 12 December 2026 they were filled with labelled synthetic data and are now marked **S**, so the gaps stay visible on the diagram itself. The detailed 16-table schema above stays as the physical design the code uses.

![Simple ER diagram](../er_diagram_simple.png)

Editable version: [er_diagram_simple.drawio](../er_diagram_simple.drawio) (open in diagrams.net). Regenerate with `make er-simple`; check keys with `make validate-er`.

| Objective 1 item | Entity |
|---|---|
| Weekly modelling dataset | WEEKLY_MODELLING_DATASET (a view built from the tables, not stored twice) |
| Sales by zone | FACT_WEEKLY_SALES + DIM_ZONE |
| Media spend and impressions | FACT_MEDIA + DIM_CHANNEL |
| Price and promotions | FACT_PRICE_PROMOTION |
| Distribution | FACT_DISTRIBUTION |
| Competitor activity | FACT_COMPETITOR |
| Festival calendar | DIM_FESTIVAL |
| Macro factors | FACT_MACRO_MONTHLY |
| Weekly grain | DIM_WEEK |

**Source codes:** D = direct from Conjura · E = easy derivation (keys, formulas) · J = joined public data · S = synthetic (generated; real sales unchanged) · D/S = direct for online channels, synthetic for offline channels. Red ■ = commercially sensitive.

**Missing in Conjura, generated as synthetic data (S)** (see [synthetic data assumptions](../../data/synthetic_data_assumptions.md)):

| Entity | Synthetic attributes |
|---|---|
| FACT_MEDIA | spend and impressions of the offline channels TV, OUTDOOR, SAMPLING (D/S) |
| FACT_PRICE_PROMOTION | list_price, promo_type |
| FACT_DISTRIBUTION | numeric_distribution_pct, weighted_distribution_pct, stockout_days |
| FACT_COMPETITOR | competitor_name, competitor_ad_spend, competitor_price, competitor_promotion |
| WEEKLY_MODELLING_DATASET | distribution_pct, stockout_days, competitor_ad_spend |

**Channel groups (12 December 2026):** DIM_CHANNEL.model_group merges channels the model cannot estimate on their own (Shopping with PMAX, Display with Video, META_OTHER with Facebook); the modelling dataset has spend and impressions per model group.

**Keys:** 16 foreign keys, each pointing to the primary key of DIM_ZONE, DIM_WEEK or DIM_CHANNEL; checked in SQLite with 0 problems. FACT_MACRO_MONTHLY joins DIM_WEEK on month_start (dashed line: many weeks to one month), because month_start is not unique in DIM_WEEK.

**Relationships:** 1 zone : N rows in every fact table and N festivals; 1 week : N rows in every weekly fact and N festivals; 1 channel : N media rows; N weeks : 1 macro month.

**Not in the simple view (kept in the physical schema):** brand (one brand per model), organic clicks, exchange rates, lift evidence and the source list.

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
    dim_zone ||--o{ ref_lift_evidence : "1:N (optional; zone_id, control_zone_id)"
    dim_week ||--o{ ref_lift_evidence : "1:N (optional; start_week_id, end_week_id)"
    fact_sales_weekly ||--|| mmm_model_weekly : "1:1"
    dim_week {
        integer week_id PK
        date week_start_date
        date month_start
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
    }
    dim_channel {
        integer channel_id PK
        text channel_code
        text channel_group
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
    }
    fact_sales_weekly {
        integer brand_id PK,FK
        integer zone_id PK,FK
        integer week_id PK,FK
        integer orders "SENSITIVE"
        integer units "SENSITIVE"
        real gross_revenue "SENSITIVE"
        real gross_discount "SENSITIVE"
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
        real unemployment_rate_pct
        real consumer_confidence_index
        real retail_sales_volume_index
        real interest_rate_3m_pct
        real fuel_price
        real covid_stringency_index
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
        real unemployment_rate_lag1m
        real consumer_confidence_lag1m
        real retail_sales_index_lag1m
        real interest_rate_3m
        real fuel_price
        real covid_stringency
        integer email_clicks
        integer trend
        real sin_k_cos_k
    }
```

</details>
