# Model card: Aquaveil media mix model

| | |
|---|---|
| **Model** | Bayesian media mix model, PyMC-Marketing 1.6 (`MMM`), file `models/mmm_aquaveil_india.nc` (built by `make train`; in Git, about 75 MB with lossless compression) |
| **Purpose** | Estimate how much each advertising channel adds to Aquaveil's weekly net sales, its ROI and its diminishing returns, so the spend planner (Phase 6) can suggest a better budget split |
| **Owner** | Deepak K, Kongu Engineering College (mentors: Madhav, Susilasha) |
| **Date** | 23 Dec 2026 (refitted with the realistic synthetic TV plan and with PMax as an input of its own; first version 17 Dec 2026) |

## Data

- Dataset `aquaveil_india`: 15 brands of the Conjura MMM dataset summed and converted to INR (₹78.71 per $, ₹100.94 per £), 182 weeks (23 Nov 2020 – 19 May 2024).
- Training: first 170 weeks. Holdout test: last 12 weeks (26 Feb – 19 May 2024).
- Target: weekly net sales (₹). Inputs: the 28 Phase 4 features (`docs/features/feature_dictionary.csv`).
- **Synthetic parts:** TV, Outdoor and Sampling spend and the distribution, stock-out and competitor controls are generated to complete the business story. Results for these (marked *) describe the simulation, not the real market. TV follows a brand-like plan with a festive campaign every October–November ([assumptions](../data/synthetic_data_assumptions.md), rule 7).

## Structure

- **Media inputs (9):** 8 channels (Shopping, Facebook, Instagram, Search, Display + Video (YouTube), TV*, Outdoor*, Sampling*) and **PMax** (Google Performance Max). PMax is a campaign type that runs across many channels, not a channel; Google gives only one total spend for it, so it is an input of its own. Its ads on Search and YouTube are not part of those channels here.
- **Carry-over:** geometric adstock, up to 8 weeks; Beta priors from the EDA (Shopping, PMax and Search short, Facebook and Instagram longer).
- **Diminishing returns:** logistic saturation per media input.
- **Effect size prior:** HalfNormal scaled to an expected ROI of 3 × the channel's average spend (half for synthetic channels).
- **Controls (19):** trend, 3 yearly season waves, Black Friday week, Cyber week, November build-up, Diwali week, 4 promotion types, discount rate, distribution, stock-out days, competitor ad spend.
- **Calibration:** Meta geo lift test (iROAS 1.86, 90%: −1.28 to 4.99) for Facebook and Instagram.
- **Forecast level correction:** forecasts are shifted by the median miss over the last 8 non-festive training weeks (₹+1.0 crore a week for the holdout). Forecast only; contributions and ROI are unchanged.
- **Sampling:** NUTS, 4 chains × 1,000 draws after 1,500 tuning steps, target accept 0.99 (0.95 gave 2 divergent draws on the new TV data), seed 20261217.
- How the settings were chosen: `model_selection.md`. What would improve it further: `model_improvements.md`.

## Results (`model_evaluation.md`, `make evaluate-model`)

| Success criterion | Result |
|---|---|
| MAPE ≤ 10% on the last 12 weeks | **9.0%** with the level correction (11.6% without); 11 of 12 weeks inside the 90% interval |
| Convergence | R-hat ≤ 1.005, ESS ≥ 1,500, 0 divergences, BFMI ≥ 0.77 |
| Channel ROI agrees with the lift test | Meta ROI **1.98** (90%: 0.61–3.61) vs lift test 1.86 |
| Contributions add up to sales | Yes, every draw and week |

**Accuracy** (`accuracy.csv`, `backtest_summary.csv`):

| | MAPE | Accuracy (100 − WAPE) | Bias |
|---|---|---|---|
| Training weeks (in-sample) | 10.6% | 89.3% | +1.1% |
| Holdout, last 12 weeks | 9.0% | 90.6% | −8.2% |
| Rolling backtest, 60 weeks | 10.1% | 88.7% | +0.2% |

About 89–91% accurate on new weeks, and better than the naive forecasts on average across the backtest (best naive: 18.8% MAPE). On the holdout alone, simply repeating last week's sales does better (7.2%), because those weeks were steady.

**Against regression baselines** (`baseline_models.md`; same 28 inputs, same weeks):

| Model | Holdout MAPE | Backtest MAPE | Meta ROI (lift test: 1.86) | Sales caused by ads |
|---|---|---|---|---|
| Linear regression | 7.4% | 10.3% | 8.47 | 51% |
| Ridge regression | 5.2% | 9.7% | 12.09 | 58% |
| Bayesian MMM | 9.0% | 10.1% | 1.98 | 17% |

The regressions forecast total sales as well as the MMM, and better on the holdout. Their channel numbers cannot be used: the Meta ROI is far outside the lift test's range, and TV and Sampling come out negative. The MMM is chosen for the channel results and the plan, not for a lower forecast error.

**Shopping and PMax as two inputs:** with the two joined, the forecast was a little better (holdout 7.8%, backtest 9.6%) and the joined ROI was 4.6. They were separated because PMax is a campaign type and not part of Shopping. Comparison: `model_selection.md`, Step 5.

**Reliability of the ROIs** (`recovery_test.csv`, `prior_sensitivity.csv`):
- *Recovery test:* in fake sales with known ROIs, every true ROI was inside its 90% range. When the truth was very different from the priors, the estimates moved only part of the way toward it. **PMax** is hard to measure: its ROI came out about half of the true value (−53%) even when the truth was like the fitted model.
- *Prior sensitivity:* Shopping, PMax and Facebook share the first three places and change order with the assumptions; Search is always 4th, Instagram and YouTube 5th–6th; the ROI level follows the ROI prior, and Facebook depends on the lift test.

- Media drives about **16%** of sales (90%: 8–28%); the rest is baseline (brand demand, season, sale weeks, price).
- ROI (₹ of sales per ₹ spent, training weeks): Shopping 3.0 (90%: 0.3–6.9), PMax 2.7 (0.4–5.6), Facebook 2.4, Search 1.8, Instagram 1.3, Display + Video 1.3, Outdoor* 0.6, TV* 0.6, Sampling* 0.2.
- Shopping gets 39% of the spend and delivers 52% of the media effect; PMax gets 10% and delivers 12%. The ranges of Shopping and PMax overlap almost fully, so the model cannot say which one is better.

## Limits and how to use it

- **Wide uncertainty; levels follow the prior.** ROI intervals are wide (Shopping 0.3–6.9, PMax 0.4–5.6), and the ROI level moves with the ROI prior. The order of Shopping, PMax and Facebook is not certain. Use the intervals, not only the means; the planner shows them.
- **Correlation, not experiment.** Only Meta has a lift test. Other channels' ROIs come from the weekly data and the priors; a new geo test (for example on PMax, Shopping or Search) would make them more reliable.
- **PMax has a short history.** It ran in 97 of the 170 training weeks, and its spend rises with Instagram (0.73) and with the trend, so its effect is the hardest to separate.
- **Priors matter.** The data alone cannot tell how much of sales is media (validation MAPE is about 11% for media shares from 11% to 47%). The chosen ROI prior is supported by the lift test, not by accuracy alone.
- **Level changes and peaks.** A sudden change in the sales level is followed only through the level correction, a few weeks late. Black Friday weeks have a 16.7% training error; festive weeks are left out of the level correction for this reason.
- **Holdout was seen before the refinements.** The trend and level-correction choices were made on validation windows only, but after the first holdout check; the backtest windows were also used for the level-correction choice.
- **Synthetic channels** (TV, Outdoor, Sampling) and controls must not be used for real budget decisions.
- **Planning range.** Response curves are reliable only near the spend levels seen in training; the planner should limit changes to about ±50% per channel.
- **Refit** when 12 or more new weeks arrive, or when a new lift test is run.

## Reproduce

```bash
pip install -r requirements.txt
make features          # Phase 4 inputs
make train             # fit (about 1 minute on 2 cores)
make evaluate-model    # checks -> docs/model/model_evaluation.md
make backtest          # rolling backtest, 5 windows (about 5 minutes)
make recovery          # parameter recovery test (about 3 minutes)
make sensitivity       # prior sensitivity (about 5 minutes)
make select-model      # optional: validation comparison (about 35 minutes)
```

Notebook: `notebooks/03_mmm.ipynb` (VS Code or Google Colab).
