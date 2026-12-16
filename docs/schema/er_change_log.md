# ER diagram change log

How the design moved from the first detailed schema to the [final ER diagram](er_diagram_simple.png). Every change is in the Git history of `src/schema/er_simple.py`.

## 3 December 2026: first detailed schema

16 tables and 116 columns at a brand × zone × week grain, built around a UK + US candidate brand. Data with no public source (distribution, outdoor, sampling, quick-commerce) was kept in the schema and marked "not available". Files: [earlier/](earlier/).

## 4 December 2026: first mentor review

| Change | Why |
|---|---|
| 10 duplicate columns removed (e.g. net revenue, ISO year and week, week end date) | Each value is stored or calculated once |
| 6 macro factors added (unemployment, consumer confidence, retail sales, interest rate, fuel price, COVID stringency) | Macro factors named in Objective 1 |

Diagram of these changes: [earlier/er_changes.png](earlier/er_changes.png).

## 10–11 December 2026: second mentor review, simple ER following Objective 1

| Change | Why |
|---|---|
| New simple logical ER: 11 entities, one per item of Objective 1 (sales by zone, media, price and promotions, distribution, competitors, festivals, macro factors, modelling dataset) | Mentor: keep the ER simple and follow the use case |
| Source code on every attribute: D direct, E derived, J joined public data, M missing | Shows where each value comes from and what is missing |
| Business-rule attribute (data_status) removed | Not part of the data |
| gross_sales and net_sales added to weekly sales, with sales_id | Mentor: the sales table needs sales attributes and its own ID |
| Every table given its own ID as primary key (e.g. price_promotion_id, media_id) | Mentor: one key style for every table |
| week_of_year, month_of_year and quarter added to DIM_WEEK | Seasonality |
| A last-week discount (promotion lag) was tried and removed | Lags are calculated in the model, not stored |

## 12 December 2026: third mentor review, online and offline channels

| Change | Before | After | Why |
|---|---|---|---|
| media_type in DIM_CHANNEL | No online/offline split | Online (9 Conjura channels) / Offline (TV, OUTDOOR, SAMPLING) | Mentor: the use case has online and offline channels; no separate table |
| Missing attributes | 12 attributes marked M | Marked S (synthetic) | Mentor: missing data can be generated like real-time data with noise and disturbances |
| FACT_MEDIA spend and impressions | D | D/S | Online rows real, offline rows synthetic |
| model_group in DIM_CHANNEL | 9 separate online channels | 5 online groups + 3 offline | Sparse or overlapping channels cannot be estimated alone |
| avg_unit_value in FACT_PRICE_PROMOTION | Only avg_selling_price | avg_unit_value = gross_sales ÷ units | avg_selling_price moved 97% with the product mix |
| Modelling dataset price | avg_selling_price | avg_unit_value + discount_rate | Separates product mix from price and promotion |
| Modelling dataset media | spend\_\<channel\> | spend\_\<model_group\> | Uses the channel groups |
| Legend | D, E, J, M | D, E, J, S, D/S | Matches the sources |

## 13–14 December 2026: dataset built to the final ER

No change to the entities. The week's date is kept only in DIM_WEEK (the modelling dataset joins on week_id). The first build used brand df208255 (one zone: US, USD).

## 15 December 2026: India dataset (mentor review)

The use case describes an Indian brand spending about ₹80 crore a year; one US brand spends about ₹22 crore. On the mentor's advice, 15 Conjura brands are combined and converted to rupees, with Indian festivals and macro factors. Details: [brand and zone choice](../data/brand_and_zone_choice.md).

| Change | Before | After | Why |
|---|---|---|---|
| DIM_ZONE zone_name, currency_code | D (US, USD from Conjura) | E (defined: India, INR) | 15 brands combined into one Indian zone |
| Money columns | USD | INR at fixed rates (₹78.71 per $, ₹100.94 per £) | One currency; a fixed rate keeps the weekly pattern |
| DIM_FESTIVAL | US federal holidays and retail events | Indian gazetted holidays + Black Friday (removed on 16 Dec, see below) | Indian use case |
| FACT_MACRO_MONTHLY sources | US series (FRED) | Indian: OECD CPI and 3-month rate, PLFS unemployment, RBI consumer confidence, PPAC petrol, Oxford COVID | Indian use case |
| retail_sales_index | J | S | No official monthly retail sales index in India |
| fuel_price | J | J/S (new code) | Official petrol prices from December 2021; earlier months generated |

The [data dictionary](data_dictionary.csv) and [SQL](schema.sql) are generated from the final ER.

## 15 December 2026: outlet types

The use case says Aquaveil sells through kirana stores, supermarkets and quick-commerce apps. Conjura has no sales by outlet, so the real weekly net sales are split by outlet type with generated shares.

| Change | Before | After | Why |
|---|---|---|---|
| DIM_OUTLET | – | New: outlet_id, outlet_name, trade_type (3 rows) | The use case's outlet types |
| FACT_OUTLET_SALES | – | New: zone × week × outlet type; sales_share (S), net_sales (E) | Sales by outlet type; the three rows add up to FACT_WEEKLY_SALES.net_sales |
| Foreign keys | 16 | 19 (zone, week and outlet in FACT_OUTLET_SALES) | |

The modelling dataset is unchanged: the model uses total weekly sales.

## 16 December 2026: Black Friday removed

DIM_FESTIVAL keeps only the Government of India gazetted holidays (63 → 59 rows; 51 festival weeks). Black Friday is not an Indian festival. The year-end shopping peak is handled in the model by a December shopping-weeks feature worked out from the week dates (no new data). Screening MAPE: 9.8% on earlier weeks, 6.5% on the last 12 weeks.

**Final:** 13 entities, 90 attributes, 19 foreign keys; `make validate-er` finds 0 problems.
