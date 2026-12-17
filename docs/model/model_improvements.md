# How to keep improving the model

Where the model stands after Phase 5 and what would make it better, most valuable first. Numbers from `model_evaluation.md` and `backtest_summary.csv`.

## Where it stands

| Area | Now | Weak spot |
|---|---|---|
| Forecast accuracy | Holdout MAPE 7.0% (accuracy 92.6%); rolling backtest 11.4% (87.6%) | January after the festive peak (19% error); Black Friday weeks (16.5% in training) |
| Uncertainty | 90% interval holds 88% of backtest weeks (well calibrated) | Intervals are wide: ±22% of weekly sales |
| Channel ROI | Meta agrees with the lift test (1.99 vs 1.86) | Other channels have wide ranges (Shopping + PMax 1.5–8.1) |
| Media share | 22% (90%: 11–35%) | The data cannot pin this down alone; it depends on the ROI prior |
| Convergence | R-hat ≤ 1.003, 0 divergences | None |

The biggest limits come from the **data**, not the model settings. More data or experiments improve the model more than further tuning.

## 1. Better data (largest gains)

1. **More lift tests.** One geo test each on Shopping + PMax and Search (switch off or double spend in some cities for 4–6 weeks). Each test is added like the Meta test and pins that channel's ROI. This is the only way to narrow the ROI ranges honestly.
2. **Brand-level (hierarchical) model.** The dataset sums 15 brands. A model per brand that shares information across brands has about 15 times more data points to separate the channels.
3. **The reasons behind level changes.** The jump in sales from December 2023 is not explained by any input. A record of price changes, new products, distribution gains and competitor events would let the model explain it instead of the level correction absorbing it.
4. **Real offline data.** TV GRPs, outdoor sites and sampling volumes instead of synthetic spend. Until then, results for TV, Outdoor and Sampling describe the simulation only.
5. **Exposure, not only spend.** Impressions or GRPs per week remove the effect of changing media prices.
6. **Longer history.** Every extra year adds one more festive season to learn the peak weeks from.

## 2. Model changes to test (on validation windows, like Phase 5)

7. **Post-festive weeks.** The level correction after a peak picks up the peak's misses (January window: 19%). Leave event weeks out of the correction, or add a post-peak dip feature.
8. **Peak weeks.** Black Friday and Diwali weeks have the largest errors. Options: separate effects per event year, or media effects that are stronger in sale weeks.
9. **Time-varying baseline with tuned priors.** The default version did not converge; a longer length scale or fewer basis functions may work and would replace the level correction.
10. **Multiplicative model (log link).** Media effects that grow with the size of the business; compare with the current additive model.
11. **Other response shapes.** Hill saturation and delayed adstock, compared by leave-one-out cross-validation (ArviZ `loo`) as well as backtest error.
12. **Time-varying media effects.** Lets a channel's effectiveness change over the years (for example as Instagram matured).

## 3. Checks to add to the evaluation

13. **Parameter recovery test.** Simulate sales from known ROIs, fit the model and check that it finds them. This shows whether the model can separate the channels at all with this much data.
14. **Prior sensitivity.** Refit with the ROI prior at 2 and 5 and the adstock priors widened; report how much each channel's ROI moves. Channels that move a lot are driven by the prior, not the data.
15. **Planner back-check.** After a budget change is made, compare the sales the planner predicted with what happened.

## 4. Keeping it current

16. **Refit every quarter** (or when 12 new weeks arrive) and rerun `make evaluate-model` and `make backtest`.
17. **Watch the forecast error.** If the 12-week MAPE goes above 12% two quarters in a row, review the inputs before trusting new ROI numbers.
18. **Version the model.** Keep each fitted model with its date and evaluation report, so ROI changes can be traced.

## How the model is evaluated now

| Check | Command | What it shows |
|---|---|---|
| 10 success criteria | `make evaluate-model` | Convergence, holdout MAPE, interval coverage, R², contributions, media share, lift test |
| Accuracy table | `make evaluate-model` | MAPE, WAPE, accuracy (100 − WAPE), bias, MAE, RMSE, R², coverage for training and holdout weeks |
| Naive comparison | `make evaluate-model` | Holdout error vs repeat-last-week, 12-week average and same-weeks-last-year forecasts |
| Rolling backtest | `make backtest` | Accuracy over 5 windows (60 weeks) vs the naive forecasts |
| Model selection | `make select-model` | Every setting compared on 3 validation windows |
| Unit tests | `make test` | Priors, lift calibration, metrics, feature list |
