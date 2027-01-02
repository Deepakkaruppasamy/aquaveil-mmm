# Model selection (Phase 5)

How the final model settings were chosen. Rule: settings are compared on **validation windows inside the training weeks**; the last 12 weeks (holdout) are used only for the final check in `model_evaluation.md`.

**Validation windows:** the model is fitted on the weeks before a cut-off and forecasts the next 12 weeks. Three windows: 19 Jun – 4 Sep 2023, 11 Sep – 27 Nov 2023 and 4 Dec 2023 – 19 Feb 2024. Step 4 uses 5 windows (below). Source: `model_selection.csv` (`make select-model`, about 35 minutes; 4 chains × 500 draws per fit).

## Step 0: model structure (first version)

These runs were made on 17 Dec with the Western-season data and were not repeated. Steps 1–4 were repeated on 28 Dec with the Indian season, and other settings were chosen for the trend and the level correction.

All runs: PyMC-Marketing MMM, 8 channel groups (Shopping and PMax joined), geometric adstock (up to 8 weeks), logistic saturation, the 19 controls from Phase 4, fitted on the 170 training weeks.

| Variant | Holdout MAPE | Media share of sales | Meta ROI (lift test 90%: −1.28 to 4.99) | Verdict |
|---|---|---|---|---|
| Default priors (effect size set by share of spend) | 6.2% | 78% | 14.6 | Rejected: ads get credit for the business's growth; Meta ROI far outside the lift test |
| + time-varying baseline (HSGP) | 173–205% | – | – | Rejected: did not converge (R-hat 1.5–1.7) |
| + lift-test calibration | 6.5% | 60% | 2.9 | Rejected: Meta fixed, but Display + Video ROI ≈ 100 and media still 60% |
| **ROI-based priors + lift-test calibration** | **9.6%** | **22%** | **2.0** | **Chosen**: every check passes |

**ROI-based prior:** each channel's effect size gets a HalfNormal prior whose scale corresponds to an expected ROI times the channel's average spend, so a channel cannot be credited with far more sales than its budget can plausibly buy. The synthetic offline channels (TV, Outdoor, Sampling) get half that scale.

**Lift-test calibration:** the Meta geo test (brand f7e5ba, iROAS 1.86, 90%: −1.28 to 4.99) is added as a measurement for Facebook and Instagram.

## Step 1: trend

Trend changepoints let the slope of the growth line change at evenly spaced dates (Normal(0, sigma) prior on each change).

| Trend | Validation MAPE | Window 1 | Window 2 | Window 3 | Bias |
|---|---|---|---|---|---|
| **4 changepoints, sigma 0.3, up to 90%** | **9.1%** | **10.7%** | **13.4%** | **3.3%** | **-3.2%** |
| 8 changepoints, sigma 0.3, up to 90% | 9.2% | 10.5% | 13.6% | 3.4% | -3.1% |
| 4 changepoints, sigma 0.3, up to 80% | 9.8% | 11.4% | 13.8% | 4.3% | -3.5% |
| 8 changepoints, sigma 0.3, up to 80% | 10.3% | 11.0% | 14.6% | 5.3% | -4.5% |
| 4 changepoints, sigma 0.1, up to 80% | 10.5% | 13.6% | 10.5% | 7.3% | -2.1% |
| 8 changepoints, sigma 0.1, up to 80% | 10.8% | 13.5% | 11.0% | 7.8% | -2.5% |
| straight-line trend | 10.9% | 11.6% | 11.0% | 10.2% | -4.6% |

**Chosen: 4 changepoints, sigma 0.3, up to 90% of the weeks.** On the Western-season data (23 Dec) the straight line was chosen, because the large November peaks made a bending trend unstable. Without them the bending trend follows the growth better.

## Step 2: level correction (forecast only)

The forecast is shifted by the model's miss (actual − fitted) over the last few training weeks. This changes only the forecast, not the contributions or the ROI. In the three windows of Step 1, the correction over 4 weeks was best for every trend (7.9% with the chosen trend; 8 weeks 8.5%, 12 weeks 9.5%). The final choice is made in Step 4 on 5 windows.

## Step 3: strength of the ROI prior

| Setting | Validation MAPE | Bias | Media share | Meta ROI |
|---|---|---|---|---|
| ROI prior 1.5 | 9.1% | -3.0% | 14.6% | 1.6 |
| **ROI prior 3.0** | **9.2%** | **-3.2%** | **30.6%** | **2.4** |
| ROI prior 3.0, no lift calibration | 9.2% | -3.1% | 35.2% | 4.3 |
| ROI prior 5.0 | 9.3% | -3.3% | 40.9% | 2.8 |

(Before the level correction.) **Kept: 3.0 with lift calibration.** All settings forecast equally well (9.1–9.3%), while the media share goes from 15% to 41%. **So the forecast error cannot tell how much of sales comes from ads.** That level comes from the prior and the lift test. This is a limit of the model.

## Step 4: level correction on 5 windows

Training ends 72, 60, 48, 36 and 24 weeks before the end of the data. "Festive" = the flagged Diwali and small-festival weeks.

| Level correction | 5-window MAPE | Jan–Mar 2023 | Mar–Jun 2023 | Jun–Sep 2023 | Sep–Nov 2023 | Dec 2023–Feb 2024 | Bias |
|---|---|---|---|---|---|---|---|
| **level correction (4 weeks, median, all weeks)** | **8.0%** | **6.3%** | **9.7%** | **9.7%** | **10.9%** | **3.2%** | **1.2%** |
| level correction (4 weeks, median, festive weeks left out) | 8.1% | 6.3% | 6.0% | 9.7% | 15.5% | 3.2% | -0.6% |
| level correction (8 weeks, mean, all weeks) | 8.2% | 6.2% | 9.0% | 10.0% | 11.7% | 3.8% | 1.4% |
| level correction (8 weeks, median, all weeks) | 8.2% | 6.3% | 6.8% | 10.6% | 13.8% | 3.4% | 0.6% |
| level correction (8 weeks, median, festive weeks left out) | 8.3% | 6.3% | 6.8% | 10.6% | 14.4% | 3.2% | 0.2% |
| level correction (4 weeks, mean, festive weeks left out) | 8.3% | 7.3% | 5.8% | 9.7% | 15.4% | 3.3% | -0.1% |
| level correction (8 weeks, mean, festive weeks left out) | 8.4% | 6.2% | 8.6% | 10.0% | 14.2% | 3.1% | 0.1% |
| level correction (4 weeks, mean, all weeks) | 8.7% | 7.3% | 12.2% | 9.7% | 10.8% | 3.3% | 2.2% |
| level correction (12 weeks, median, festive weeks left out) | 8.7% | 6.5% | 6.9% | 10.5% | 16.1% | 3.3% | -0.4% |
| level correction (12 weeks, median, all weeks) | 8.9% | 6.6% | 7.9% | 10.6% | 16.1% | 3.2% | 0.2% |
| no level correction | 9.0% | 7.2% | 10.4% | 10.8% | 13.5% | 3.2% | 1.2% |
| level correction (12 weeks, mean, festive weeks left out) | 9.2% | 7.3% | 9.4% | 10.1% | 16.0% | 3.4% | -0.0% |
| level correction (12 weeks, mean, all weeks) | 9.2% | 7.7% | 9.9% | 10.1% | 15.3% | 3.2% | 1.0% |

**Chosen: median miss of the last 4 weeks.** The best options differ by only 0.1–0.3 points, so this choice is not critical.

## Step 5: Shopping and PMax joined or as two inputs (23 Dec, Western-season data)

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

The settings on this page were chosen for version 2.0 of the model (28 December). On 31 December and 2 January the season and the offline ad plan in the data changed and the model was trained again **with the same settings**. The comparisons above were not repeated.

| | MAPE, version 2.0 | MAPE, version 3.0 (live) | Accuracy, 3.0 (100 − WAPE) | Bias, 3.0 |
|---|---|---|---|---|
| Holdout, last 12 weeks, with level correction | 6.2% | **7.2%** | 92.6% | −5.5% |
| Holdout without level correction | 7.9% | 8.7% | 91.0% | −7.9% |
| Rolling backtest, 60 weeks (5 windows) | 8.0% | 7.8% | 92.1% | +1.5% |

Notes:
- With the settings of 23 Dec, the holdout MAPE on the Indian-season data was 12.1%. The new settings were chosen on the validation windows only, but after this result was seen.
- The 5 backtest windows are the same as the Step 4 windows, so the backtest is no longer an independent test; the holdout is. Both are below the 10% target.
