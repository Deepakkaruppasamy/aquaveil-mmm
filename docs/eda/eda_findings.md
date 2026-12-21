# EDA findings (Phase 4)

Notebook: [`notebooks/01_eda.ipynb`](../../notebooks/01_eda.ipynb), runs in VS Code or [Google Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/01_eda.ipynb) ([setup](../../README.md#running-the-notebooks)). Script (no notebook): [`src/eda/run_eda.py`](../../src/eda/run_eda.py), run with `make eda` or `python src/eda/run_eda.py`; it makes the same charts and saves the tables to [`tables/`](tables/). Data: `aquaveil_india` (15 Conjura brands, zone India, INR, 182 weeks, 23 Nov 2020 – 19 May 2024). Channels marked * and the outlet split are synthetic.

## Insights for the use case

| # | Question | Finding | Decision |
|---|---|---|---|
| 1 | How big is the business? | Average weekly sales ₹19 cr (2021) → ₹31 cr (2024), about +18% a year. Ad spend stays about **7% of sales** every year. | Keep a **trend** term. |
| 2 | How is the budget split; does it copy last year? | Shopping + PMax about **half** every year (47% in 2021 → 54% in Jan–May 2024), Facebook about a fifth; only Instagram moved (4% → 15%). Last 52 weeks: **₹112 cr** (₹101 cr online). | **Current plan** for the planner = last-52-weeks split. |
| 3 | Why do agency claims add up? | Crediting each channel with the sales of its high-spend weeks, the channels together claim **84% of all sales**; Display + Video claims 16% with 1% of spend. | Estimate all channels **together** with season, trend and price controls. |
| 4 | Which channels can be measured? | Shopping + PMax, Facebook, Instagram, Search spend every week and vary 30–70%. Display + Video ≈ 1% of spend. TV, outdoor, sampling are synthetic. | Keep **8 channel groups**; priors and wide uncertainty for small and synthetic ones. |
| 5 | More spend → more sales? | Sales **rise slowly** across the four lower spend groups (₹18–25 cr) and **jump** in the top 20% of spend weeks (₹32–38 cr). Nov–Dec are 17% of all weeks but about **half** of the top-spend weeks for Shopping + PMax, Facebook and Search. | **Sale-week flags**; saturation from priors. |
| 6 | When is money spent vs sales? | November: **17% of sales, 15% of spend**; Aug–Oct get more spend than sales (pre-season build-up). | Planner can test timing as well as split. |
| 7 | How long do ads work? | Shopping + PMax and Search: same week (0.67, 0.48). Facebook: +1 week (0.58 → 0.31). Instagram: +2 weeks (0.32 → 0.24 → 0.18). | **Adstock per channel**, different decay priors. |
| 8 | Do channels move together? | Strongest pair Shopping + PMax – Facebook (0.73); every **VIF ≤ 3**. | No merging; watch Shopping vs Facebook; anchor Facebook with the lift test. |
| 9 | How strong is the season? | Black Friday week ≈ **2.8×** the weeks around it, Cyber Week ≈ **1.8×**, November build-up ≈ 1.2×, early July ≈ 1.17×; other weeks −6% to +10%. Nov–Dec: 26% of sales in 17% of weeks. | **Black Friday and Cyber Week flags** (from dates, not week numbers: 2020 has 53 weeks). |
| 10 | Which festivals matter? | **Diwali +11%**. Guru Nanak's Birthday (+40%) always falls in the November sale run-up. Christmas week −17% (after the peak). Most others within ±6%. | **Diwali flag**; drop the general festival flag. |
| 11 | Price and promotions? | Deeper discounts, higher sales: the deepest-discount fifth of weeks (9.5%+) sells **+18%** vs a normal week, the lightest about normal (r = 0.27). Seasonal-sale weeks +72%, but all 8 are in November. | Keep **discount rate**; test promotion one-hot (likely collinear with the sale flags). |
| 12 | Distribution, stock-outs, competitors? | All synthetic; correlations ≈ 0. | Optional controls with weak priors. |
| 13 | Macro factors? | CPI, confidence, interest rate, unemployment, COVID move with time (r 0.84–0.99 with trend; VIF up to 74). | **Drop** the trend-like ones; test **COVID** only. |
| 14 | Outlet mix? | Kirana 87% → 82%, supermarket 12% → 13%, quick-commerce **1% → 5%** (synthetic split). | Readout story for retail media; **not a model input**. |
| 15 | Is the MAPE test period like training? | Last 12 weeks (26 Feb – 19 May 2024): no sale peak, no promotions; brand 200b4005 stops in week 2. | **Brand-step features** (22 Mar 2021, 4 Mar 2024). |

Figures: [`docs/eda/figures/`](figures/).

## Main charts for the use case and the model

11 of the 13 charts carry the analysis, ranked by how much they matter for the use case and the model. Charts 6 (spend timing by month) and 14 (outlet mix) are kept as background: neither gives a model input.

| Rank | Chart | Use case: what it answers | Model: what it gives |
|---|---|---|---|
| 1 | [3 – What each channel would claim](figures/03_agency_claims.png) | Agency-style claims add up to **84% of sales**, the brief's main problem | All channels estimated **together**, with controls |
| 2 | [9 – Sales by week of the year](figures/09_season.png) | Seasonality: Black Friday ≈ **2.8×**, Cyber Week ≈ **1.8×** | **Black Friday, Cyber Week and November build-up flags** (biggest week's error 49.5% → 7%) |
| 3 | [7 – Carry-over](figures/07_carry_over.png) | How long each channel's effect lasts | **Adstock priors** per channel (same week; +1 week; +2 weeks) |
| 4 | [5 – Sales by spend level](figures/05_spend_quintiles.png) | Spend rises when demand is already high | **Sale-week flags**, so busy weeks are not counted as ad effect |
| 5 | [2 – Budget split by year](figures/02_budget_split.png) | The budget copies last year | **Current plan** (last 52 weeks, ₹112 crore) for the planner to beat |
| 6 | [1 – Weekly net sales](figures/01_weekly_sales.png) | Business size and **+18% a year** growth | **Trend** input, so growth is not credited to ads |
| 7 | [8 – Channel correlation](figures/08_channel_correlation.png) | Can the channels be separated? | All 8 channels kept (VIF ≤ 3); Facebook anchored with the **lift test** |
| 8 | [13 – Macro factors](figures/13_macro.png) | Can economic factors (inflation, unemployment, confidence, interest rate, fuel price, COVID) explain sales? | **Dropped**: they move with the trend (r 0.84–0.99, VIF up to 74), so the trend covers them and the model stays stable |
| 9 | [10 – Festival weeks](figures/10_festivals.png) | Festivals are a named driver | **Diwali flag**; general festival flag dropped |
| 10 | [11 – Discounts and sales](figures/11_discount.png) | Price is a named driver | **Discount rate** input |
| 11 | [15 – The test period](figures/15_holdout.png) | Success criterion: MAPE ≤ 10% on the last 12 weeks | Explains the test result (no sale peak in those weeks) |

Ranks 1–4 shape the model most: they separate real ad effects from the season and the sale weeks, which makes the ROI estimates trustworthy. Ranks 5–8 set up the planner and keep the inputs clean; ranks 9–11 cover the other drivers named in the use case and the test.

## Dataset readiness check for feature engineering

Checked on the built dataset (134 data checks pass, rebuild reproducible):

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
