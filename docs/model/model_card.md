# Model card: Aquaveil media mix model

| | |
|---|---|
| **Model** | Bayesian media mix model, PyMC-Marketing 1.6 (`MMM`), file `models/mmm_aquaveil_india.nc` (built by `make train`; in Git, about 82 MB with lossless compression) |
| **Version** | 2.0, live since 28 Dec 2026. Version 1.0 (23 Dec) was fitted on the sales with the Western season. All versions: [`models/registry.json`](../../models/registry.json) |
| **Status** | Prototype on public data. The dashboard and the API are live: https://aquaveil-mmm.vercel.app |
| **Monitoring** | Watch: the forecast is good, but the newest weeks have a different ad spend than before ([report](../mlops/monitoring.md)) |
| **Purpose** | Estimate how much each advertising channel adds to Aquaveil's weekly net sales, its ROI and its diminishing returns, so the spend planner (Phase 6) can suggest a better budget split |
| **Owner** | Deepak K, Kongu Engineering College (mentors: Madhav, Susilasha) |
| **Date** | 28 Dec 2026 (refitted with an Indian sales season; first version 17 Dec 2026). Card updated 29 Dec 2026 |

## Do not use it for

- **Real budgets for TV, Outdoor and Sampling.** Their data is synthetic.
- **Profit.** The model knows net sales, not costs or margins. A plan with more sales can still earn less.
- **Very different spending.** It knows little about spend far from the past, so the planner changes no media input by more than 50%.
- **One customer, shop, state or product.** The data is one weekly total.
- **Proof that ads caused the sales.** Only a lift test can show that. So far only Meta has one.

## Data

- Dataset `aquaveil_india`: 15 brands of the Conjura MMM dataset summed and converted to INR (₹78.71 per $, ₹100.94 per £), 182 weeks (23 Nov 2020 – 19 May 2024).
- Training: first 170 weeks. Holdout test: last 12 weeks (26 Feb – 19 May 2024).
- Target: weekly net sales (₹). Inputs: the 28 Phase 4 features (`docs/features/feature_dictionary.csv`).
- **Adjusted season:** the Black Friday peak of the source brands was moved before Diwali and made smaller, and small festivals got a small lift ([note](../data/indian_season.md)). The online ads moved with the sales. This season is an assumption: it was added with rules and does not come from real Indian sales. The model did not discover it. The results without it are in [Media and non-media](#media-and-non-media).
- **Synthetic parts:** TV, Outdoor and Sampling spend and the distribution, stock-out and competitor controls are generated to complete the business story. Results for these (marked *) describe the simulation, not the real market. TV follows a brand-like plan with a festive campaign every October–November ([assumptions](../data/synthetic_data_assumptions.md), rule 7).

## Structure

- **Media inputs (9):** 8 channels (Shopping, Facebook, Instagram, Search, Display + Video (YouTube), TV*, Outdoor*, Sampling*) and **PMax** (Google Performance Max). PMax is a campaign type that runs across many channels, not a channel; Google gives only one total spend for it, so it is an input of its own. Its ads on Search and YouTube are not part of those channels here.
- **Carry-over:** geometric adstock, up to 8 weeks; Beta priors from the EDA (Shopping, PMax and Search short, Facebook and Instagram longer).
- **Diminishing returns:** logistic saturation per media input.
- **Effect size prior:** HalfNormal scaled to an expected ROI of 3 × the channel's average spend (half for synthetic channels).
- **Controls (19):** trend (its slope can change at 4 dates), 3 yearly season waves, week before Diwali, Diwali week, festive build-up, small festivals, 4 promotion types, discount rate, distribution, stock-out days, competitor ad spend.
- **Calibration:** Meta geo lift test (iROAS 1.86, 90%: −1.28 to 4.99) for Facebook and Instagram.
- **Forecast level correction:** forecasts are shifted by the median miss over the last 4 training weeks (₹+1.1 crore a week for the holdout). Forecast only; contributions and ROI are unchanged.
- **Sampling:** NUTS, 4 chains × 1,000 draws after 1,500 tuning steps, target accept 0.99 (0.95 gave 2 divergent draws on the new TV data), seed 20261217.
- How the settings were chosen: `model_selection.md`. What would improve it further: `model_improvements.md`.

## Results (`model_evaluation.md`, `make evaluate-model`)

| Success criterion | Result |
|---|---|
| MAPE ≤ 10% on the last 12 weeks | **6.2%** with the level correction (7.9% without; repeating last week's sales gives 6.0%); 10 of 12 weeks inside the 90% interval |
| Convergence | R-hat ≤ 1.003, ESS ≥ 1,450, 0 divergences, BFMI ≥ 0.80 |
| Channel ROI agrees with the lift test | Meta ROI **2.59** (90%: 1.02–4.24) vs lift test 1.86 (90%: −1.28 to 4.99) |
| Contributions add up to sales | Yes, every draw and week |

**Accuracy** (`accuracy.csv`, `backtest_summary.csv`):

| | MAPE | Accuracy (100 − WAPE) | Bias |
|---|---|---|---|
| Training weeks (in-sample) | 5.7% | 94.3% | +0.7% |
| Holdout, last 12 weeks | 6.2% | 93.6% | −3.4% |
| Rolling backtest, 60 weeks | 8.0% | 91.9% | +1.3% |

**With and without the level correction, next to simple forecasts** (MAPE; `holdout_vs_naive.csv`, `season_test.csv`):

| Test | Model with level correction | Model without it | Best simple forecast |
|---|---|---|---|
| Last 12 weeks | 6.2% | 7.9% | 6.0% (repeat last week) |
| Rolling backtest, 5 periods | 8.0% | 9.0% | 9.4% (average of 12 weeks) |

- **On the last 12 weeks the model is not better than the simple forecast.** The backtest covers five periods, so it is the more useful result. There the model is better.
- **Level correction:** the median miss of the last 4 training weeks is added to every week of the forecast. It uses only weeks before the forecast and does not change the channel results.
- **The last 12 weeks are not a completely untouched test.** They were checked once before the settings were refined, and the backtest periods were also used to choose settings.
- **The lower error of version 2.0 (6.2%, before 9.0%) is not proof of better ad results.** Sales without the large peaks are easier to forecast, and the trend and level-correction settings also changed.

**Error by group of weeks** (`accuracy_by_group.csv`, training weeks):

| Weeks | Number | MAPE | Bias |
|---|---|---|---|
| All training weeks | 170 | 5.7% | +0.7% |
| Diwali season (build-up, week before Diwali, Diwali week) | 12 | 5.2% | +1.1% |
| Only the week before Diwali (also in the row above) | 3 | 7.6% | +1.9% |
| Small festivals | 17 | 6.7% | +1.1% |
| All other weeks | 141 | 5.7% | +0.6% |
| 2021 | 52 | 6.3% | +0.3% |
| 2022 | 52 | 5.9% | −0.1% |
| 2023 | 52 | 5.6% | +2.0% |

The error is similar in all groups. It is highest in the week before Diwali, and there are only three of those weeks, so this number is not certain. The model has seen all these weeks. For weeks it has not seen, use the holdout and backtest rows above.

**Against regression baselines** (`baseline_models.md`; same 28 inputs, same weeks):

| Model | Holdout MAPE | Backtest MAPE | Meta ROI (lift test: 1.86) | Sales caused by ads |
|---|---|---|---|---|
| Linear regression | 5.6% | 7.4% | 6.7 | 61% |
| Ridge regression | 6.5% | 7.6% | 7.6 | 54% |
| Bayesian MMM | 6.2% | 8.0% | 2.6 | 33% |

The regressions forecast total sales as well as the MMM. Their channel numbers cannot be used: the Meta ROI is outside the lift test's range (up to 4.99), and three media inputs come out negative. The MMM is chosen for the channel results and the plan, not for a lower forecast error.

**Channel results** (₹ of sales per ₹ spent, training weeks):

| Media input | ROI | 90% range |
|---|---|---|
| Shopping | 8.0 | 4.1–12.4 |
| Search | 3.4 | 0.3–8.3 |
| Facebook | 3.0 | 0.7–5.5 |
| PMax (campaign) | 2.4 | 0.3–5.2 |
| Instagram | 1.9 | 0.2–4.1 |
| Display + Video (YouTube) | 1.5 | 0.1–4.1 |

Outdoor* 0.6, TV* 0.4 and Sampling* 0.2 are synthetic and are not findings. Media drives about **33%** of sales (90%: 21–47%).

<a id="media-and-non-media"></a>
**Media and non-media** ([`season_test.md`](season_test.md), `make season-test`): the same model on three versions of the data.

| | Sales and ads moved (this model) | Only sales moved | Original sales and ads |
|---|---|---|---|
| **Sales from media (ads)** | **33%** (21–47%) | **12%** (6–23%) | **16%** (7–29%) |
| **Sales from non-media** | **67%** | **88%** | **84%** |
| Shopping ROI | 8.1 | 1.6 | 3.0 |
| Meta ROI (lift test 1.86) | 2.6 | 1.9 | 1.9 |

Non-media is normal demand, trend, season, festivals, offers, price and the other controls. Each version is a new training run, so small differences from the live model (Shopping 8.0) are normal. The ad money is the same in all three versions. **The channel results of this model depend on the assumed season, so do not show them without this table.** With the original data the model finds the Black Friday peak on its own and no increase around Diwali, because the source brands are mostly Western.

**How far to trust the ROIs** (`recovery_test.csv`, `prior_sensitivity.csv`, `../data/indian_season.md`):
- **Shopping is first under every assumption tested, but its size is not certain.** It is 5.6 with an ROI prior of 2 and 10.0 with a prior of 5; it is 7.0 with a smaller Diwali peak (1.3) and 9.6 with a bigger one (2.0). An ROI of 8 is high. Brands may spend more on Shopping when demand is already high, and the model cannot fully separate the two.
- **Compared with the Western-season data (23 Dec), the media share rose from 17% to 33% and Shopping from 3.0 to 8.0.** Without the large peaks the model trusts the weekly link between spend and sales more. The result depends on how the season is treated, so it must be shown together with this note.
- *Recovery test:* when the truth is like the fitted model, all 9 true ROIs are inside their ranges (typical error 27%). When the truth is very different, 8 of 9 are inside and the estimates are often too low (media share 17% found, 30% true).
- Without the lift test the Meta ROI is 4.8, still inside the test's range.

## Limits and how to use it

- **Wide uncertainty; levels follow the prior.** ROI intervals are wide (Shopping 4.1–12.4, PMax 0.3–5.2), and the ROI level moves with the ROI prior. The order of Search, Facebook and PMax is not certain. Use the intervals, not only the means; the planner shows them.
- **Correlation, not experiment.** Only Meta has a lift test. Other channels' ROIs come from the weekly data and the priors; a new geo test (for example on PMax, Shopping or Search) would make them more reliable.
- **PMax has a short history.** It ran in 97 of the 170 training weeks, and its spend rises with Instagram (0.70) and with the trend, so its effect is the hardest to separate.
- **Priors matter.** The data alone cannot tell how much of sales is media (validation MAPE is 9.1–9.3% for media shares from 15% to 41%). The chosen ROI prior is supported by the lift test, not by accuracy alone.
- **Level changes and peaks.** A sudden change in the sales level is followed a few weeks late. The model has seen only three Diwali seasons (7.6% training error in the peak weeks), and their size is an assumption, so it cannot say how large a real Diwali peak is.
- **Holdout was seen before the refinements.** The trend and level-correction choices were made on validation windows only, but after a first holdout check (12.1% with the old settings on the new data); the backtest windows were also used for the level-correction choice.
- **Synthetic channels** (TV, Outdoor, Sampling) and controls must not be used for real budget decisions.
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
