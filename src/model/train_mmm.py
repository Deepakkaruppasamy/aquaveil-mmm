"""Phase 5: fit the Bayesian media mix model (PyMC-Marketing) on the 170 training weeks.

Usage (after make features): make train
Output: models/mmm_aquaveil_india.nc (posterior, compressed without loss to about 75 MB so it fits in Git), docs/model/priors.csv
"""
import sys
import time
import warnings
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from mmm_config import (ADSTOCK_BETA, CALIBRATE, CHANNELS, CONTROL_SIGMA, CONTROLS, CP_RANGE, CP_SIGMA,  # noqa: E402
                        DATASET, DOCS, EVENTS, FEATURES, L_MAX, LABEL, LEVEL_CORRECTION_WEEKS, LEVEL_SKIP_FESTIVE,
                        LEVEL_STAT, LIFT, META, MODEL_DIR, OFFLINE, ROI_PRIOR, SAMPLER, SYNTHETIC_SHRINK,
                        TIME_VARYING_INTERCEPT, TREND_CHANGEPOINTS)

warnings.filterwarnings("ignore")
from pymc_marketing.mmm import MMM, GeometricAdstock, LogisticSaturation  # noqa: E402

try:
    from pymc_extras.prior import Prior
except ImportError:   # older pymc-marketing
    from pymc_marketing.prior import Prior

MODEL_FILE = MODEL_DIR / f"mmm_{DATASET}.nc"


def load(k: int = TREND_CHANGEPOINTS):
    """Features, model inputs X (spend in ₹, controls, trend changepoints for the 170 training weeks) and sales y."""
    f = pd.read_csv(FEATURES, parse_dates=["week_start_date"])
    X = f[["week_start_date"] + [f"spend_{c}" for c in CHANNELS] + CONTROLS].rename(
        columns={f"spend_{c}": c for c in CHANNELS})
    X = add_changepoints(X, int((f["split"] == "train").sum()), k)
    y = f["net_sales"].rename("y")
    return f, X, y


def changepoint_columns(k: int = TREND_CHANGEPOINTS) -> list[str]:
    return [f"trend_cp_{i}" for i in range(1, k + 1)]


def add_changepoints(X: pd.DataFrame, n_train: int, k: int = TREND_CHANGEPOINTS, cp_range: float = CP_RANGE) -> pd.DataFrame:
    """Hinge features for a trend whose slope can change at k knots. Time runs 0..1 over the n_train training weeks
    (and past 1 in later weeks); knots are spread evenly up to cp_range, so they depend only on the training weeks."""
    X = X.copy()
    t = np.arange(len(X)) / (n_train - 1)
    for i, knot in enumerate(np.linspace(0, cp_range, k + 1)[1:], start=1):
        X[f"trend_cp_{i}"] = np.maximum(0.0, t - knot).round(6)
    return X


def control_columns(k: int = TREND_CHANGEPOINTS) -> list[str]:
    return CONTROLS + changepoint_columns(k)


def channel_sigma(X_train: pd.DataFrame, y_train: pd.Series, roi_prior: float = ROI_PRIOR,
                  synthetic_shrink: float = SYNTHETIC_SHRINK) -> np.ndarray:
    """ROI-based prior for each channel's effect size (saturation_beta, on the target scaled by its maximum).
    A channel returning `roi_prior` rupees per rupee at its average weekly spend, with the logistic saturation at
    about half its maximum, has beta = roi × mean spend ÷ (0.5 × max sales). HalfNormal(sigma) puts most weight
    below ~2 sigma, so very high ROI needs strong evidence. Synthetic channels are shrunk further."""
    beta = roi_prior * X_train[CHANNELS].mean() / (0.5 * float(np.abs(y_train).max()))
    beta[OFFLINE] *= synthetic_shrink
    return beta.to_numpy()


def lift_calibration(X_train: pd.DataFrame) -> pd.DataFrame:
    """The Meta lift test (brand f7e5ba: Meta switched on) as a calibration for Facebook and Instagram:
    from zero spend to the channel's average weekly spend, extra sales = iROAS × spend, sigma from the 90% range."""
    lift = pd.read_csv(LIFT).iloc[0]
    sd = (lift["iroas_high_90"] - lift["iroas_low_90"]) / (2 * 1.645)
    rows = []
    for c in META:
        dx = float(X_train[c].mean())
        rows.append({"channel": c, "x": 0.0, "delta_x": dx, "delta_y": lift["iroas"] * dx, "sigma": sd * dx})
    return pd.DataFrame(rows)


def build(X_train: pd.DataFrame, y_train: pd.Series | None = None, calibrate: bool = CALIBRATE,
          tvi: bool = TIME_VARYING_INTERCEPT, roi_prior: float = ROI_PRIOR, k: int = TREND_CHANGEPOINTS,
          cp_sigma: float = CP_SIGMA, adstock_strength: float = 1.0,
          synthetic_shrink: float = SYNTHETIC_SHRINK) -> tuple[MMM, pd.DataFrame]:
    """X_train must already have the changepoint columns for k (add_changepoints). adstock_strength < 1 widens the
    carry-over priors (same mean, more spread); used by the prior sensitivity check."""
    a = np.array([ADSTOCK_BETA[c][0] for c in CHANNELS]) * adstock_strength
    b = np.array([ADSTOCK_BETA[c][1] for c in CHANNELS]) * adstock_strength
    sigma = channel_sigma(X_train, y_train, roi_prior, synthetic_shrink)
    model_config = {
        "saturation_beta": Prior("HalfNormal", sigma=sigma, dims="channel"),
        "gamma_control": Prior("Normal", mu=0, sigma=np.array([CONTROL_SIGMA[c] for c in CONTROLS] + [cp_sigma] * k),
                               dims="control"),
    }
    adstock = GeometricAdstock(l_max=L_MAX, priors={"alpha": Prior("Beta", alpha=a, beta=b, dims="channel")})
    mmm = MMM(date_column="week_start_date", channel_columns=CHANNELS, control_columns=control_columns(k),
              adstock=adstock, saturation=LogisticSaturation(), model_config=model_config,
              time_varying_intercept=tvi)
    if calibrate:
        mmm.build_model(X_train, y_train)
        mmm.add_lift_test_measurements(lift_calibration(X_train))
    priors = pd.DataFrame({"channel": [LABEL[c] for c in CHANNELS], "adstock_alpha_beta_a": a, "adstock_alpha_beta_b": b,
                           "adstock_prior_mean": (a / (a + b)).round(2), "effect_halfnormal_sigma": sigma.round(3)})
    return mmm, priors


def residual_level(residual: np.ndarray, festive: np.ndarray, weeks: int = LEVEL_CORRECTION_WEEKS,
                   skip_festive: bool = LEVEL_SKIP_FESTIVE, stat: str = LEVEL_STAT) -> float:
    """Level correction from training-week misses (actual − fitted, ₹): mean (or median) of the last `weeks` weeks,
    leaving out festive weeks (sale and Diwali weeks, which the model fits less well) when skip_festive."""
    if not weeks:
        return 0.0
    r = residual[~festive] if skip_festive else residual
    r = r[-weeks:]
    return float(np.median(r) if stat == "median" else r.mean())


def festive_weeks(X: pd.DataFrame) -> np.ndarray:
    """True for weeks flagged as Black Friday, Cyber week, November build-up or Diwali."""
    return (X[EVENTS] != 0).any(axis=1).to_numpy()


def level_shift(mmm: MMM, X_train: pd.DataFrame, y_train: pd.Series, weeks: int = LEVEL_CORRECTION_WEEKS,
                skip_festive: bool = LEVEL_SKIP_FESTIVE) -> float:
    """Level correction in ₹ for a forecast: the median miss (actual − fitted) over the last `weeks` non-festive
    training weeks (LEVEL_STAT, LEVEL_SKIP_FESTIVE; 0 when off). Added to every forecast week; channel contributions are not changed."""
    if not weeks:
        return 0.0
    scale = float(mmm.idata["constant_data"].to_dataset()["target_scale"])
    fitted = mmm.idata["posterior"].to_dataset()["mu"].mean(("chain", "draw")).to_numpy() * scale
    return residual_level(y_train.to_numpy() - fitted, festive_weeks(X_train), weeks, skip_festive)


def save(mmm: MMM, path: Path = MODEL_FILE) -> None:
    """Save the fitted model with lossless compression: the same values in less than half the size (about 75 MB, below
    GitHub's 100 MB limit). `MMM.load` opens it as usual."""
    encoding = {}
    for group in ("posterior", "posterior_predictive"):
        ds = mmm.idata[group].to_dataset()
        encoding["/" + group] = {name: {"zlib": True, "shuffle": True, "complevel": 9,
                                        "chunksizes": (1, *v.shape[1:3], *(1,) * (v.ndim - 3))}
                                 for name, v in ds.data_vars.items() if v.ndim >= 3 and v.size > 100_000}
    path.parent.mkdir(exist_ok=True)
    mmm.save(str(path), encoding=encoding)


def main() -> None:
    f, X, y = load()
    tr = f["split"] == "train"
    mmm, priors = build(X[tr], y[tr])
    DOCS.mkdir(parents=True, exist_ok=True)
    priors.to_csv(DOCS / "priors.csv", index=False)
    t = time.time()
    mmm.fit(X[tr], y[tr], progressbar=False, **SAMPLER)
    mmm.sample_posterior_predictive(X[tr], extend_idata=True, combined=True, progressbar=False)
    save(mmm)
    print(f"fitted on {int(tr.sum())} weeks in {time.time() - t:.0f} s -> {MODEL_FILE.relative_to(MODEL_DIR.parent)}")


if __name__ == "__main__":
    main()
