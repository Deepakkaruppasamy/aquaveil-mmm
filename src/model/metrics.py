"""Accuracy metrics for weekly sales forecasts (used by evaluate_mmm.py and backtest_mmm.py).

All take arrays of actual and predicted weekly sales (₹). Percent errors use the actual week as the base.
  MAPE      mean absolute % error per week (the project's success metric, target ≤ 10%)
  WAPE      total absolute error ÷ total sales (big weeks count more; not inflated by small weeks)
  accuracy  100 − WAPE: share of sales the forecast got right
  bias      mean signed % error (negative = forecast too low)
  MAE/RMSE  average error in ₹ crore a week (RMSE punishes big misses more)
  R²        share of week-to-week variation explained
  coverage  share of weeks inside the 90% interval (should be near 90%)
"""
import numpy as np

CR = 1e7


def accuracy_table(actual, pred, lo=None, hi=None) -> dict:
    actual, pred = np.asarray(actual, float), np.asarray(pred, float)
    err = pred - actual
    out = {"weeks": len(actual),
           "MAPE_%": np.mean(np.abs(err) / actual) * 100,
           "WAPE_%": np.abs(err).sum() / actual.sum() * 100,
           "accuracy_%": 100 - np.abs(err).sum() / actual.sum() * 100,
           "bias_%": np.mean(err / actual) * 100,
           "MAE_cr": np.mean(np.abs(err)) / CR,
           "RMSE_cr": np.sqrt(np.mean(err ** 2)) / CR,
           "R2": 1 - (err ** 2).sum() / ((actual - actual.mean()) ** 2).sum() if len(actual) > 1 else np.nan}
    if lo is not None and hi is not None:
        lo, hi = np.asarray(lo, float), np.asarray(hi, float)
        out["coverage_90_%"] = np.mean((actual >= lo) & (actual <= hi)) * 100
        out["interval_width_%"] = np.mean((hi - lo) / actual) * 100
    return out


def naive_forecasts(history, horizon: int) -> dict:
    """Simple forecasts a model should beat, made only from the weeks before the forecast window."""
    history = np.asarray(history, float)
    out = {"naive: repeat last week": np.repeat(history[-1], horizon),
           "naive: average of last 12 weeks": np.repeat(history[-12:].mean(), horizon)}
    if len(history) >= 52:
        out["naive: same weeks last year"] = history[len(history) - 52: len(history) - 52 + horizon]
    return out
