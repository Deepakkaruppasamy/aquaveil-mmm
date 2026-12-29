"""The fitted model's media effects as plain NumPy, for the planner, the API and the dashboard.

`make export-model` (export_response.py) saves the posterior draws the planner needs (carry-over, saturation and effect
size of each media input) with the spend and sales history to models/response_aquaveil_india.npz (under 1 MB, in Git).
The planner and the API then need only NumPy and pandas, not PyMC and not the full model file (82 MB).

Formula for each draw and media input (the same as PyMC-Marketing's MMM):
    x       = weekly spend / channel_scale
    carried = sum over l = 0..7 of w_l * x of l weeks ago,   w_l = alpha^l / sum(alpha^l)      (carry-over)
    sales   = beta * (1 - e^(-lam * carried)) / (1 + e^(-lam * carried)) * target_scale        (saturation, in rupees)
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
RESPONSE_FILE = Path(os.getenv("AQUAVEIL_MODEL_DIR", ROOT / "models")) / "response_aquaveil_india.npz"


@dataclass
class ResponseModel:
    alpha: np.ndarray            # (draws, media) carry-over
    lam: np.ndarray              # (draws, media) saturation speed
    beta: np.ndarray             # (draws, media) largest weekly effect, on the scaled target
    channel_scale: np.ndarray    # (media,) rupees for one unit of scaled spend
    target_scale: float          # rupees for one unit of scaled sales
    spend: np.ndarray            # (weeks, media) weekly spend of all 182 weeks, rupees
    sales: np.ndarray            # (weeks,) weekly net sales, rupees
    weeks: pd.DatetimeIndex      # Monday of each week
    meta: dict                   # names, labels, synthetic flags, l_max, training weeks

    @classmethod
    def load(cls, path: Path = RESPONSE_FILE) -> "ResponseModel":
        z = np.load(path, allow_pickle=False)
        return cls(*(z[k].astype(float) for k in ("alpha", "lam", "beta", "channel_scale")), float(z["target_scale"]),
                   z["spend"].astype(float), z["sales"].astype(float), pd.DatetimeIndex(z["weeks"].astype(str)),
                   json.loads(str(z["meta"])))

    @property
    def media(self) -> list[str]:
        return self.meta["media"]

    @property
    def labels(self) -> list[str]:
        return self.meta["labels"]

    @property
    def synthetic(self) -> np.ndarray:
        return np.array(self.meta["synthetic"])

    @property
    def n_train(self) -> int:
        return self.meta["train_weeks"]

    def weights(self) -> np.ndarray:
        """Carry-over weights, (draws, media, l_max); they add up to 1."""
        w = self.alpha[..., None] ** np.arange(self.meta["l_max"])
        return w / w.sum(-1, keepdims=True)

    def _carried(self, spend: np.ndarray) -> np.ndarray:
        """Scaled spend after carry-over, (draws, weeks, media). Weeks before the first one count as no spend."""
        spend, L = np.asarray(spend, float), self.meta["l_max"]
        x = np.vstack([np.zeros((L - 1, spend.shape[1])), spend / self.channel_scale])
        lagged = np.stack([x[L - 1 - l: L - 1 - l + len(spend)] for l in range(L)], -1)     # (weeks, media, l_max)
        return np.einsum("wml,dml->dwm", lagged, self.weights())

    def contributions(self, spend: np.ndarray) -> np.ndarray:
        """Sales added in each week by each media input, rupees, (draws, weeks, media)."""
        e = np.exp(-self.lam[:, None, :] * self._carried(spend))
        return self.beta[:, None, :] * (1 - e) / (1 + e) * self.target_scale

    def plan_sales(self, spend: np.ndarray) -> np.ndarray:
        """All sales a spend plan brings, rupees, (draws, media): the effect in the plan's weeks and the carry-over
        that arrives in the 7 weeks after the plan ends."""
        spend = np.asarray(spend, float)
        after = np.zeros((self.meta["l_max"] - 1, spend.shape[1]))
        return self.contributions(np.vstack([spend, after])).sum(axis=1)

    def mean_sales_at(self, spend: np.ndarray, multipliers: np.ndarray) -> np.ndarray:
        """Average plan_sales over the draws when the whole plan is multiplied by each number, (multipliers, media).
        The carry-over is calculated once: multiplying spend multiplies the carried spend by the same number."""
        after = np.zeros((self.meta["l_max"] - 1, spend.shape[1]))
        z = (self.lam[:, None, :] * self._carried(np.vstack([spend, after]))).astype("float32")
        size = (self.beta * self.target_scale).astype("float32")
        return np.stack([(np.tanh(z * np.float32(m / 2)).sum(1) * size).mean(0, dtype=float) for m in multipliers])

    def weekly_curve(self, weekly_spend: np.ndarray) -> np.ndarray:
        """Response curve: sales a week at a constant weekly spend, rupees. weekly_spend (points, media) ->
        (draws, points, media)."""
        x = np.asarray(weekly_spend, float) / self.channel_scale
        e = np.exp(-self.lam[:, None, :] * x)
        return self.beta[:, None, :] * (1 - e) / (1 + e) * self.target_scale
