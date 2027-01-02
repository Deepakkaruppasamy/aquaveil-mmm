# How to keep improving the model

Where the model stands after Phase 5 and what would make it better, most valuable first. Numbers from `model_evaluation.md` and `backtest_summary.csv`.

## Where it stands

| Area | Now | Weak spot |
|---|---|---|
| Forecast accuracy | Holdout MAPE 7.2% (accuracy 92.6%); rolling backtest 7.8% (92.1%), small bias | Only three Diwali seasons; sudden level changes are followed a few weeks late |
| Uncertainty | 90% interval holds 80% of backtest weeks (a little too narrow) | The real error is sometimes larger than the range says |
| Channel ROI | Meta inside the lift test range (2.84 vs 1.86); Shopping first under every setting | ROI levels follow the ROI prior and the size of the Diwali peak (Shopping 6.1–10.2); Search, Facebook and PMax change places |
| Media share | 35% (90%: 23–49%) | The data cannot pin this down alone; it depends on the ROI prior (23–44%) |
| Convergence | R-hat ≤ 1.005, 0 divergences | None |

The biggest limits come from the **data**, not the model settings. More data or experiments improve the model more than further tuning.

## 1. Better data (largest gains)

1. **More lift tests.** One geo test each on Shopping (first, because its ROI of 8 is high and carries the plan), PMax and Search (switch off or double spend in some cities for 4–6 weeks). Each test is added like the Meta test and pins that channel's ROI. This is the only way to narrow the ROI ranges honestly.
2. **Brand-level (hierarchical) model.** The dataset sums 15 brands. A model per brand that shares information across brands has about 15 times more data points to separate the channels.
3. **The reasons behind level changes.** The jump in sales from December 2023 is not explained by any input. A record of price changes, new products, distribution gains and competitor events would let the model explain it instead of the level correction absorbing it.
4. **Real Indian sales.** Weekly sales of an Indian home-care brand would replace the size that we chose for the Diwali peak.
4. **Real offline data.** TV GRPs, outdoor sites and sampling volumes instead of synthetic spend. Until then, results for TV, Outdoor and Sampling describe the simulation only.
5. **Exposure, not only spend.** Impressions or GRPs per week remove the effect of changing media prices.
6. **Longer history.** Every extra year adds one more festive season to learn the peak weeks from.

## 2. Model changes to test (on validation windows, like Phase 5)

7. ~~**Post-festive weeks.**~~ **Done.** With the Indian season the forecast after the festive weeks is no longer a problem (Jan–Mar 2023 window: 6.3%).
8. **Peak weeks.** The Diwali weeks rest on three seasons only. Options: separate effects per event year, or media effects that are stronger in sale weeks.
9. **Time-varying baseline with tuned priors.** With the Western season it did not converge; the trend with change points now does part of this job. A longer length scale or fewer basis functions may work and would replace the level correction.
10. **Multiplicative model (log link).** Media effects that grow with the size of the business; compare with the current additive model.
11. **Other response shapes.** Hill saturation and delayed adstock, compared by leave-one-out cross-validation (ArviZ `loo`) as well as backtest error.
12. **Time-varying media effects.** Lets a channel's effectiveness change over the years (for example as Instagram matured).

## 3. Checks to add to the evaluation

13. ~~**Parameter recovery test.**~~ **Done (`make recovery`, repeated 2 Jan).** Truth like the fitted model: 9 of 9 true ROIs inside their 90% range, typical error 18%. Very different truth: 9 of 9 inside (wide ranges; Search is too low), typical error 41%.
14. ~~**Prior sensitivity.**~~ **Done (`make sensitivity`, repeated 2 Jan).** Shopping is 1st in all 6 settings; Search, Facebook and PMax change places. Carry-over priors do not matter (about 4%). The ROI *level* follows the ROI prior (Shopping 6.1 at prior 2, 10.2 at prior 5; PMax 1.3 and 4.6), and Facebook depends on the lift test (7.3 without it).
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
