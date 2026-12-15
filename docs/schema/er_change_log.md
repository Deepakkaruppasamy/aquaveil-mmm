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

## 13–15 December 2026: dataset built to the final ER

No change to the entities. The week's date is kept only in DIM_WEEK (the modelling dataset joins on week_id). The dataset was built for brand df208255 (one zone: US) after testing every multi-zone brand; see [brand and zone choice](../data/brand_and_zone_choice.md). The [data dictionary](data_dictionary.csv) and [SQL](schema.sql) are generated from the final ER.

**Final:** 11 entities, 81 attributes, 16 foreign keys; `make validate-er` finds 0 problems.
