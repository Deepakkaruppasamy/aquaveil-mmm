# EDA findings (Phase 4)

Notebook: [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb), runs in VS Code or [Google Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/01_eda.ipynb) ([setup](../../README.md#running-the-notebooks)). Script (no notebook): [`src/eda/run_eda.py`](../../src/eda/run_eda.py), run with `make eda` or `python src/eda/run_eda.py`; it makes the same 10 charts and saves the tables to [`tables/`](tables/). Data: `aquaveil_india` (15 Conjura brands, zone India, INR, 182 weeks, 23 Nov 2020 – 19 May 2024). Channels marked * and the outlet split are synthetic.

**The season is adjusted (28 Dec, updated 2 Jan):** the Black Friday peak of the source brands was moved to Diwali week and made smaller, festival weeks below a normal week were raised, and festive weeks got offers ([details](../data/indian_season.md)). The size of these changes is our assumption, not a finding. Each festival counts for the week with most of the 7 days up to it, because people shop before a festival.

## The 10 insights for the use case and the model

Numbered by importance (1 = most important); the script, notebook, charts and tables use the same numbers.

| # | Question | Finding | Decision for the model or the planner | Chart |
|---|---|---|---|---|
| 1 | **Agency Claims:** why do agency ROI claims add up to more than the real effect? | Crediting each channel with the sales of its high-spend weeks, the channels together claim **about 40% of all sales**; Display + Video claims 12% with 1% of spend. The claims mostly show which channels grew together with sales. **PMax** (13% of spend) is a campaign type, so it is in the table (15%) but not in the chart or the total. | Estimate all channels **together**, with trend, season and price controls. | [01](figures/01_agency_claims.png) |
| 2 | **Seasonality:** how strong is the Diwali season? | Diwali week is **1.3× (2021), 1.5× (2022) and 1.5× (2023)** a normal week. This follows the assumed Indian pattern. | **Pre-Diwali, Diwali and festive build-up flags**, from dates, because Diwali moves every year. | [02](figures/02_season.png) |
| 3 | **Carry-over (Adstock):** how long does an ad keep working? | Only Shopping has a clear link with sales, in the same week (0.53). Search 0.28, Facebook 0.17 and Instagram 0.16 are weak. Before the season was changed the links were stronger, so much of the old link was the November sale. | **Adstock per channel** with the earlier priors (from the original data and how the channels work). | [03](figures/03_carry_over.png) |
| 4 | **Saturation (Spend vs Sales):** does more spend mean more sales? | For Facebook, Instagram and Display + Video, high-spend weeks sell more (₹28–29 crore against about ₹20 crore), but spend and sales both grew over the years. | **Trend** and Diwali flags; saturation from priors. | [04](figures/04_saturation.png) |
| 5 | **Budget Split:** how is the budget split; does it copy last year? | **Shopping falls from 48% (2021) to 19%** (Jan–May 2024) because most of its money moved to PMax (35% in 2024); together they stay at about half. Facebook about a fifth; Instagram grew from 4% to 15%. Last 52 weeks: **₹114 crore** (₹103 crore online). | **Current plan** for the planner = last-52-weeks split. | [05](figures/05_budget_split.png) |
| 6 | **Sales Growth:** how big is the business, and how fast is it growing? | Sales ₹1,014 crore (2021) → ₹1,129 crore (2022, **+11%**) → ₹1,338 crore (2023, **+19%**). Sales stay higher after Diwali 2023. Ad spend is 7–8% of sales. | A **trend** term that can bend, so growth is not credited to ads. | [06](figures/06_weekly_sales.png) |
| 7 | **Channel Correlation:** can the channels be separated? | Every online **VIF ≤ 1.9**; with PMax added as its own input, as in the model, ≤ 4.1. TV, Outdoor and Sampling rise together (0.71 to 0.91) and the VIF of TV and Outdoor is 6 to 7, because all three follow the festivals by our plan, so they cannot be told apart. PMax spend also rises with the trend (VIF 10.2 with all inputs, a warning in the feature checks). | Keep all 8 channels, with PMax as its own input; anchor Facebook with the **lift test**. | [07](figures/07_channel_correlation.png) |
| 8 | **Festivals:** which festivals matter? | Diwali week +43%, week before Diwali +16%, Holi +11%, Id-ul-Fitr +8%. The others are 0 to 8% above a normal week. We raised the festival weeks that were below normal, so this is an assumption and not a finding. | Three Diwali flags and one **small-festival flag**. | [08](figures/08_festivals.png) |
| 9 | **Price and Promotions:** do price and promotions move sales? | Weeks with a **large discount (9%+ off) sell about 5% more** (r = 0.24), +2% without October and November, which can be chance. The festive offers are an assumption, so a part of this link comes from our choice. **Offer names are synthetic labels** and must not be compared. | Keep **discount rate**; promotion type as one-hot (kept after the feature test). | [09](figures/09_discount.png) |
| 10 | **Test Period (Holdout):** is the MAPE test period like training? | Last 12 weeks (26 Feb – 19 May 2024): no Diwali season, only Holi and Id-ul-Fitr; brand 200b4005 stops in week 2. | Explains the test result; the peak is checked separately. | [10](figures/10_holdout.png) |

**Google PMax** is a campaign type that runs across many channels, so it is shown as its own part in the budget split (insight 5) and left out of the other channel charts. It is always in the total ad spend. In the features and the model it is an input of its own, next to the 8 channels.

Insights 1–4 shape the model most: they separate ad effects from growth and the season. Insights 5–7 set up the planner and show that the channels can be separated; 8–10 cover the other drivers named in the use case and the test.

## Dataset readiness check for feature engineering

Checked on the built dataset (137 data checks, 0 failed, 5 warnings; rebuild reproducible):

| # | Check | Result | Action in feature engineering |
|---|---|---|---|
| 1 | Empty cells, types, weeks | None empty; 182 continuous weeks; numeric types | — |
| 2 | Macro factors vs trend | VIF up to 149 with all candidates (74 among macro + trend) | Drop CPI, confidence, interest rate, unemployment |
| 3 | Holdout outside training range | Consumer confidence above the training maximum in 7 of 12 weeks; Display + Video 1 week | Confidence dropped; Display + Video small |
| 4 | COVID stringency | 0 from 2 Jan 2023 (whole holdout) | Test only; its effect is learnt from 2021–22 |
| 5 | Inputs computed from the week's own sales | avg_unit_value = gross sales ÷ units (r = 0.75 with trend); outlet split = share of the target | **Not used as inputs** (leakage). Discount rate is a ratio of discount to gross sales and kept as the price driver |
| 6 | festival_flag | Mixes Diwali with much smaller festivals | Replace with Diwali and small-festival flags |
| 7 | Promotion type | Not in the modelling file; names are synthetic | One-hot from FACT_PRICE_PROMOTION; check VIF |
| 8 | Sampling | Zero in 80% of weeks | Kept with a weak prior; cannot be validated |
| 9 | Week numbers | 2020 has a week 53 | Event flags from dates |
| 10 | Scaling | Raw units differ (₹ crore, %, index) | Fit scalers on the 170 training weeks only |
