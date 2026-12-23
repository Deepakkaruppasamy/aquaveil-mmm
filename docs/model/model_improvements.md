# How to keep improving the model

Where the model stands after Phase 5 and what would make it better, most valuable first. Numbers from `model_evaluation.md` and `backtest_summary.csv`.

## Where it stands

| Area | Now | Weak spot |
|---|---|---|
| Forecast accuracy | Holdout MAPE 9.0% (accuracy 90.6%); rolling backtest 10.1% (88.7%), almost no bias | Black Friday weeks (16.7% in training); sudden level changes are followed a few weeks late |
| Uncertainty | 90% interval holds 88% of backtest weeks (well calibrated) | Intervals are wide: ±22% of weekly sales |
| Channel ROI | Meta agrees with the lift test (1.98 vs 1.86); Search, Instagram and YouTube keep their places under every prior tested | ROI levels follow the ROI prior; ranges are wide (Shopping 0.3–6.9, PMax 0.4–5.6); Shopping, PMax and Facebook change order with the priors |
| Media share | 16% (90%: 8–28%) | The data cannot pin this down alone; it depends on the ROI prior |
| Convergence | R-hat ≤ 1.005, 0 divergences | None |

The biggest limits come from the **data**, not the model settings. More data or experiments improve the model more than further tuning.

## 1. Better data (largest gains)

1. **More lift tests.** One geo test each on PMax, Shopping and Search (switch off or double spend in some cities for 4–6 weeks). Each test is added like the Meta test and pins that channel's ROI. This is the only way to narrow the ROI ranges honestly.
2. **Brand-level (hierarchical) model.** The dataset sums 15 brands. A model per brand that shares information across brands has about 15 times more data points to separate the channels.
3. **The reasons behind level changes.** The jump in sales from December 2023 is not explained by any input. A record of price changes, new products, distribution gains and competitor events would let the model explain it instead of the level correction absorbing it.
4. **Real offline data.** TV GRPs, outdoor sites and sampling volumes instead of synthetic spend. Until then, results for TV, Outdoor and Sampling describe the simulation only.
5. **Exposure, not only spend.** Impressions or GRPs per week remove the effect of changing media prices.
6. **Longer history.** Every extra year adds one more festive season to learn the peak weeks from.

## 2. Model changes to test (on validation windows, like Phase 5)

7. ~~**Post-festive weeks.**~~ **Done (18 Dec).** The level correction now uses the median miss of the last 8 non-festive weeks. Jan–Mar 2023 window: 19.6% → 9.9%; 5-window MAPE 11.5% → 10.1% (`model_selection.md`, Step 4).
8. **Peak weeks.** Black Friday and Diwali weeks have the largest errors. Options: separate effects per event year, or media effects that are stronger in sale weeks.
9. **Time-varying baseline with tuned priors.** The default version did not converge; a longer length scale or fewer basis functions may work and would replace the level correction.
10. **Multiplicative model (log link).** Media effects that grow with the size of the business; compare with the current additive model.
11. **Other response shapes.** Hill saturation and delayed adstock, compared by leave-one-out cross-validation (ArviZ `loo`) as well as backtest error.
12. **Time-varying media effects.** Lets a channel's effectiveness change over the years (for example as Instagram matured).

## 3. Checks to add to the evaluation

13. ~~**Parameter recovery test.**~~ **Done (18 Dec, `make recovery`).** In both scenarios every true ROI was inside its 90% range, so the ranges are honest. When the truth is like the fitted model, the median error is 9%, but PMax comes out 53% too low. When five inputs are changed a lot, the estimates move only part of the way (Facebook, Instagram and Search 43–61% too low) and the order of Facebook, Instagram and Search is not found. The data alone cannot separate these channels well; lift tests can (item 1).
14. ~~**Prior sensitivity.**~~ **Done (18 Dec, `make sensitivity`).** Shopping (1st–2nd), PMax (1st–3rd) and Facebook (1st–3rd) change places between the 6 settings; Search is always 4th, Instagram and YouTube 5th–6th. Carry-over priors do not matter (< 6% change). The ROI *level* follows the ROI prior (Shopping 1.9 at prior 2, 4.7 at prior 5; PMax 1.4 and 5.9), and Facebook depends on the lift test (4.3 without it). The planner should therefore use the ranges, not only the exact ROI.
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
| Recovery test | `make recovery` | Whether the model finds known ROIs in fake sales |
| Prior sensitivity | `make sensitivity` | How much each ROI depends on the priors and the lift test |
| Model selection | `make select-model` | Every setting compared on 3 or 5 validation windows |
| Unit tests | `make test` | Priors, lift calibration, metrics, feature list |
