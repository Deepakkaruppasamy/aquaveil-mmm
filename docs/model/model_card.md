# Model card: Aquaveil media mix model

| | |
|---|---|
| **Model** | Bayesian media mix model, PyMC-Marketing 1.6 (`MMM`), file `models/mmm_aquaveil_india.nc` (built by `make train`; in Git, about 82 MB with lossless compression) |
| **Version** | 3.0, live since 2 Jan 2027. Version 2.0 (28 Dec) had the sales peak one week before Diwali week, no festive offers, and a festive campaign only for TV. Version 1.0 (23 Dec) was fitted on the sales with the Western season. All versions: [`models/registry.json`](../../models/registry.json) |
| **Status** | Prototype on public data. The dashboard and the API are live: https://aquaveil-mmm.vercel.app |
| **Monitoring** | Watch: the forecast is good, but the newest weeks have a different ad spend than before ([report](../mlops/monitoring.md)) |
| **Purpose** | Estimate how much each advertising channel adds to Aquaveil's weekly net sales, its ROI and its diminishing returns, so the spend planner (Phase 6) can suggest a better budget split |
| **Owner** | Deepak K, Kongu Engineering College (mentors: Madhav, Susilasha) |
| **Date** | 2 Jan 2027 (trained again after the mentor's review of the season; first version 17 Dec 2026) |

## Do not use it for

- **Real budgets for TV, Outdoor and Sampling.** Their data was created for this project.
- **Profit.** The model knows net sales, not costs or margins. A plan with more sales can still earn less.
- **Very different spending.** It knows little about spend far from the past, so the planner changes no media input by more than 50%.
- **One customer, shop, state or product.** The data is one weekly total.
- **Proof that ads caused the sales.** Only a lift test can show that. So far only Meta has one.

## Data

- Dataset `aquaveil_india`: 15 brands of the Conjura MMM dataset summed and converted to INR (₹78.71 per $, ₹100.94 per £), 182 weeks (23 Nov 2020 – 19 May 2024).
- Training: first 170 weeks. Holdout test: last 12 weeks (26 Feb – 19 May 2024).
- Target: weekly net sales (₹). Inputs: the 28 Phase 4 features (`docs/features/feature_dictionary.csv`).
- **Adjusted season:** the Black Friday peak of the source brands was moved to Diwali week and made smaller, the 47 festival weeks below a normal week were raised, and festive weeks got an offer of 9.5–12% ([note](../data/indian_season.md)). The online ads moved with the sales. This season is an assumption: it was added with rules and does not come from real Indian sales. The model did not discover it. The results without it are in [Media and non-media](#media-and-non-media).
- **Synthetic parts:** TV, Outdoor and Sampling spend and the distribution, stock-out and competitor controls are generated to complete the business story. Results for these (marked *) describe the simulation, not the real market. TV, Outdoor and Sampling have campaigns before every festival, with the largest one in Diwali week ([assumptions](../data/synthetic_data_assumptions.md), rule 7).

## Structure

- **Media inputs (9):** Shopping, Search, PMax, Facebook, Instagram, Display + Video (YouTube), TV*, Outdoor*, Sampling*. The dashboard shows Shopping, Search and PMax together as **Google Ads**, because they are bought in one place. The model keeps them apart, because each has its own spend and result. **PMax** is Google Performance Max. PMax is a campaign type that runs across many channels, not a channel; Google gives only one total spend for it, so it is an input of its own. Its ads on Search and YouTube are not part of those channels here.
- **Carry-over:** geometric adstock, up to 8 weeks; Beta priors from the EDA (Shopping, PMax and Search short, Facebook and Instagram longer).
- **Diminishing returns:** logistic saturation per media input.
- **Effect size prior:** HalfNormal scaled to an expected ROI of 3 × the channel's average spend (half for synthetic channels).
- **Controls (19):** trend (its slope can change at 4 dates), 3 yearly season waves, week before Diwali, Diwali week, festive build-up, small festivals, 4 promotion types, discount rate, distribution, stock-out days, competitor ad spend.
- **Calibration:** Meta geo lift test (iROAS 1.86, 90%: −1.28 to 4.99) for Facebook and Instagram.
- **Forecast level correction:** forecasts are shifted by the median miss over the last 4 training weeks (₹+0.8 crore a week for the holdout). Forecast only; contributions and ROI are unchanged.
- **Sampling:** NUTS, 4 chains × 1,000 draws after 1,500 tuning steps, target accept 0.99 (0.95 gave 2 divergent draws on the new TV data), seed 20261217.
- How the settings were chosen: `model_selection.md`. What would improve it further: `model_improvements.md`.

## Results (`model_evaluation.md`, `make evaluate-model`)

| Success criterion | Result |
|---|---|
| MAPE ≤ 10% on the last 12 weeks | **7.2%** with the level correction (8.7% without; repeating last week's sales gives 7.1%); 10 of 12 weeks inside the 90% interval |
| Convergence | R-hat ≤ 1.005, ESS ≥ 1,584, 0 divergences, BFMI ≥ 0.84 |
| Channel ROI agrees with the lift test | Meta ROI **2.84** (90%: 1.19–4.57) vs lift test 1.86 (90%: −1.28 to 4.99) |
| Contributions add up to sales | Yes, every draw and week |

**Accuracy** (`accuracy.csv`, `backtest_summary.csv`):

| | MAPE | Accuracy (100 − WAPE) | Bias |
|---|---|---|---|
| Training weeks (in-sample) | 5.2% | 94.8% | +0.6% |
| Holdout, last 12 weeks | 7.2% | 92.6% | −5.5% |
| Rolling backtest, 60 weeks | 7.8% | 92.1% | +1.5% |

**With and without the level correction, next to simple forecasts** (MAPE; `holdout_vs_naive.csv`, `season_test.csv`):

| Test | Model with level correction | Model without it | Best simple forecast |
|---|---|---|---|
| Last 12 weeks | 7.2% | 8.7% | 7.1% (repeat last week) |
| Rolling backtest, 5 periods | 7.8% | 8.4% | 8.4% (average of 12 weeks) |

- **The model forecasts about as well as the simple forecast, not clearly better** (7.2% against 7.1%, and 7.8% against 8.4%). In 3 of the 5 backtest periods the average of 12 weeks was better. The value of the model is the split into channels, which a simple forecast cannot give.
- **Level correction:** the median miss of the last 4 training weeks is added to every week of the forecast. It uses only weeks before the forecast and does not change the channel results.
- **The last 12 weeks are not a completely untouched test.** They were checked once before the settings were refined, and the backtest periods were also used to choose settings.
- **Compared with version 2.0** the error is higher on the last 12 weeks (7.2%, before 6.2%) and about the same in the backtest (7.8%, before 8.0%). The last 12 weeks are forecast too low, because Holi and Id-ul-Fitr 2024 are in them and were raised. The settings are the ones chosen for version 2.0; they were not tuned again.

**Error by group of weeks** (`accuracy_by_group.csv`, training weeks):

| Weeks | Number | MAPE | Bias |
|---|---|---|---|
| All training weeks | 170 | 5.2% | +0.6% |
| Diwali season (build-up, week before Diwali week, Diwali week) | 12 | 5.4% | +1.2% |
| Only the Diwali week (also in the row above) | 3 | 10.3% | +2.4% |
| Small festivals | 17 | 3.6% | +0.3% |
| All other weeks | 141 | 5.4% | +0.6% |
| 2021 | 52 | 5.0% | +0.1% |
| 2022 | 52 | 5.8% | 0.0% |
| 2023 | 52 | 5.2% | +1.8% |

The error is highest in the Diwali week (10.3%). There are only three of those weeks, so this number is not certain. All other groups are between 3.6% and 5.8%. The model has seen all these weeks. For weeks it has not seen, use the holdout and backtest rows above.

**Against regression baselines** (`baseline_models.md`; same 28 inputs, same weeks):

| Model | Holdout MAPE | Backtest MAPE | Meta ROI (lift test: 1.86) | Sales caused by ads |
|---|---|---|---|---|
| Linear regression | 4.7% | 6.8% | 6.5 | 58% |
| Ridge regression | 5.4% | 6.3% | 7.1 | 51% |
| Bayesian MMM | 7.2% | 7.8% | 2.8 | 35% |

The regressions forecast total sales better than the MMM. Their channel numbers cannot be used: the Meta ROI is outside the lift test's range (up to 4.99), and two media inputs come out negative. The MMM is chosen for the channel results and the plan, not for a lower forecast error.

**Channel results** (₹ of sales per ₹ spent, training weeks):

| Media input | ROI | 90% range |
|---|---|---|
| Shopping | 8.4 | 4.7–12.9 |
| Facebook | 3.3 | 0.9–5.9 |
| Search | 3.2 | 0.3–7.7 |
| PMax (campaign) | 2.3 | 0.3–4.9 |
| Instagram | 2.0 | 0.3–4.2 |
| Display + Video (YouTube) | 1.4 | 0.1–3.8 |

Google Ads together (Shopping, Search, PMax): 6.6. Outdoor* 0.6, TV* 0.6 and Sampling* 0.2 come from data created for this project and are not findings. Media drives about **35%** of sales (90%: 23–49%).

<a id="media-and-non-media"></a>
**Media and non-media** ([`season_test.md`](season_test.md), `make season-test`): the same model on three versions of the data.

| | Sales and ads moved (this model) | Only sales moved | Original sales and ads |
|---|---|---|---|
| **Sales from media (ads)** | **35%** (23–49%) | **12%** (6–22%) | **16%** (8–28%) |
| **Sales from non-media** | **65%** | **88%** | **84%** |
| Shopping ROI | 8.4 | 1.5 | 3.0 |
| Meta ROI (lift test 1.86) | 2.8 | 2.0 | 2.0 |

Non-media is normal demand, trend, season, festivals, offers, price and the other controls. Each version is a new training run, so small differences from the live model are normal. The ad money is the same in all three versions. **The channel results of this model depend on the assumed season, so do not show them without this table.** With the original data the model finds the Black Friday peak on its own and no increase around Diwali, because the source brands are mostly Western.

**How far to trust the ROIs** (`recovery_test.csv`, `prior_sensitivity.csv`, `../data/indian_season.md`):
- **Shopping is first under every assumption tested, but its size is not certain.** It is 6.1 with an ROI prior of 2 and 10.2 with a prior of 5. On version 2.0 of the data it was 7.0 with a smaller Diwali peak (1.3) and 9.6 with a bigger one (2.0). **The festival rule matters too:** when online ads were raised more than sales in the festival weeks, the ads share became 39.5% and Shopping 9.7, so that rule is not used ([note](../data/indian_season.md)). An ROI of 8 is high. Brands may spend more on Shopping when demand is already high, and the model cannot fully separate the two.
- **Compared with the Western season, the media share is 35% instead of 16% and Shopping 8.4 instead of 3.0.** Without the large peaks the model trusts the weekly link between spend and sales more. The result depends on how the season is treated, so it must be shown together with this note.
- *Recovery test:* when the truth is like the fitted model, all 9 true ROIs are inside their ranges (typical error 18%). When the truth is very different, all 9 are inside, but the ranges are wide and the estimates are often too low (media share 18% found, 32% true).
- Without the lift test the Meta ROI is 5.5. That is above the test's range (up to 4.99), so the lift test matters for this result.

## Limits and how to use it

- **Wide uncertainty; levels follow the prior.** ROI intervals are wide (Shopping 4.7–12.9, PMax 0.3–4.9), and the ROI level moves with the ROI prior. The order of Search, Facebook and PMax is not certain. Use the intervals, not only the means; the planner shows them.
- **Correlation, not experiment.** Only Meta has a lift test. Other channels' ROIs come from the weekly data and the priors; a new geo test (for example on PMax, Shopping or Search) would make them more reliable.
- **PMax has a short history.** It ran in 97 of the 170 training weeks, and its spend rises with Instagram (0.70) and with the trend, so its effect is the hardest to separate.
- **Priors matter.** The data alone cannot tell how much of sales is media (validation MAPE is 9.1–9.3% for media shares from 15% to 41%). The chosen ROI prior is supported by the lift test, not by accuracy alone.
- **Level changes and peaks.** A sudden change in the sales level is followed a few weeks late. The model has seen only three Diwali seasons (10.3% training error in the Diwali weeks), and their size is an assumption, so it cannot say how large a real Diwali peak is.
- **A festival and its offer fall in the same week**, so the model cannot separate the two exactly. For small festivals about half of the effect is counted as offer.
- **Holdout was seen before the refinements.** The trend and level-correction choices were made on validation windows only, but after a first holdout check (12.1% with the old settings on the new data); the backtest windows were also used for the level-correction choice.
- **TV, Outdoor, Sampling** and the created controls must not be used for real budget decisions. By our plan the three channels run before the festivals and rise together (0.71 to 0.91), so the model cannot tell them apart, or fully apart from the festivals.
- **Planning range.** Response curves are reliable only near the spend levels seen in training; the planner should limit changes to about ±50% per channel.
- **Refit** when 13 new weeks (one quarter) have arrived, when the forecast error goes above 10%, or when a new lift test is run. The monitoring checks the first two: [`docs/mlops/`](../mlops/mlops.md).

**Macro factors** (inflation, unemployment, confidence, interest rate, retail sales, fuel, COVID) are not in the model. They do not clearly improve the forecast and overlap with the trend: `macro_test.md`.

## Privacy and responsibility

- **No personal data.** The dataset has only weekly totals: no customers, names or contact details. Three privacy checks run with the data checks ([quality report](../data/data_quality_report_aquaveil_india.md)).
- **Licence.** Sales and online ad data come from the public Conjura MMM dataset (CC BY 4.0). All sources: [sourcing note](../data_sourcing_note.md).
- **Aquaveil is a fictional brand.** With a real brand, sales, prices and budgets would be confidential. The fields are marked in the [schema note](../schema/schema_and_data_design.md).
- **A person decides.** A new model goes live only after all checks and an approval, and the marketing head decides about the budget ([MLOps](../mlops/mlops.md)).

## Reproduce

```bash
pip install -r requirements.txt
make features          # Phase 4 inputs
make train             # fit (about 1 minute on 2 cores)
make evaluate-model    # checks -> docs/model/model_evaluation.md
make backtest          # rolling backtest, 5 windows (about 5 minutes)
make recovery          # parameter recovery test (about 3 minutes)
make sensitivity       # prior sensitivity (about 5 minutes)
make season-test       # results with and without the assumed season (about 15 minutes)
make select-model      # optional: validation comparison (about 35 minutes)
```

Notebook: `notebooks/03_mmm.ipynb` (VS Code or Google Colab).
