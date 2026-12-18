# Model card: Aquaveil media mix model

| | |
|---|---|
| **Model** | Bayesian media mix model, PyMC-Marketing 1.6 (`MMM`), file `models/mmm_aquaveil_india.nc` (built by `make train`, not in Git) |
| **Purpose** | Estimate how much each advertising channel adds to Aquaveil's weekly net sales, its ROI and its diminishing returns, so the spend planner (Phase 6) can suggest a better budget split |
| **Owner** | Deepak K, Kongu Engineering College (mentors: Madhav, Susilasha) |
| **Date** | 17 Dec 2026 |

## Data

- Dataset `aquaveil_india`: 15 brands of the Conjura MMM dataset summed and converted to INR (₹78.71 per $, ₹100.94 per £), 182 weeks (23 Nov 2020 – 19 May 2024).
- Training: first 170 weeks. Holdout test: last 12 weeks (26 Feb – 19 May 2024).
- Target: weekly net sales (₹). Inputs: the 27 Phase 4 features (`docs/features/feature_dictionary.csv`).
- **Synthetic parts:** TV, Outdoor and Sampling spend and the distribution, stock-out and competitor controls are generated to complete the business story. Results for these (marked *) describe the simulation, not the real market.

## Structure

- **Channels (8):** Shopping + PMax, Facebook, Instagram, Search, Display + Video (YouTube), TV*, Outdoor*, Sampling*.
- **Carry-over:** geometric adstock, up to 8 weeks; Beta priors from the EDA (Shopping and Search short, Facebook and Instagram longer).
- **Diminishing returns:** logistic saturation per channel.
- **Effect size prior:** HalfNormal scaled to an expected ROI of 3 × the channel's average spend (half for synthetic channels).
- **Controls (19):** trend, 3 yearly season waves, Black Friday week, Cyber week, November build-up, Diwali week, 4 promotion types, discount rate, distribution, stock-out days, competitor ad spend.
- **Calibration:** Meta geo lift test (iROAS 1.86, 90%: −1.28 to 4.99) for Facebook and Instagram.
- **Forecast level correction:** forecasts are shifted by the average miss over the last 8 training weeks (₹+1.2 crore a week for the holdout). Forecast only; contributions and ROI are unchanged.
- **Sampling:** NUTS, 4 chains × 1,000 draws after 1,500 tuning steps, target accept 0.95, seed 20261217.
- How the settings were chosen: `model_selection.md`. What would improve it further: `model_improvements.md`.

## Results (`model_evaluation.md`, `make evaluate-model`)

| Success criterion | Result |
|---|---|
| MAPE ≤ 10% on the last 12 weeks | **7.0%** with the level correction (9.6% without); all 12 weeks inside the 90% interval |
| Convergence | R-hat ≤ 1.003, ESS ≥ 1,036, 0 divergences, BFMI ≥ 0.83 |
| Channel ROI agrees with the lift test | Meta ROI **1.99** (90%: 0.61–3.58) vs lift test 1.86 |
| Contributions add up to sales | Yes, every draw and week |

**Accuracy** (`accuracy.csv`, `backtest_summary.csv`):

| | MAPE | Accuracy (100 − WAPE) | Bias |
|---|---|---|---|
| Training weeks (in-sample) | 10.3% | 89.5% | +1.0% |
| Holdout, last 12 weeks | 7.0% | 92.6% | −5.3% |
| Rolling backtest, 60 weeks | 11.4% | 87.6% | +5.1% |

The backtest is the most realistic figure for a new quarter: about 88% accurate, better than every naive forecast on average (best naive: 18.8% MAPE). On the holdout alone, the model is level with simply repeating last week's sales (7.2%).

- Media drives about **22%** of sales (90%: 11–35%); the rest is baseline (brand demand, season, sale weeks, price).
- ROI (₹ of sales per ₹ spent, training weeks): Shopping + PMax 4.7, Facebook 2.4, Search 1.8, Instagram 1.3, Display + Video 1.3, Outdoor* 0.6, TV* 0.5, Sampling* 0.2.
- Shopping + PMax gets 49% of the spend but delivers 74% of the media effect, and its response curve has the most room before it flattens.

## Limits and how to use it

- **Wide uncertainty.** ROI intervals are wide (Shopping + PMax 1.5–8.1). Decisions should use the intervals; the planner shows them.
- **Correlation, not experiment.** Only Meta has a lift test. Other channels' ROIs come from the weekly data and the priors; a new geo test (for example on Shopping + PMax or Search) would make them more reliable.
- **Priors matter.** The data alone cannot tell how much of sales is media (validation MAPE is about 11% for media shares from 11% to 47%). The chosen ROI prior is supported by the lift test, not by accuracy alone.
- **Level changes and peaks.** A sudden change in the sales level is followed only through the level correction, a few weeks late. January after the festive peak is the hardest period (19% backtest error); Black Friday weeks have a 16.5% training error.
- **Holdout was used twice.** The trend refinement was made after the first holdout check (chosen on validation windows only), so the holdout figure is slightly optimistic; use the backtest figure.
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
make select-model      # optional: validation comparison (about 25 minutes)
```

Notebook: `notebooks/03_mmm.ipynb` (VS Code or Google Colab).
