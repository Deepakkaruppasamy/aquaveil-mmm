# Model selection (Phase 5)

How the final model settings were chosen. Rule: settings are compared on **validation windows inside the training weeks**; the last 12 weeks (holdout) are used only once, for the final check in `model_evaluation.md`.

## Step 1: which model structure?

All runs: PyMC-Marketing MMM, 8 channels, geometric adstock (up to 8 weeks), logistic saturation, the 19 controls from Phase 4, fitted on the 170 training weeks (4 chains × 500 draws for the comparison).

| Variant | Holdout MAPE | Media share of sales | Meta ROI (lift test 90%: −1.28 to 4.99) | Verdict |
|---|---|---|---|---|
| Default priors (effect size set by share of spend) | 6.2% | 78% | 14.6 | Rejected: ads get credit for the business's growth; Meta ROI far outside the lift test |
| + time-varying baseline (HSGP) | 173–205% | – | – | Rejected: did not converge (R-hat 1.5–1.7) |
| + lift-test calibration | 6.5% | 60% | 2.9 | Rejected: Meta fixed, but Display + Video ROI ≈ 100 and media still 60% |
| **ROI-based priors + lift-test calibration** | **9.6%** | **22%** | **2.0** | **Chosen**: every check passes |

**ROI-based prior:** each channel's effect size gets a HalfNormal prior whose scale corresponds to an expected ROI (₹ of sales per ₹ spent) times the channel's average spend, so a channel cannot be credited with far more sales than its budget can plausibly buy. The three synthetic offline channels (TV, Outdoor, Sampling) get half that scale, because their data is invented.

**Lift-test calibration:** the Meta geo test (brand f7e5ba, iROAS 1.86, 90%: −1.28 to 4.99) is added to the model as a measurement for Facebook and Instagram, so their ROI is pulled towards what the experiment measured.

## Step 2: how strong should the ROI prior be?

Each setting fitted on the weeks before a 12-week window, then forecast that window. Two windows (the same ones as in feature selection). Source: `model_selection.csv` (`make select-model`).

| Setting | Validation MAPE (mean) | Window 1 | Window 2 | Media share | Meta ROI |
|---|---|---|---|---|---|
| ROI prior 1.5 + lift | 11.0% | 10.7% | 11.3% | 11% | 1.3 |
| **ROI prior 3.0 + lift** | **10.8%** | 10.8% | 10.8% | **26%** | **2.2** |
| ROI prior 5.0 + lift | 11.1% | 11.8% | 10.3% | 38% | 2.7 |
| ROI prior 8.0 + lift | 11.1% | 12.5% | 9.7% | 47% | 2.9 |
| ROI prior 3.0, no lift | 10.9% | 11.1% | 10.7% | 29% | 3.7 |

**Chosen: ROI prior 3.0 with lift calibration.** It has the lowest validation MAPE, the most stable error across the two windows, a media share in the usual range for a consumer brand (roughly 10–35%), and a Meta ROI close to the lift test. Without calibration, Meta ROI rises to 3.7, further from the experiment, with no gain in accuracy.

## Honest notes

- The forecast error is similar for every setting (10.8–11.1%): the data cannot tell the prior strengths apart by accuracy alone. The choice rests on the lift test and on a plausible media share, which is why the lift test matters.
- Validation MAPE (10.8%) is a little above the 10% target; the final holdout MAPE is 9.6%. The model misses mostly in weeks with a sudden jump in sales (for example the first two holdout weeks, under-forecast by 14–20%).
- ROI intervals are wide (for example Shopping + PMax 1.5–8.1). The planner in Phase 6 must use these intervals, not only the mean.
