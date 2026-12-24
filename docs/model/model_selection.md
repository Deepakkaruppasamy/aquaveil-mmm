# Model selection (Phase 5)

How the final model settings were chosen. Rule: settings are compared on **validation windows inside the training weeks**; the last 12 weeks (holdout) are used only for the final check in `model_evaluation.md`.

**Validation windows:** the model is fitted on the weeks before a cut-off and forecasts the next 12 weeks. Three windows: 19 Jun – 4 Sep 2023, 11 Sep – 27 Nov 2023 and 4 Dec 2023 – 19 Feb 2024. Step 4 uses 5 windows (below). Source: `model_selection.csv` (`make select-model`, about 35 minutes; 4 chains × 500 draws per fit).

## Step 0: model structure (first version)

These runs were made on 17 Dec with the earlier random TV weeks and were not repeated; steps 1–4 below were rerun on 23 Dec with the realistic TV plan and with PMax as its own input, and the same settings were chosen.

All runs: PyMC-Marketing MMM, 8 channel groups (Shopping and PMax joined), geometric adstock (up to 8 weeks), logistic saturation, the 19 controls from Phase 4, fitted on the 170 training weeks.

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
| **Straight line** | **12.2%** | 13.8% | 10.7% | 12.0% | −3.2% |
| 4 changepoints, sigma 0.1 | 11.5% | 12.7% | 13.6% | 8.2% | −2.9% |
| 4 changepoints, sigma 0.3 | 14.6% | 12.4% | 14.1% | 17.4% | −0.9% |
| 8 changepoints, sigma 0.1 | 12.2% | 12.4% | 16.1% | 8.1% | −4.7% |
| 8 changepoints, sigma 0.3 | 14.2% | 12.6% | 15.9% | 14.1% | −2.8% |
| (knots up to 90% of the weeks) | 16.8–17.0% | | | | |

**Result: keep the straight line.** Four gentle bends (sigma 0.1) are slightly better here (11.5%), but with the level correction of Step 2 the straight line is better (10.4% against 11.5%). A bent trend extends its last slope into the future, so one wrong bend gives a large error (up to 27% in a window). The problem is a change in the *level*, not in the slope.

## Step 2: level correction (forecast only)

The forecast is shifted by the model's average miss (actual − fitted) over the last few training weeks, so a recent change in the sales level is carried forward. This is applied only to forecasts; the fitted model, the channel contributions and the ROI do not change.

| Straight-line trend + | Validation MAPE | Window 1 | Window 2 | Window 3 | Bias |
|---|---|---|---|---|---|
| no correction | 12.2% | 13.8% | 10.7% | 12.0% | −3.2% |
| correction over 4 weeks | 12.0% | 11.5% | 10.4% | 14.0% | +3.2% |
| **correction over 8 weeks** | **10.4%** | 12.0% | 10.6% | 8.6% | −0.3% |
| correction over 12 weeks | 11.1% | 11.9% | 12.8% | 8.4% | −3.1% |

**Chosen at this step: 8 weeks (replaced in Step 4).** Lowest validation error, better in all three windows, and almost no bias. (Four weeks reacts to single noisy weeks; twelve weeks reacts too slowly.) The same correction on the changepoint trends was always worse.

## Step 3: strength of the ROI prior

| Setting | Validation MAPE | Bias | Media share | Meta ROI |
|---|---|---|---|---|
| ROI prior 1.5 + lift | 12.2% | −2.1% | 8% | 1.4 |
| **ROI prior 3.0 + lift** | **12.2%** | −3.2% | **17%** | **2.2** |
| ROI prior 5.0 + lift | 12.6% | −4.7% | 29% | 2.8 |
| ROI prior 3.0, no lift calibration | 12.2% | −3.3% | 21% | 4.0 |

(Before the level correction; it does not change this ranking.) **Chosen: 3.0 with lift calibration.** 1.5 and 3.0 forecast equally well and 5.0 is a little worse, so the data cannot choose clearly by accuracy. 3.0 is chosen because its Meta ROI is closest to the lift test and its media share is in the usual range for a consumer brand. Without calibration, Meta ROI rises to 4.0, far from the experiment.

## Step 4: level correction and festive weeks (5 windows)

The rolling backtest showed a 20% error for January–March 2023. The model itself forecast that window well (6.6%); the level correction caused the error. Its last 8 weeks were Diwali, the November build-up, Black Friday and Cyber week, which the model under-fits, so it pushed the forecast up by ₹3.4 crore a week. Three validation windows were not enough to see this, so the correction was chosen again on **5 windows** (training ends 72, 60, 48, 36 and 24 weeks before the end; two windows start right after a festive season).

| Level correction | 5-window MAPE | Jan–Mar 2023 | Apr–Jun 2023 | Jun–Sep 2023 | Sep–Nov 2023 | Dec 2023–Feb 2024 | Bias |
|---|---|---|---|---|---|---|---|
| none | 10.4% | 6.6% | 8.7% | 13.8% | 10.7% | 12.0% | +0.5% |
| 8 weeks, mean, all weeks (Step 2 choice) | 11.5% | 19.6% | 6.9% | 12.0% | 10.6% | 8.6% | +5.2% |
| 8 weeks, median, all weeks | 11.6% | 21.0% | 5.1% | 12.1% | 10.6% | 9.3% | +3.4% |
| 8 weeks, mean, festive weeks left out | 10.2% | 9.6% | 6.9% | 12.0% | 10.6% | 11.9% | +0.6% |
| **8 weeks, median, festive weeks left out** | **10.1%** | 9.9% | 5.1% | 12.1% | 10.6% | 12.9% | **+0.1%** |
| 12 weeks, mean, all weeks | 11.6% | 17.3% | 7.7% | 11.9% | 12.8% | 8.4% | +3.1% |
| 12 weeks, median, festive weeks left out | 10.2% | 6.4% | 5.1% | 12.3% | 14.4% | 12.9% | −2.1% |

**Chosen: median miss of the last 8 non-festive weeks.** It is the best on 5 windows and has almost no bias. The median keeps one odd week from moving the correction; leaving out festive weeks removes the post-festive problem. The Step 2 choice (mean, all weeks) was worse than no correction at all on 5 windows, so it was replaced.

## Step 5: Shopping and PMax joined or as two inputs (23 Dec)

PMax (Google Performance Max) is a campaign type that runs across many channels, not a channel and not part of Shopping. Most brands moved their Shopping budget to it from April 2022. Both versions use the same data, priors and settings.

| | Joined | Two inputs |
|---|---|---|
| Success criteria passed | 10 of 10 | 10 of 10 |
| Holdout MAPE (without level correction) | **7.8%** (9.6%) | 9.0% (11.6%) |
| Rolling backtest, 60 weeks | **9.6%** | 10.1% |
| Media share of sales | 22% (90%: 11–35%) | 16% (90%: 8–28%) |
| ROI (90% range) | 4.6 for both (1.6–8.0) | Shopping 3.0 (0.3–6.9), PMax 2.7 (0.4–5.6) |
| Meta ROI (lift test 1.86) | 1.99 | 1.98 |
| Recovery test, truth like the fitted model | Shopping + PMax 29% too low | Shopping +1%, PMax 53% too low |
| Order of ROIs under other priors | Always the same | Shopping, PMax and Facebook change places |

**Chosen: two inputs.** The reason is meaning, not accuracy: PMax is a campaign type, so its spend should not be reported as Shopping. The price is a weaker forecast (still within the 10% target on the holdout) and an uncertain PMax ROI. PMax ran in only 97 of the 170 training weeks. A lift test on PMax would help most. Leaving PMax out was not an option: ₹40 crore of spend would be missing, and most of its sales would be counted as baseline sales (tested on 23 Dec: holdout MAPE 9.1%, media share 13%).

## Final result (`model_evaluation.md`, `backtest_summary.csv`)

| | MAPE | Accuracy (100 − WAPE) | Bias |
|---|---|---|---|
| Holdout, last 12 weeks, with level correction | **9.0%** | 90.6% | −8.2% |
| Holdout without level correction | 11.6% | 87.9% | −11.4% |
| Rolling backtest, 60 weeks (5 windows) | 10.1% | 88.7% | +0.2% |

Notes:
- With Shopping and PMax joined, the Step 2 correction gave a holdout MAPE of 7.0% (17 Dec run) and the final correction 7.8%. The final correction is better on the 5 windows; the holdout was not used to choose.
- The 5 backtest windows are the same as the Step 4 windows, so the backtest is no longer an independent test; the holdout is. The holdout is below the 10% target; the backtest is just above it (10.1%).
