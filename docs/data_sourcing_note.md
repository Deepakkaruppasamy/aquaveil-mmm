# Data-sourcing note

**Objective 2 · 2 December 2026 · updated 15 December 2026 (India dataset)**

The dataset uses **one real main source, Conjura**: 14 of its brands are combined into one zone, **India**, with all money converted to **rupees** at fixed rates. **Indian public data** (festivals and macro factors) is joined by week and month, and **synthetic data** fills what no public source has. As the mentor instructed, missing data is generated to behave like real-time data, with patterns and random disturbances (noise).

No public dataset has weekly sales *and* media spend for an Indian FMCG brand, because that data is commercially sensitive. Aquaveil is fictional, so Conjura's columns are mapped to the Aquaveil ER diagram ([design doc](schema/schema_and_data_design.md)).

## 1. Sources used

| Source | What it provides | Licence / access | Period | Joined by |
|---|---|---|---|---|
| [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841) (Anthony Anderson, Figshare, v3, 3 Jun 2024) | Orders, units, sales before discount, discounts; spend and impressions for 9 online channels, for 15 brands | CC BY 4.0 | Daily; 23 Nov 2020 – 19 May 2024 used | Base table |
| [FRED](https://fred.stlouisfed.org) exchange rates DEXINUS, DEXUSUK | Rupees per US dollar and dollars per pound; the averages give the fixed rates ₹78.71 per $ and ₹100.94 per £ | Public | Monthly, Nov 2020 – May 2024 | Currency |
| Government of India gazetted holidays (DoPT lists for Delhi, 2020–2024; 2024 also in the Gazette of India) | 59 holidays: Diwali, Holi, Dussehra, Id-ul-Fitr, Christmas, Republic Day and others | Public | 2020–2024 | Week |
| [FRED](https://fred.stlouisfed.org): INDCPIALLMINMEI, INDIR3TIB01STM (OECD) | India consumer price index (2015 = 100); 3-month interbank rate | Public | Monthly | Month → week |
| PLFS quarterly bulletins (MoSPI) | Urban unemployment rate, age 15+ | Public | Quarterly, Jul 2020 – Jun 2024 | Quarter → month → week |
| RBI Consumer Confidence Survey | Current situation index | Public | Every two months, Sep 2020 – May 2024 | Survey round → month → week |
| PPAC (via Parliament answers) | Petrol price at Delhi: official prices from December 2021; yearly averages | Public | 2020-21 to 2023-24 | Month → week |
| [Oxford COVID-19 Government Response Tracker](https://ourworldindata.org/covid-stringency-index), via Our World in Data | Daily COVID stringency index for India, averaged to months; 0 from 2023 | CC BY 4.0 | 2020–2022 | Month → week |
| Synthetic (`src/data/generate_synthetic.py`) | Offline media (TV, outdoor, sampling), distribution, stock-outs, competitors, list price, promotion type, retail sales index, petrol before December 2021 | Generated; fixed seed | Same weeks | Zone × week / month |

`scripts/download_external.py` downloads the FRED and COVID files; `scripts/india_reference_data.py` writes the tables compiled from the official Indian releases (holidays, PLFS, RBI, PPAC), with the source on every row. How the synthetic data is generated: [synthetic data assumptions](data/synthetic_data_assumptions.md).

## 2. Dataset check (Conjura)

| Check | Result |
|---|---|
| Brands and series | 93 brands; 143 series; 38 brands with US data; 13 brands split by country (18 countries) |
| History per series | 64–250 weeks (median about 125); 91 of 143 have at least 2 years |
| Currencies | 14; each brand reports in its own currency |
| Duplicates, date gaps, negative values | None |
| Blank media cells | Read as channel not running; set to 0 |
| Closest to home care | One "Cleaning" brand, but only 97 weeks |
| Largest single brand | About ₹36 crore a year of ad spend; none reaches the use case's ₹80 crore |
| **Dataset used** | **15 brands combined (13 with daily data for the whole period + 200b4005 + 3ddd8315), one zone India, INR: 182 full weeks, online ad spend ₹80 crore a year, net sales ≈ ₹1,252 crore a year** |

**Why this dataset.** The use case describes an Indian brand spending about ₹80 crore a year on ads. A single US brand (df208255) forecast well but spends only about ₹22 crore a year. Brands that sell in two or more countries could not be forecast reliably zone by zone. Following the mentor, brands were combined in one currency: the 15 brands reach ₹80 crore a year and meet the MAPE target in screening (6.5% on the last 12 weeks, 9.8% on earlier weeks). Details: [brand and zone choice](data/brand_and_zone_choice.md).

## 3. Mapping to the ER diagram

| Use case needs | Source | Status |
|---|---|---|
| Sales by zone | Conjura, 15 brands summed, zone India | Real (converted to INR) |
| Media spend and impressions, online | Conjura: 8 active online channels in 6 model groups (PMAX, a campaign type, is its own group) | Real (converted to INR) |
| Media spend and impressions, offline (TV, outdoor, sampling) | Generated: campaigns before every Indian festival, largest in Diwali week, and small random bursts, AR(1) noise, assumed Indian costs | Synthetic |
| Price and promotions | Conjura: discount rate, selling price, unit value; generated list price and promotion type | Real + synthetic |
| Distribution and stock-outs | Generated: stable level, noise, rare listing changes, supply shocks | Synthetic |
| Competitor activity | Generated: three fictional rivals | Synthetic |
| Sales by outlet type (kirana, supermarket, quick-commerce) | Generated shares of the real weekly sales, anchored to Indian FMCG channel figures (NielsenIQ; company quick-commerce shares) | Synthetic split of real sales |
| Festival calendar | Government of India gazetted holidays | Real |
| Macro factors | CPI, interest rate (OECD), unemployment (PLFS), consumer confidence (RBI), COVID (Oxford); petrol (PPAC from Dec 2021) | Real; retail sales and earlier petrol synthetic |
| Lift test (ROI check) | Natural experiment in Conjura: Meta switch-on of brand f7e5ba, UK as control: iROAS 1.86 (90% range −1.28 to 4.99) | Real |

How the use case's names map to the dataset:

| Use case | In the dataset |
|---|---|
| Detergents, dishwash and surface cleaners | Sales of 15 Conjura brands (apparel, home, beauty and others), presented as Aquaveil home-care sales |
| TV, outdoor hoardings, product sampling | TV, OUTDOOR, SAMPLING (synthetic) |
| YouTube | GOOGLE_VIDEO (Google Ads video campaigns run mainly on YouTube) |
| Instagram | META_INSTAGRAM |
| Retail media on marketplaces and quick-commerce apps | GOOGLE_SHOPPING + GOOGLE_PMAX (product ads; stand-in) |
| Kirana stores, supermarkets, quick-commerce apps | DIM_OUTLET + FACT_OUTLET_SALES (synthetic split of the real sales) |

## 4. Considered and not used

| Source | Why not used |
|---|---|
| A single Conjura brand | Largest is about ₹36 crore a year of ad spend; the only reliable one (df208255) about ₹22 crore |
| All 93 Conjura brands combined | About ₹430–515 crore a year; brands join and leave over time, so the total does not forecast well |
| Monthly or weekly exchange rates | Add currency movement to sales; one fixed rate per currency is used |
| India retail sales | No official monthly index; generated instead |
| Monthly petrol prices before December 2021 | Changed daily; no free official monthly series; generated, anchored to official yearly averages |
| July 2023 consumer confidence | Value not stated in the RBI release text ("a shade lower" than May); May's value carried forward |
| [Meta Robyn sample data](https://github.com/facebookexperimental/Robyn), Google Meridian and PyMC-Marketing samples | Fully simulated |
| [Nielsen Retail Scanner and Ad Intel](https://www.chicagobooth.edu/research/kilts/research-data/nielsen-ad-intel) | Restricted to registered researchers; the licence forbids publishing, so it cannot go in GitHub or the dashboard |
| [Dominick's Finer Foods](https://chicagobooth.edu/research/kilts/datasets/dominicks) | Old Chicago grocery data with no media spend; cannot be merged |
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

**Decision (mentor, 28 December):** sales follow an Indian season. The Black Friday peak of the source brands was moved before Diwali and made smaller, together with the online ads; its size is an assumption ([indian_season.md](data/indian_season.md)). **Update (mentor, 31 December):** the peak is in Diwali week, festivals count for the week in which people shop for them, and festive weeks have offers. **Update (2 January):** festival weeks below a normal week were raised, with online ads by the same factor, and the offline ads rise before small festivals too.

**Decision (mentor, 12 December):** generate the missing data synthetically, like real-time data with patterns and noise. Safeguards: the synthetic step never changes sales; synthetic series have random timing and are redrawn if they line up with sales, trend, festivals or season (largest link 0.24); they are labelled S in the ER diagram; the model is reported with and without them.
