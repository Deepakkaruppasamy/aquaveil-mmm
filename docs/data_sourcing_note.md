# Data-sourcing note

**Objective 2 · 2 December 2026 · Real data only**

The project uses **one real main dataset, Conjura**. Public data is joined to it by week and country, and published experiments serve as benchmarks.

No public dataset has weekly sales *and* media spend for an Indian FMCG brand, because that data is commercially sensitive. Aquaveil is fictional, so Conjura's columns are mapped to the Aquaveil schema (see [`schema/schema_and_data_design.md`](schema/schema_and_data_design.md)).

## 1. Selected sources

| Source | What it provides | Licence / access | Size and time span | Joined by |
|---|---|---|---|---|
| [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841) (Anthony Anderson, Figshare, v3, 3 Jun 2024) | Orders, units, original price, gross discount; spend, clicks and impressions for 9 digital channels; organic clicks | CC BY 4.0 | 132,759 rows × 50 columns, 36.7 MB; daily, 21 Jul 2019 – 2 Jun 2024; 93 brands, 143 brand-territory series | Base table |
| [Nager.Date](https://date.nager.at) | Public holidays | Free API | Many countries, any year | Week + country |
| [OECD Data Explorer](https://data-explorer.oecd.org) (Main Economic Indicators) | Monthly CPI, unemployment rate, consumer confidence, retail trade volume, 3-month interest rate | Free open data | OECD countries | Month → week, country |
| [Oxford COVID-19 Government Response Tracker](https://github.com/OxCGRT/covid-policy-dataset) | Daily COVID stringency index (0–100) | CC BY 4.0 | 180+ countries, 1 Jan 2020 – 31 Dec 2022 | Month → week, country |
| [US EIA gasoline prices](https://www.eia.gov/petroleum/gasdiesel/) / [UK weekly road fuel prices](https://www.gov.uk/government/statistics/weekly-road-fuel-prices) | Retail fuel prices | US public domain / UK Open Government Licence | Weekly, US / UK | Month → week, country |
| [Google Trends](https://trends.google.com) | Competitor and category search interest (0–100) | Google terms | Weekly, by country | Week + country |
| [ECB reference rates](https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html) | Exchange rates (fixed period average) | Free with attribution | Daily | Currency |
| [Gordon et al. 2019](https://doi.org/10.1287/mksc.2018.1135) | Real Facebook lift experiments | Journal article | 15 US experiments | Benchmark for Meta ROI |
| [Shapiro et al. 2021](https://doi.org/10.3982/ECTA17674) | Real TV advertising effects | Journal article | 288 consumer goods brands | Prior for TV |

## 2. Dataset check (Conjura)

| Check | Result |
|---|---|
| Brands and series | 93 brands; 143 series; 13 brands split by country (18 countries) |
| History per series | 64–250 weeks (median about 125); 91 of 143 have at least 2 years |
| Currencies | 14; each brand reports in its own currency |
| Duplicates, date gaps, negative values | None |
| Blank media cells | Read as channel not running; set to 0 |
| Missing industry label | 8,110 rows |
| Closest to home care | One "Cleaning" brand, but only 97 weeks |
| Candidate brand | Home & Interior Decor: UK and US zones, 156 weeks, 5 active channels |

## 3. Mapping to the schema

| Brief needs | Source | Status |
|---|---|---|
| Sales by zone | Conjura (territory = zone) | Real |
| Media spend and impressions | Conjura: 9 digital channels | Real |
| Price and promotions | Conjura: net revenue ÷ units; gross discount ÷ original price | Real (derived) |
| Festival calendar | Nager.Date + retail events (e.g. Black Friday) | Real |
| Macro factors | OECD (CPI, unemployment, consumer confidence, retail sales, interest rate), fuel prices, COVID stringency | Real |
| Competitor activity | Google Trends | Real (proxy) |
| TV | Shapiro 2021 as a prior (planner only) | Real research |
| Lift tests | Channel pauses in Conjura (natural experiments) + Gordon 2019 | Real |
| Outdoor, sampling, quick-commerce media | No public source | **Not available** |
| Distribution | Brands sell online only | **Not applicable** |

## 4. Considered and not used

| Source | Why not used |
|---|---|
| [Meta Robyn sample data](https://github.com/facebookexperimental/Robyn) | Simulated |
| Google Meridian and PyMC-Marketing samples | Simulated |
| [Nielsen Retail Scanner and Ad Intel](https://www.chicagobooth.edu/research/kilts/research-data/nielsen-ad-intel) | Restricted to registered faculty, PhD students and post-docs; the licence forbids sharing or publishing, so it cannot go in GitHub or the dashboard |
| [Dominick's Finer Foods](https://chicagobooth.edu/research/kilts/datasets/dominicks) | Real laundry and dish detergent sales, price and deal codes (free for academic use), but old Chicago grocery data with no media spend and none of our brands; cannot be merged. Possible side study on promotion and distribution, subject to mentor approval |
| [Walmart M5](https://www.kaggle.com/c/m5-forecasting-accuracy) | No media spend |
| DT Mart / ElecKart (Kaggle) | Media is monthly; 1 year; origin unclear |
| "Advertising" dataset (*An Introduction to Statistical Learning*; copies on Kaggle and Hugging Face) | TV, radio, newspaper and sales for 200 markets, but no dates, brand or country and an unknown source; MMM needs weekly data |
| BARC India weekly rankings | Top 10 brands only, no sales; India context only |

## 5. Gaps

- **No offline media** (TV, outdoor, sampling) and **no marketplace or quick-commerce ads** in any real public dataset.
- **No planned lift tests.** Channel pauses in the data and published experiments are used instead.
- **Not Indian or FMCG data.** The design stays India-framed; Conjura is the real stand-in.

## 6. Search for missing data (4 Dec 2026)

**Why:** the brief asks for TV, outdoor, sampling, quick-commerce, distribution and promotion data. Conjura has only online sales and digital media (Google, Meta, TikTok), so before marking these as not available, real datasets were checked.

**Rule for adding a dataset:** it must be real, open to a student, allowed in a public GitHub repo, and joinable to our data on the same brand (or country) and the same weeks.

| Missing item | Datasets checked | Result |
|---|---|---|
| TV spend | Nielsen Ad Intel; "Advertising" (Kaggle) | Not added: restricted access; textbook data with no dates or brand |
| Distribution, in-store promotion | NielsenIQ Retail Scanner; Dominick's Finer Foods | Not added: restricted access; Dominick's cannot join Conjura (other brands, stores, years, no media) |
| Outdoor, sampling, quick-commerce | None found | Agencies and platforms keep this data private |

**Why nothing can be merged:** Conjura's brands are anonymous, so outside brand-level data cannot be linked to them. Only country-level data (macro factors, holidays, search trends) can be joined, and that is already in the schema.

**Decision:** these items stay in the schema, labelled *not available*. TV uses the Shapiro 2021 prior in the planner only. Dominick's is noted as an optional side study for promotion and distribution effects, to be decided with the mentor. None of these gaps affects the success criteria (MAPE, convergence, lift check, planner); in a real project, the client or its agency supplies this data.

