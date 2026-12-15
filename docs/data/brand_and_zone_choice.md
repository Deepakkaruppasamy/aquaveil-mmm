# Brand and zone choice

**Decision:** the main model uses brand **df208255** (Face & Body Care, US, USD): one real zone, 182 full weeks (23 Nov 2020 – 19 May 2024).

## Why this was tested

The project's main measurable goal is **MAPE ≤ 10% on the last 12 weeks**. MAPE (mean absolute percentage error) is the average of |actual − forecast| ÷ actual over the 12 holdout weeks. A model can only be as accurate as the data allows, so every candidate brand was screened before building the Bayesian model.

A two-zone model (UK + US) was planned by converting all money to USD. Converting at **one fixed average rate** only changes the unit, not the weekly pattern, so the conversion itself works. A weekly or monthly rate was rejected: the pound moved from about $1.40 (2021) to $1.07 (September 2022), which would add currency movement to the sales.

## How the test works

`scripts/test_brand_zones.py` fits the same simple model to every zone of every Conjura brand that sells in two or more countries (zones with at least 100 full weeks), and to df208255:

- trend, three yearly season waves, Black Friday and Christmas weeks, discount rate, and each channel group's spend with carry-over and saturation;
- settings chosen on two earlier 12-week windows (validation), never on the last 12 weeks;
- the last 12 weeks forecast once (holdout).

A zone is reliable only if it is good on **both** validation and holdout. Results: [brand_zone_mape.csv](brand_zone_mape.csv). This is a screening test, not the final Bayesian model.

## Results

93 brands in Conjura; 38 have US data; 13 sell in two or more countries (2 have fewer than 100 weeks per zone). **32 zones of 11 brands** were tested.

| Brand | Zones | Holdout MAPE | Main problem |
|---|---|---|---|
| **df208255** | **US** | **5.6% (validation 9.4%)** | **None: good on both** |
| 784d6aa3 | UK, US | 12–22% | Almost stopped advertising in Oct 2023; sales pattern changed |
| f7e5ba45 | UK, US | 18–22% | US only 100 weeks; unstable US sales |
| ba773ebd | 9 countries | 8–29% | Passes in a zone only by luck (validation 16–32%); 1–3 small channels |
| 882ce7e2 | UK, Germany, Spain | 9–19% | Same luck problem; spend in one channel |
| 429c8d00 | UK, US, Canada, Hong Kong | 9–36% | Validation 12–30%; few channels |
| 0d1fc3f1, 246b6e2f, 4a762f02, 7569a6a9, 7c374835, eee32137 | 2 countries each | 10–88% | Short history, few channels or unstable sales |

Total sales across zones (converted to USD at fixed rates) were also checked. Some totals pass on the holdout (best: ba773ebd UK + France + Canada, 6.2%), but they miss by 15–18% on validation and the zones had to be picked by result.

**Only df208255 is reliable.** "Sales by zone" in the use case is met by the design: DIM_ZONE with currency, zone_id in every fact table, zone × week grain. The same code has built real UK + US tables for f7e5ba45 (`make dataset DATA_BRAND=f7e5ba`), so adding zones means adding rows, not changing tables.
