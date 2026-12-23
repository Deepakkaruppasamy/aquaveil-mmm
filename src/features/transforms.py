"""Media transforms used by the MMM: carry-over (adstock) and diminishing returns (saturation).

In the Bayesian model (Phase 5) the decay and saturation parameters are learnt; the starting
ranges below come from the EDA (notebooks/01_eda.ipynb, insight 3: lagged correlation of sales
with each channel's spend).
"""
import numpy as np

# Prior ranges for the weekly adstock decay (share of this week's effect carried into next week)
# EDA: Shopping, PMax and Search act in the same week; Facebook about one more week; Instagram
# about two. Small and synthetic channels get a wide, neutral range.
DECAY_PRIOR = {
    "google_shopping": (0.0, 0.3),
    "google_pmax": (0.0, 0.3),          # campaign type across many channels
    "google_search": (0.0, 0.3),
    "meta_facebook": (0.2, 0.6),
    "meta_instagram": (0.3, 0.7),
    "google_display_video": (0.0, 0.8),
    "tv": (0.0, 0.8),
    "outdoor": (0.0, 0.8),
    "sampling": (0.0, 0.8),
}


def geometric_adstock(x, decay: float, max_lag: int | None = None) -> np.ndarray:
    """Carry-over: a[t] = x[t] + decay * a[t-1]. With max_lag, effects older than max_lag weeks are cut."""
    x = np.asarray(x, dtype=float)
    if not 0 <= decay < 1:
        raise ValueError("decay must be in [0, 1)")
    if max_lag is None:
        out = np.zeros_like(x)
        for i, v in enumerate(x):
            out[i] = v + (decay * out[i - 1] if i else 0.0)
        return out
    weights = decay ** np.arange(max_lag + 1)
    return np.convolve(x, weights)[: len(x)]


def hill_saturation(x, half: float, slope: float = 1.0) -> np.ndarray:
    """Diminishing returns: x^s / (x^s + half^s), between 0 and 1; half = spend giving half the maximum effect."""
    x = np.clip(np.asarray(x, dtype=float), 0, None)
    if half <= 0:
        raise ValueError("half must be > 0")
    return x ** slope / (x ** slope + half ** slope)
