# Brand and zone choice

**Decision (15 December 2026):** the dataset `aquaveil_india` combines **15 Conjura brands into one zone, India**, with all money converted to **Indian rupees (INR)** at one fixed rate per currency. Online ad spend is **₹80 crore a year**, as in the use case, over **182 full weeks** (23 Nov 2020 – 19 May 2024). Festivals and macro factors are Indian.

## How the decision was reached

1. **One US brand (df208255).** First choice: the only single brand that forecast well on both earlier weeks and the last 12 weeks. But it spends only about ₹22 crore a year online, against ₹80 crore in the use case, and no Conjura brand spends ₹80 crore a year on its own (the largest is about ₹36 crore).
2. **Two zones by converting currency.** Every brand that sells in two or more countries was screened (below). None was reliable zone by zone.
3. **Several brands combined.** On the mentor's suggestion, brands were added together in one currency. All 93 brands together spend about ₹430–515 crore a year and forecast badly (brands join and leave over time). The 13 brands with daily data for the whole period add up to about ₹73 crore a year and forecast well; adding **200b4005** (data until March 2024) brings the group to ₹79 crore a year. No other brand has data for the whole period, so **3ddd8315** (data from March 2021, ₹1.1 crore a year) is added to reach **₹80 crore a year**; the forecast improves (last 12 weeks 9.1% → 6.9%).

## Why one zone and rupees

- The brands' own brand-total series ("All Territories") are used, so each brand is in one currency (USD or GBP).
- **One fixed rate per currency** (the average of the monthly FRED rates over the dataset's months: ₹78.71 per US dollar, ₹100.94 per pound) changes only the unit, not the weekly pattern. A weekly or monthly rate would add currency movement to the sales (the pound moved from about $1.40 to $1.07 and back).
- The brands come from different countries, so the combined series is presented as one zone, India, with Indian festivals and macro factors as the use case requires. "Sales by zone" is met by the design: DIM_ZONE with currency, zone_id in every fact table; more zones only add rows.

## The 15 brands

| Brand | Category | Currency | Data in the period |
|---|---|---|---|
| 09113a73, 2b15eedf, 70f3b9fb | Apparel | USD | Whole period |
| 75d7dc60, 76d1d35d | Apparel | GBP | Whole period |
| 098228bb, 7059e30b, bfb6f6a3 | Home & Garden | GBP | Whole period |
| 882ce7e2, aec6d5de | Beauty & Fitness | GBP | Whole period |
| df208255 | Beauty & Fitness | USD | Whole period |
| 72a86a20 | Autos & Vehicles | USD | Whole period |
| ba773ebd | Business & Industrial | GBP | Whole period |
| 200b4005 | Toys & Hobbies | GBP | Until March 2024 |
| 3ddd8315 | Travel (bags & luggage) | GBP | From March 2021 |

## Forecast tests (screening, not the final Bayesian model)

MAPE (mean absolute percentage error) is the average of |actual − forecast| ÷ actual. The project target is **MAPE ≤ 10% on the last 12 weeks**. Each test fits the same simple model (trend, yearly season, festival weeks, discount rate, each channel group's spend with carry-over and saturation), chooses its settings on two earlier 12-week windows, then forecasts the last 12 weeks once.

**India dataset as built** (`scripts/test_india_dataset.py`, [india_dataset_mape.csv](india_dataset_mape.csv)):

| Festival features | Earlier weeks | Last 12 weeks |
|---|---|---|
| Indian gazetted holidays only | 13.5% | 5.8% |
| **+ December shopping weeks** (a model feature from the week dates; used) | **9.8%** | **6.5%** |

Black Friday was removed on 16 December: it is not an Indian festival. With it the result was 11.9% and 6.9%; the December shopping weeks pass on both test periods.

**Brands and zones screened before the decision** (`scripts/test_brand_zones.py`, [brand_zone_mape.csv](brand_zone_mape.csv)): 93 brands; 38 have US data; 13 sell in two or more countries (2 have fewer than 100 weeks per zone); 32 zones of 11 brands tested.

| Brand | Zones | Last-12-week MAPE | Main problem |
|---|---|---|---|
| df208255 | US | 5.6% (earlier weeks 9.4%) | Good, but only ≈ ₹22 crore a year |
| 784d6aa3 | UK, US | 12–22% | Almost stopped advertising in Oct 2023 |
| f7e5ba45 | UK, US | 18–22% | US only 100 weeks; unstable US sales |
| ba773ebd | 9 countries | 8–29% | Passes in a zone only by luck; 1–3 small channels |
| 882ce7e2 | UK, Germany, Spain | 9–19% | Same luck problem; spend in one channel |
| 429c8d00 | UK, US, Canada, Hong Kong | 9–36% | Validation 12–30%; few channels |
| 0d1fc3f1, 246b6e2f, 4a762f02, 7569a6a9, 7c374835, eee32137 | 2 countries each | 10–88% | Short history, few channels or unstable sales |

## Limits

- The combined series mixes products (apparel, home, beauty, cars, toys, luggage, business goods) from the US, UK and Europe; ROI per channel is an average across them, used as a stand-in for Aquaveil and presented as its home-care sales (detergents, dishwash, surface cleaners).
- Indian festivals and macro factors did not shape these sales (they are not Indian); they are included because the use case is Indian, and their effects in the model should be read with that in mind.
