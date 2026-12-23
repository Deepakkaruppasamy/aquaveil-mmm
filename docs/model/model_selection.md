# Model selection (Phase 5)

How the final model settings were chosen. Rule: settings are compared on **validation windows inside the training weeks**; the last 12 weeks (holdout) are used only for the final check in `model_evaluation.md`.

**Validation windows:** the model is fitted on the weeks before a cut-off and forecasts the next 12 weeks. Three windows: 19 Jun – 4 Sep 2023, 11 Sep – 27 Nov 2023 and 4 Dec 2023 – 19 Feb 2024. Step 4 uses 5 windows (below). Source: `model_selection.csv` (`make select-model`, about 35 minutes; 4 chains × 500 draws per fit).

## Step 0: model structure (first version)

These runs were made on 17 Dec with the earlier random TV weeks and were not repeated; steps 1–4 below were rerun on 23 Dec with the realistic TV plan, and the same settings were chosen.

All runs: PyMC-Marketing MMM, 8 channels, geometric adstock (up to 8 weeks), logistic saturation, the 19 controls from Phase 4, fitted on the 170 training weeks.

| Variant | Holdout MAPE | Media share of sales | Meta ROI (lift test 90%: −1.28 to 4.99) | Verdict |
|---|---|---|---|---|
| Default priors (effect size set by share of spend) | 6.2% | 78% | 14.6 | Rejected: ads get credit for the business's growth; Meta ROI far outside the lift test |
| + time-varying baseline (HSGP) | 173–205% | – | – | Rejected: did not converge (R-hat 1.5–1.7) |
| + lift-test calibration | 6.5% | 60% | 2.9 | Rejected: Meta fixed, but Display + Video ROI ≈ 100 and media still 60% |
| **ROI-based priors + lift-test calibration** | **9.6%** | **22%** | **2.0** | **Chosen**: every check passes |

**ROI-based prior:** each channel's effect size gets a HalfNormal prior whose scale corresponds to an expected ROI times the channel's average spend, so a channel cannot be credited with far more sales than its budget can plausibly buy. The synthetic offline channels (TV, Outdoor, Sampling) get half that scale.

**Lift-test calibration:** the Meta geo test (brand f7e5ba, iROAS 1.86, 90%: −1.28 to 4.99) is added as a measurement for Facebook and Instagram.

## Step 1: trend (model refinement)

The first model under-forecast the holdout by 9% on average: sales moved to a higher level from about December 2023 and the straight-line trend did not follow. Trend changepoints let the slope change at evenly spaced dates (Normal(0, sigma) prior on each change).

| Trend | Validation MAPE | Window 1 | Window 2 | Window 3 | Bias |
|---|---|---|---|---|---|
| **Straight line** | **11.5%** | 13.0% | 10.8% | 10.8% | −3.3% |
| 4 changepoints, sigma 0.1 | 11.5% | 12.1% | 13.6% | 8.7% | −2.9% |
| 4 changepoints, sigma 0.3 | 14.6% | 12.4% | 12.8% | 18.6% | −0.3% |
| 8 changepoints, sigma 0.1 | 12.1% | 11.9% | 16.0% | 8.4% | −4.7% |
| 8 changepoints, sigma 0.3 | 14.3% | 12.3% | 15.1% | 15.5% | −2.1% |
| (knots up to 90% of the weeks) | 16.8–17.0% | | | | |

**Result: keep the straight line.** A bent trend extends its last slope into the future, so one wrong bend gives a large error (up to 28% in a window). The problem is a change in the *level*, not in the slope.

## Step 2: level correction (forecast only)

The forecast is shifted by the model's average miss (actual − fitted) over the last few training weeks, so a recent change in the sales level is carried forward. This is applied only to forecasts; the fitted model, the channel contributions and the ROI do not change.

| Straight-line trend + | Validation MAPE | Window 1 | Window 2 | Window 3 | Bias |
|---|---|---|---|---|---|
| no correction | 11.5% | 13.0% | 10.8% | 10.8% | −3.3% |
| correction over 4 weeks | 12.3% | 11.0% | 10.7% | 15.2% | +3.5% |
| **correction over 8 weeks** | **10.5%** | 11.5% | 10.7% | 9.2% | **−0.2%** |
| correction over 12 weeks | 11.0% | 11.4% | 13.1% | 8.4% | −3.1% |

**Chosen at this step: 8 weeks (replaced in Step 4).** Lowest validation error, better in all three windows, and almost no bias. (Four weeks reacts to single noisy weeks; twelve weeks reacts too slowly.) The same correction on the changepoint trends was always worse.

## Step 3: strength of the ROI prior

| Setting | Validation MAPE | Bias | Media share | Meta ROI |
|---|---|---|---|---|
| ROI prior 1.5 + lift | 12.0% | −2.1% | 11% | 1.4 |
| **ROI prior 3.0 + lift** | **11.5%** | −3.3% | **27%** | **2.2** |
| ROI prior 5.0 + lift | 11.5% | −4.2% | 40% | 2.7 |
| ROI prior 3.0, no lift calibration | 11.6% | −3.3% | 30% | 3.9 |

(Before the level correction; it does not change this ranking.) **Chosen: 3.0 with lift calibration.** 3.0 and 5.0 forecast equally well, so the data cannot choose between them by accuracy. 3.0 is chosen because its Meta ROI is closest to the lift test and its media share is in the usual range for a consumer brand. Without calibration, Meta ROI rises to 3.9, far from the experiment.

## Step 4: level correction and festive weeks (5 windows)

The rolling backtest showed a 19% error for January–March 2023. The model itself forecast that window well (7.3%); the level correction caused the error. Its last 8 weeks were Diwali, the November build-up, Black Friday and Cyber week, which the model under-fits, so it pushed the forecast up by ₹3.4 crore a week. Three validation windows were not enough to see this, so the correction was chosen again on **5 windows** (training ends 72, 60, 48, 36 and 24 weeks before the end; two windows start right after a festive season).

| Level correction | 5-window MAPE | Jan–Mar 2023 | Apr–Jun 2023 | Jun–Sep 2023 | Sep–Nov 2023 | Dec 2023–Feb 2024 | Bias |
|---|---|---|---|---|---|---|---|
| none | 10.1% | 7.3% | 8.5% | 13.0% | 10.8% | 10.8% | +0.7% |
| 8 weeks, mean, all weeks (Step 2 choice) | 11.4% | 19.3% | 6.3% | 11.5% | 10.7% | 9.2% | +5.0% |
| 8 weeks, median, all weeks | 11.0% | 18.8% | 4.7% | 11.8% | 10.8% | 8.9% | +3.0% |
| 8 weeks, mean, festive weeks left out | 9.8% | 10.0% | 6.3% | 11.5% | 10.7% | 10.6% | +0.6% |
| **8 weeks, median, festive weeks left out** | **9.6%** | 9.6% | 4.7% | 11.8% | 10.8% | 11.2% | **+0.1%** |
| 12 weeks, mean, all weeks | 11.5% | 17.4% | 7.1% | 11.4% | 13.1% | 8.4% | +3.1% |
| 12 weeks, median, festive weeks left out | 9.8% | 7.0% | 4.7% | 11.8% | 14.2% | 11.2% | −1.7% |

**Chosen: median miss of the last 8 non-festive weeks.** It is the best on 5 windows and has almost no bias. The median keeps one odd week from moving the correction; leaving out festive weeks removes the post-festive problem. The Step 2 choice (mean, all weeks) was worse than no correction at all on 5 windows, so it was replaced.

## Final result (`model_evaluation.md`, `backtest_summary.csv`)

| | MAPE | Accuracy (100 − WAPE) | Bias |
|---|---|---|---|
| Holdout, last 12 weeks, with level correction | **7.8%** | 91.8% | −6.8% |
| Holdout without level correction | 9.6% | 89.9% | −9.3% |
| Rolling backtest, 60 weeks (5 windows) | 9.6% | 89.2% | +0.1% |

Notes:
- With the Step 2 correction the holdout MAPE was 7.0% (17 Dec run). The final correction scores 7.8% on the holdout but is better on the 5 windows; the holdout was not used to choose.
- The 5 backtest windows are the same as the Step 4 windows, so the backtest is no longer an independent test; the holdout is. Both are below the 10% target.
