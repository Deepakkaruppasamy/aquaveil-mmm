# Data by table: present, derived and missing

For every table in the schema, which columns come straight from the Conjura file, which we calculate, which we download from public sources, which are keys, and which have no data. Generated column definitions are in [data_dictionary.csv](data_dictionary.csv); the ER diagram is [er_diagram.png](er_diagram.png).

**How to read this:** **Present** = straight from the Conjura file (daily values summed into weeks). **Derived** = calculated by us. **Download** = real public data, loaded in Objective 3. **Key** = ID numbers we create to link tables. **Mapping** = labels we define. **Not available** = no public data exists.

## Dimension tables

- **dim_week**: *Key:* week_id (YYYYWW, built from the date). *Derived:* week_start_date (Monday of each date), month_start (joins monthly macro data).
- **dim_zone**: *Key:* zone_id. *Present:* source_territory_name (TERRITORY_NAME), currency_code (CURRENCY_CODE). *Derived:* country_code (UK → GB), zone_type (country or brand total).
- **dim_brand**: *Key:* brand_id. *Present:* source_org_id, vertical, subvertical, primary_country_code.
- **dim_channel**: *Key:* channel_id. *Present:* channel_code (from Conjura column names, e.g. META_INSTAGRAM). *Mapping:* channel_group, aquaveil_channel, data_status. **Offline channels are rows here, not columns:** TV (prior_only), Outdoor, Sampling and Quick-commerce (not_available).
- **dim_event**: *Key:* event_id. *Download:* country_code, event_date, event_name, event_type (Nager.Date holidays plus retail events such as Black Friday).

## Bridge and fact tables

- **bridge_week_event**: *Key:* week_id, event_id. *Derived:* built by matching each holiday date to its week.
- **fact_sales_weekly**: *Key:* brand_id, zone_id, week_id. *Present:* orders, units, gross_revenue (ALL_PURCHASES_ORIGINAL_PRICE), **gross_discount (ALL_PURCHASES_GROSS_DISCOUNT): the promotion data**, first_orders and first_net_revenue (new customers). *Derived:* days_covered (days of data in the week, a quality check).
- **fact_media_weekly**: *Key:* brand_id, zone_id, week_id, channel_id. *Present:* spend, impressions and clicks for 9 digital channels. *Not available:* weekly spend for TV, outdoor, sampling and quick-commerce (no rows).
- **fact_organic_weekly**: *Key:* brand_id, zone_id, week_id. *Present:* email, branded search, direct, organic search, referral and other clicks.
- **fact_distribution_weekly**: *Key:* brand_id, zone_id, week_id. *Not available:* numeric_distribution_pct, weighted_distribution_pct (online-only brands; no public data).
- **fact_competitor_weekly**: *Key:* brand_id, week_id. *Download:* country_code, competitor_term, search_interest_index (Google Trends).
- **fact_macro_monthly**: *Download:* country_code, month_start, cpi_index, unemployment_rate_pct, consumer_confidence_index, retail_sales_volume_index, interest_rate_3m_pct (OECD); fuel_price (US EIA / UK); covid_stringency_index (OxCGRT).

## Reference tables

- **ref_fx_rate**: *Download:* currency_code, reporting_currency, rate (ECB). *Derived:* period_start, period_end.
- **ref_lift_evidence**: *Key:* evidence_id, channel_id, brand_id, zone_id, control_zone_id, start_week_id, end_week_id. *Download:* published results (Gordon 2019 for Meta; Shapiro 2021 as the TV prior). *Derived:* natural experiments from channel pauses in Conjura spend. Values: metric, value_low, value_mid, value_high, evidence_type, use.
- **dim_source**: *Mapping (design list):* source_id, source_name, url, licence, native_grain, refresh.

## Model table: mmm_model_weekly

All 19 non-key columns are derived.

| Column | How it is calculated | From |
|------------------------------|------------------------------------------|----------------------|
| net_revenue | gross_revenue − gross_discount | Sales (present) |
| spend_\<channel\> | One column per channel (pivot) | Media (present) |
| impressions_\<channel\> | One column per channel (pivot) | Media (present) |
| avg_selling_price | net_revenue ÷ units | Sales (present) |
| discount_rate (promotion) | gross_discount ÷ gross_revenue | Sales (present) |
| holiday_flag | 1 if a holiday falls in the week | Holidays (download) |
| pre_holiday_flag | 1 in the week before Christmas | Holidays (download) |
| black_friday_flag | 1 in Black Friday week | Holidays (download) |
| competitor_index | Average search score that week | Google Trends (download) |
| cpi_index_lag1m | Last month's CPI | OECD (download) |
| unemployment_rate_lag1m | Last month's unemployment | OECD (download) |
| consumer_confidence_lag1m | Last month's confidence | OECD (download) |
| retail_sales_index_lag1m | Last month's retail sales | OECD (download) |
| interest_rate_3m | Same month's rate | OECD (download) |
| fuel_price | Same month's price | EIA / UK (download) |
| covid_stringency | Same month's average | OxCGRT (download) |
| email_clicks | Copied as it is | Organic (present) |
| trend | Week number 1, 2, 3… | Dates |
| sin_k, cos_k | Yearly seasonality waves from week of year | Dates |

Adstock (carry-over) and saturation are not stored. The model estimates them from weekly spend.

## Brief items with partial or no data

| Brief item | Status | Where in the schema |
|------------------------------|--------------------------------------------|------------------------------|
| Promotion (discounts) | **Present** → discount_rate **derived** | fact_sales_weekly, mmm_model_weekly |
| Other promotion types (display, leaflets, Buy-2-Get-1, trade deals) | **Not available**; only money discounts are recorded | Could be one extra column in fact_sales_weekly |
| TV | **Not available** as weekly data; research prior used in the planner only | dim_channel row; ref_lift_evidence |
| Outdoor, sampling, quick-commerce | **Not available** | dim_channel rows (seed rows added in Objective 3) |
| Distribution | **Not available** (online brand) | fact_distribution_weekly (empty) |

None of these affect the success criteria: the baseline MAPE is already 7.4%, lift checks use natural experiments and the Facebook study, and the planner works across the real digital channels. With real Aquaveil data, each one plugs into its ready place without redesigning.

## Totals

**116 columns:** 22 present · 24 derived · 21 download + 6 from published studies · 32 keys · 9 mapping or design · 2 not available (distribution), plus 4 offline channels with no data.
