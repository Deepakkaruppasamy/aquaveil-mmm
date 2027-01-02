# Monitoring report

Written by `python src/mlops/monitor.py` (`make monitor`).

**Watch** for model 3.0, trained until 2024-02-25. The model can be used. Keep an eye on changed inputs: Shopping spend, PMax (campaign) spend, Search spend, Display + Video (YouTube) spend, Discount.

New weeks: 12 (2024-02-26 to 2024-05-13). The data of this project ends there, so the 12 test weeks are used as the new weeks.

## Is the forecast still good?

| Check | Now | Limit | Result |
|---|---|---|---|
| Forecast error (MAPE), all new weeks | 7.2% | 10% or less | OK |
| Forecast error, last 4 weeks | 3.2% | 10% or less | OK |
| Forecast always too high or too low (bias) | 5.5% too low | 7.5% or less | OK |
| Weeks inside the 90% range | 83% | 75% or more | OK |
| New weeks since the training | 12 | fewer than 13 (one quarter) | OK |

## Do the inputs still look the same?

Compared with the last 52 training weeks. * = synthetic data.

| Input | Change of the average | Weeks outside the known range | p-value (KS test) | Result |
|---|---|---|---|---|
| Shopping spend | -38% | 9 | 0.000 | Watch |
| PMax (campaign) spend | +109% | 10 | 0.000 | Watch |
| Facebook spend | +12% | 0 | 0.062 | OK |
| Instagram spend | +19% | 0 | 0.044 | OK |
| Search spend | -36% | 3 | 0.000 | Watch |
| Display + Video (YouTube) spend | +101% | 1 | 0.001 | Watch |
| TV* spend | -8% | 0 | 0.440 | OK |
| Outdoor* spend | +24% | 0 | 0.949 | OK |
| Sampling* spend | +3% | 0 | 1.000 | OK |
| Discount | +6% | 0 | 0.006 | Watch |
| Distribution* | +1% | 0 | 0.001 | Watch |
| Empty shelves* | +117% | 0 | 0.949 | OK |
| Competitor ads* | -13% | 0 | 0.076 | OK |

**Watch** does not mean that something is wrong. These 12 weeks are from February to May, and a year also has the Diwali season, so some change is normal.
