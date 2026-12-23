# EDA findings (Phase 4)

Notebook: [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb), runs in VS Code or [Google Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/01_eda.ipynb) ([setup](../../README.md#running-the-notebooks)). Script (no notebook): [`src/eda/run_eda.py`](../../src/eda/run_eda.py), run with `make eda` or `python src/eda/run_eda.py`; it makes the same 10 charts and saves the tables to [`tables/`](tables/). Data: `aquaveil_india` (15 Conjura brands, zone India, INR, 182 weeks, 23 Nov 2020 – 19 May 2024). Channels marked * and the outlet split are synthetic.

## The 10 insights for the use case and the model

Numbered by importance (1 = most important); the script, notebook, charts and tables use the same numbers.

| # | Question | Finding | Decision for the model or the planner | Chart |
|---|---|---|---|---|
| 1 | **Agency Claims:** why do agency ROI claims add up to more than the real effect? | Crediting each channel with the sales of its high-spend weeks, the channels together claim **74% of all sales**; Display + Video claims 16% with 1% of spend. **PMax** (12% of spend) is a campaign type that runs across many channels, so it is in the table but not in the chart or the total. TV (synthetic) claims 2%, but only because we gave it a big festive campaign every October–November; outside those months TV weeks sell slightly less than weeks without TV. With the earlier random TV weeks the claim was 0. | Estimate all channels **together**, with season, trend and price controls. | [01](figures/01_agency_claims.png) |
| 2 | **Seasonality:** how strong is the year-end season? | Black Friday week ≈ **2.7×** a normal week, Cyber Week ≈ **1.5×**, November build-up ≈ 1.2×, week before Christmas ≈ 0.8×; New Year is normal (1.1×). Nov–Dec: 26% of sales in 17% of weeks. | **Black Friday, Cyber Week and November build-up flags** (from dates, not week numbers: 2020 has 53 weeks). | [02](figures/02_season.png) |
| 3 | **Carry-over (Adstock):** how long does an ad keep working? | Shopping and Search: same week (0.67, 0.48). Facebook: +1 week (0.58 → 0.31). Instagram: +2 weeks (0.32 → 0.24 → 0.18). | **Adstock per channel**, with different decay priors. | [03](figures/03_carry_over.png) |
| 4 | **Saturation (Spend vs Sales):** does more spend mean more sales? | In the four lower spend groups sales stay between ₹18 and ₹25 crore a week; in the top 20% of spend weeks they **jump** to ₹32–36 crore. Nov–Dec are 17% of all weeks but **half or more** of the top-spend weeks for Shopping (25 of 37), Search (21) and Facebook (19). | **Sale-week flags**; saturation from priors. | [04](figures/04_saturation.png) |
| 5 | **Budget Split:** how is the budget split; does it copy last year? | **Shopping falls from 47% (2021) to 20%** (Jan–May 2024) because most of its money moved to PMax (grey part, 35% in 2024); together they stay at about half. Facebook about a fifth; Instagram grew from 4% to 15%. Last 52 weeks: **₹112 crore** (₹101 crore online). | **Current plan** for the planner = last-52-weeks split. | [05](figures/05_budget_split.png) |
| 6 | **Sales Growth:** how big is the business, and how fast is it growing? | Sales ₹997 crore (2021) → ₹1,177 crore (2022, **+18%**) → ₹1,411 crore (2023, **+20%**). Ad spend stays about 7% of sales. | Keep a **trend** term, so growth is not credited to ads. | [06](figures/06_weekly_sales.png) |
| 7 | **Channel Correlation:** can the channels be separated? | Strongest pair Shopping – Search (0.64); every **VIF ≤ 2.4**. With PMax added as its own input, as in the model: PMax – Instagram 0.71, VIF ≤ 3.5. | Keep all 8 channels, with PMax as its own input; anchor Facebook with the **lift test**. | [07](figures/07_channel_correlation.png) |
| 8 | **Festivals:** which festivals matter? | **No festival clearly lifts sales on its own.** Diwali averages +11%, but mostly because of 2023 (+29%), when it fell just before the November sale; it was +7% in 2021 and −2% in 2022. Guru Nanak's Birthday (+40%) always falls in the November sale run-up. Christmas week −17% (after the peak). Most others within ±6%. | Drop the general festival flag; **Diwali flag** only as a control (it improved the validation forecast). | [08](figures/08_festivals.png) |
| 9 | **Price and Promotions:** do price and promotions move sales? | Weeks with a **large discount (8%+ off) sell 17% more** than a normal week; small and medium discounts about normal (r = 0.27). **Without Nov–Dec it is only +3%**, which can be chance: most of it is the November sale. **Offer names are synthetic labels** (in the table, not in the chart): "seasonal sale" was given only to Nov–Dec weeks, so its +72% is the sale season, and the offers must not be compared. | Keep **discount rate**; promotion type as one-hot (it marks the deep-discount weeks; kept after the feature test). | [09](figures/09_discount.png) |
| 10 | **Test Period (Holdout):** is the MAPE test period like training? | Last 12 weeks (26 Feb – 19 May 2024): no sale peak and no deep-discount weeks; brand 200b4005 stops in week 2. | Explains the test result; peak weeks are checked separately. | [10](figures/10_holdout.png) |

**Google PMax** is a campaign type that runs across many channels, so it is shown as its own part in the budget split (insight 5) and left out of the other channel charts. It is always in the total ad spend. In the features and the model it is an input of its own, next to the 8 channels.

Insights 1–4 shape the model most: they separate real ad effects from the season and the sale weeks. Insights 5–7 set up the planner and show that the channels can be separated; 8–10 cover the other drivers named in the use case and the test.

## Dataset readiness check for feature engineering

Checked on the built dataset (135 data checks, 0 failed, 6 warnings; rebuild reproducible):

| # | Check | Result | Action in feature engineering |
|---|---|---|---|
| 1 | Empty cells, types, weeks | None empty; 182 continuous weeks; numeric types | — |
| 2 | Macro factors vs trend | VIF up to 149 with all candidates (74 among macro + trend) | Drop CPI, confidence, interest rate, unemployment |
| 3 | Holdout outside training range | Consumer confidence above the training maximum in 7 of 12 weeks; Display + Video 1 week | Confidence dropped; Display + Video small |
| 4 | COVID stringency | 0 from 2 Jan 2023 (whole holdout) | Test only; its effect is learnt from 2021–22 |
| 5 | Inputs computed from the week's own sales | avg_unit_value = gross sales ÷ units (r = 0.75 with trend); outlet split = share of the target | **Not used as inputs** (leakage). Discount rate is a ratio of discount to gross sales and kept as the price driver |
| 6 | festival_flag | Mixes Diwali (+11%), sale run-up (+40%) and post-peak Christmas (−17%) | Replace with Diwali and sale-week flags |
| 7 | Promotion type | Not in the modelling file; seasonal sale only in November; none in the holdout | One-hot from FACT_PRICE_PROMOTION; check VIF |
| 8 | Sampling | Zero in 91% of weeks and in the whole holdout | Kept with a weak prior; cannot be validated |
| 9 | Week numbers | 2020 has a week 53 | Event flags from dates |
| 10 | Scaling | Raw units differ (₹ crore, %, index) | Fit scalers on the 170 training weeks only |
