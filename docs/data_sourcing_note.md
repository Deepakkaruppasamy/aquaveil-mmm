# Data-sourcing note

**Objective 2 · 2 December 2026 · updated 15 December 2026 (final dataset)**

The dataset uses **one real main source, Conjura**, joined with **public data** by week and country, and **synthetic data** for what no public source has. As the mentor instructed, missing data is generated to behave like real-time data, with patterns and random disturbances (noise).

No public dataset has weekly sales *and* media spend for an Indian FMCG brand, because that data is commercially sensitive. Aquaveil is fictional, so Conjura's columns are mapped to the Aquaveil ER diagram ([design doc](schema/schema_and_data_design.md)).

## 1. Sources used

| Source | What it provides | Licence / access | Size and time span | Joined by |
|---|---|---|---|---|
| [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841) (Anthony Anderson, Figshare, v3, 3 Jun 2024) | Orders, units, sales before discount, discounts; spend and impressions for 9 online channels | CC BY 4.0 | 132,759 rows × 50 columns, 36.7 MB; daily, 21 Jul 2019 – 2 Jun 2024; 93 brands, 143 brand-territory series | Base table |
| [FRED](https://fred.stlouisfed.org) (Federal Reserve Bank of St. Louis) | Monthly CPI (CPIAUCSL), unemployment (UNRATE), University of Michigan consumer sentiment (UMCSENT), retail sales (RSAFS), 3-month interest rate (IR3TIB01USM156N), weekly petrol price (GASREGW) | Public; source agencies BLS, Census, OECD, EIA, University of Michigan | US, Sep 2020 – May 2024 | Month → week, country |
| [Oxford COVID-19 Government Response Tracker](https://ourworldindata.org/covid-stringency-index), via Our World in Data | Daily COVID stringency index (0–100), averaged to months; 0 from 2023 | CC BY 4.0 | Country, 2020–2022 | Month → week, country |
| Official holiday rules (US federal holidays, 5 U.S.C. 6103) | 11 federal holidays and 5 retail events (Valentine's Day, Mother's Day, Father's Day, Black Friday, Cyber Monday), calculated from their date rules | Public law | Any year | Week + country |
| [UK bank holidays](https://www.gov.uk/bank-holidays) and [UK weekly road fuel prices](https://www.gov.uk/government/statistics/weekly-road-fuel-prices) | Holidays and fuel for UK zones (same code, used when a brand has a UK zone) | Open Government Licence | UK | Week / month, country |
| Synthetic (`src/data/generate_synthetic.py`) | Offline media (TV, outdoor, sampling), distribution, stock-outs, competitors, list price, promotion type | Generated; fixed seed | Same weeks as the brand | Zone × week |

How the synthetic data is generated: [synthetic data assumptions](data/synthetic_data_assumptions.md).

## 2. Dataset check (Conjura)

| Check | Result |
|---|---|
| Brands and series | 93 brands; 143 series; 38 brands with US data; 13 brands split by country (18 countries) |
| History per series | 64–250 weeks (median about 125); 91 of 143 have at least 2 years |
| Currencies | 14; each brand reports in its own currency |
| Duplicates, date gaps, negative values | None |
| Blank media cells | Read as channel not running; set to 0 |
| Closest to home care | One "Cleaning" brand, but only 97 weeks |
| **Brand used** | **df208255 (Face & Body Care), one zone (US), USD, 182 full weeks (23 Nov 2020 – 19 May 2024), 8 active online channels** |

**Why df208255 and one zone.** The first candidate was a UK + US brand, and a two-zone dataset (UK converted to USD at one fixed rate) was tested. Every Conjura brand with two or more zones (11 brands, 32 zones) was screened with the same forecast model: none reaches the target MAPE ≤ 10% on both earlier weeks and the last 12 weeks. df208255 does (9.4% and 5.6%). "Sales by zone" is met by the design (zone × week grain, zone_id in every fact table); more zones only add rows. Details: [brand and zone choice](data/brand_and_zone_choice.md).

## 3. Mapping to the ER diagram

| Use case needs | Source | Status |
|---|---|---|
| Sales by zone | Conjura (primary territory = zone) | Real |
| Media spend and impressions, online | Conjura: 8 active online channels in 5 model groups | Real |
| Media spend and impressions, offline (TV, outdoor, sampling) | Generated: random campaign bursts, AR(1) noise, assumed costs | Synthetic |
| Price and promotions | Conjura: discount rate, selling price, unit value; generated list price and promotion type | Real + synthetic |
| Distribution and stock-outs | Generated: stable level, noise, rare listing changes, supply shocks | Synthetic |
| Competitor activity | Generated: three fictional rivals | Synthetic |
| Festival calendar | Official holiday rules | Real |
| Macro factors | FRED, Oxford COVID tracker (previous or same month) | Real |
| Lift test (ROI check) | Natural experiment in Conjura: Meta switch-on of brand f7e5ba, UK as control: iROAS 1.86 (90% range −1.28 to 4.99) | Real |

## 4. Considered and not used

| Source | Why not used |
|---|---|
| [Nager.Date](https://date.nager.at) holiday API | Same federal holidays as the official rules; the rules also add retail events and need no download |
| OECD consumer confidence | US series ends January 2024; the University of Michigan index covers the full period |
| Google Trends for competitors | Conjura brands are anonymous, so their real competitors cannot be named; competitors are synthetic instead |
| ECB exchange rates | Not needed: the dataset has one zone in USD |
| [Meta Robyn sample data](https://github.com/facebookexperimental/Robyn), Google Meridian and PyMC-Marketing samples | Fully simulated |
| [Nielsen Retail Scanner and Ad Intel](https://www.chicagobooth.edu/research/kilts/research-data/nielsen-ad-intel) | Restricted to registered researchers; the licence forbids publishing, so it cannot go in GitHub or the dashboard |
| [Dominick's Finer Foods](https://chicagobooth.edu/research/kilts/datasets/dominicks) | Old Chicago grocery data with no media spend and none of our brands; cannot be merged |
| [Walmart M5](https://www.kaggle.com/c/m5-forecasting-accuracy) | No media spend |
| DT Mart / ElecKart (Kaggle) | Media is monthly; 1 year; origin unclear |
| "Advertising" dataset (*An Introduction to Statistical Learning*) | No dates, brand or country; MMM needs weekly data |
| BARC India weekly rankings | Top 10 brands only, no sales |
| Published experiments ([Gordon et al. 2019](https://doi.org/10.1287/mksc.2018.1135), [Shapiro et al. 2021](https://doi.org/10.3982/ECTA17674)) | Kept as references for priors in the model (Objective 5), not as data |

## 5. Search for missing data (4 Dec 2026) and decision (12 Dec 2026)

The use case asks for TV, outdoor, sampling, distribution and promotion data. Conjura has only online sales and digital media, so real datasets were checked first. A dataset had to be real, open to a student, allowed in a public GitHub repo, and joinable on the same brand (or country) and weeks.

| Missing item | Datasets checked | Result |
|---|---|---|
| TV spend | Nielsen Ad Intel; "Advertising" (Kaggle) | Restricted access; textbook data with no dates or brand |
| Distribution, in-store promotion | NielsenIQ Retail Scanner; Dominick's Finer Foods | Restricted access; Dominick's cannot join Conjura |
| Outdoor, sampling | None found | Agencies and platforms keep this data private |

Conjura's brands are anonymous, so outside brand-level data cannot be linked to them; only country-level data (macro factors, holidays) can be joined.

**Decision (mentor, 12 December):** generate the missing data synthetically, like real-time data with patterns and noise. Safeguards: real sales are never changed; synthetic series have random timing and are redrawn if they line up with sales, trend, festivals or season (largest link 0.18); they are labelled S in the ER diagram; the model is reported with and without them.

## 6. Gaps

- **One zone (US).** Sales by zone is met by the design; the code builds any number of zones.
- **Synthetic drivers are not measured data.** Offline media, distribution, competitors, list price and promotion type are generated, so their effects in the model are not real results.
- **Not Indian or FMCG data.** The design stays India-framed; Conjura is the real stand-in.
- **One lift test.** The Meta natural experiment comes from another brand (f7e5ba); no planned experiments are available.
