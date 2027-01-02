"""Phase 6 planner: the best spend plan for a total budget, compared with the current plan at the same budget.

How a plan works
- The current plan is the last 52 weeks of spend. A new plan keeps each media input's own timing (its busy and quiet
  weeks) and multiplies its spend by one number. So a plan is one multiplier per media input.
- At another total budget, the current plan is scaled up or down evenly: that is the plan to beat.
- Each media input may move at most `max_change` (50% by default) from that plan, because the response curves are only
  reliable near spend levels seen in the data.
- The synthetic channels (TV, Outdoor, Sampling) keep their current share unless `include_synthetic=True`: their
  effects are assumptions, not evidence.
- The best plan has the highest average sales over all 4,000 draws of the model. Each response curve only gets flatter,
  so giving each next rupee to the input with the highest extra sales finds the best plan.
- Both plans are then calculated in every draw, so the gain has a 90% range and a chance of being above zero.

Sales are net sales in rupees, not profit.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from response import ResponseModel

CR = 1e7
PLAN_WEEKS = 52
MAX_CHANGE = 0.5
BUDGET_RANGE = (0.5, 1.5)      # allowed total budget, as a share of the current one
TOP = BUDGET_RANGE[1] * 2      # largest multiplier the response table covers
STEP = 0.02
# One channel in the results: the model and the plan still keep the three ad types apart, because each has its own spend
GOOGLE_ADS = ["google_shopping", "google_search", "google_pmax"]


def channel_groups(media: list[str], labels: list[str]) -> list[tuple[str, str, list[int]]]:
    """(id, name, inputs) of each channel: Google Ads (Shopping, Search and PMax together), then the other inputs."""
    google = [media.index(m) for m in GOOGLE_ADS]
    return [("google_ads", "Google Ads", google)] + [(m, l, [i]) for i, (m, l) in enumerate(zip(media, labels)) if i not in google]


class PlanError(ValueError):
    """The request cannot be planned (budget out of range, unknown media input, ...)."""


def summary(draws: np.ndarray) -> dict:
    return {"mean": float(draws.mean()), "low_90": float(np.percentile(draws, 5)), "high_90": float(np.percentile(draws, 95))}


@dataclass
class Plan:
    """A plan and the current plan at the same total budget. Money in rupees; `*_sales` are (draws, media)."""
    media: list[str]
    labels: list[str]
    synthetic: np.ndarray
    current_spend: np.ndarray
    plan_spend: np.ndarray
    current_sales: np.ndarray
    plan_sales: np.ndarray
    multiplier: np.ndarray              # of the last 52 weeks' spend
    above_seen: np.ndarray              # weeks of the plan above the largest weekly spend seen in training
    notes: list[str] = field(default_factory=list)

    @property
    def gain(self) -> np.ndarray:
        """Extra sales of the plan compared with the current plan at the same budget, for each draw."""
        return self.plan_sales.sum(1) - self.current_sales.sum(1)

    def table(self) -> pd.DataFrame:
        change = np.divide(self.plan_spend, self.current_spend, out=np.ones_like(self.plan_spend), where=self.current_spend > 0)
        pct = lambda s, q: np.percentile(s, q, axis=0) / CR
        return pd.DataFrame({
            "media": self.media, "label": self.labels, "synthetic": self.synthetic,
            "current_spend_cr": self.current_spend / CR, "plan_spend_cr": self.plan_spend / CR,
            "change_%": (change - 1) * 100,
            "current_sales_cr": self.current_sales.mean(0) / CR, "plan_sales_cr": self.plan_sales.mean(0) / CR,
            "plan_sales_low_90_cr": pct(self.plan_sales, 5), "plan_sales_high_90_cr": pct(self.plan_sales, 95),
            "weeks_above_seen_spend": self.above_seen})

    def by_channel(self) -> "Plan":
        """The same plan with Shopping, Search and PMax added up to Google Ads."""
        g = channel_groups(self.media, self.labels)
        add = lambda x: np.stack([x[..., i].sum(-1) for _, _, i in g], -1)
        now, new = add(self.current_spend), add(self.plan_spend)
        return Plan([m for m, _, _ in g], [l for _, l, _ in g], np.array([bool(self.synthetic[i].all()) for _, _, i in g]), now, new,
                    add(self.current_sales), add(self.plan_sales), new / np.where(now > 0, now, 1),
                    np.array([self.above_seen[i].max() for _, _, i in g]), self.notes)

    def totals(self) -> dict:
        g = self.gain / CR
        return {"budget_cr": float(self.plan_spend.sum() / CR),
                "current_sales_cr": summary(self.current_sales.sum(1) / CR),
                "plan_sales_cr": summary(self.plan_sales.sum(1) / CR),
                "gain_cr": summary(g),
                "gain_%_of_current_media_sales": float(g.mean() / (self.current_sales.sum(1).mean() / CR) * 100),
                "chance_plan_is_better": float((g > 1e-4).mean())}       # more than ₹1,000


class Planner:
    def __init__(self, response: ResponseModel | None = None):
        self.r = response or ResponseModel.load()
        self.pattern = self.r.spend[-PLAN_WEEKS:]                       # current plan: the last 52 weeks
        self.last_year = self.pattern.sum(0)
        self.budget = float(self.last_year.sum())
        self.seen_max = self.r.spend[: self.r.n_train].max(0)
        # average sales of each media input at each multiplier of its last-52-weeks spend
        self.grid = np.arange(0, TOP + STEP / 2, STEP)
        self.mean_sales = self.r.mean_sales_at(self.pattern, self.grid)                         # (grid, media)

    # ---- inputs ---------------------------------------------------------------------------------------------------
    def _scale(self, budget: float | None) -> float:
        b = self.budget if budget is None else float(budget)
        lo, hi = (k * self.budget for k in BUDGET_RANGE)
        if not lo * 0.9999 <= b <= hi * 1.0001:
            raise PlanError(f"The budget must be between ₹{lo / CR:.1f} and ₹{hi / CR:.1f} crore a year (50% to 150% of the "
                            "current budget). The model has not seen spend outside this range.")
        return b / self.budget

    def _index(self, names) -> list[int]:
        bad = [n for n in names if n not in self.r.media]
        if bad:
            raise PlanError(f"Unknown media input: {', '.join(bad)}. Use one of: {', '.join(self.r.media)}.")
        return [self.r.media.index(n) for n in names]

    # ---- plans ----------------------------------------------------------------------------------------------------
    def compare(self, multiplier: np.ndarray, scale: float, notes: list[str] | None = None) -> Plan:
        """Both plans in every draw: `multiplier` per media input against the current plan scaled to the same budget."""
        now, new = self.pattern * scale, self.pattern * multiplier
        above = (new > self.seen_max * 1.0001).sum(0)
        notes = list(notes or [])
        if above.any():
            names = ", ".join(f"{self.r.labels[i]} ({above[i]} week{'s' if above[i] > 1 else ''})" for i in np.flatnonzero(above))
            notes.append(f"Some weeks are above the largest weekly spend the model learnt from: {names}. The result is less sure there.")
        return Plan(self.r.media, self.r.labels, self.r.synthetic, now.sum(0), new.sum(0), self.r.plan_sales(now),
                    self.r.plan_sales(new), multiplier, above, notes)

    def recommend(self, budget: float | None = None, max_change: float = MAX_CHANGE, include_synthetic: bool = False,
                  fixed: list[str] | None = None) -> Plan:
        """The best plan for a yearly budget (rupees; default: the current budget)."""
        if not 0 <= max_change <= 1:
            raise PlanError("The largest change must be between 0% and 100%.")
        scale = self._scale(budget)
        low, high = np.full(len(self.r.media), scale * (1 - max_change)), np.full(len(self.r.media), scale * (1 + max_change))
        keep = set(self._index(fixed or []))
        notes = []
        if not include_synthetic:
            keep |= set(np.flatnonzero(self.r.synthetic))
            notes.append("TV, Outdoor and Sampling keep their share of the budget, because their data was created for this project.")
        else:
            notes.append("TV, Outdoor and Sampling may change, but their data was created for this project, so their effects are not evidence.")
        for i in keep:
            low[i] = high[i] = scale
        return self.compare(self._fill(low, high, scale * self.budget), scale, notes)

    def _fill(self, low: np.ndarray, high: np.ndarray, budget: float) -> np.ndarray:
        """Start every media input at its lowest allowed spend, then give the money in small steps, always to the
        input where the next step brings the most sales per rupee."""
        steps = []                                                        # (sales per rupee, media, size as a multiplier)
        for i in range(len(low)):
            edges = np.unique(np.r_[low[i], self.grid[(self.grid > low[i]) & (self.grid < high[i])], high[i]])
            sales = np.interp(edges, self.grid, self.mean_sales[:, i])
            size = np.diff(edges)
            ok = size > 1e-12
            steps += [(s / (d * self.last_year[i]), i, d) for s, d in zip(np.diff(sales)[ok], size[ok])]
        out, left = low.copy(), budget - float(low @ self.last_year)
        for _, i, d in sorted(steps, key=lambda s: -s[0]):
            if left <= 0:
                break
            take = min(d, left / self.last_year[i])
            out[i] += take
            left -= take * self.last_year[i]
        return out

    def simulate(self, spend: dict[str, float]) -> Plan:
        """What-if: yearly spend per media input in rupees (inputs left out keep their current spend), compared with the
        current plan at the same total budget."""
        idx = self._index(spend)
        mult = np.ones(len(self.r.media))
        for i, v in zip(idx, spend.values()):
            if not 0 <= v <= TOP * self.last_year[i]:
                raise PlanError(f"{self.r.labels[i]}: use between ₹0 and ₹{TOP * self.last_year[i] / CR:.1f} crore "
                                f"({TOP:.0f} times the current spend).")
            mult[i] = v / self.last_year[i]
        notes = ["The data of TV, Outdoor and Sampling was created for this project, so their results are not evidence."] if any(
            self.r.synthetic[i] for i in idx) else []
        return self.compare(mult, self._scale(float(mult @ self.last_year)), notes)

    def budget_curve(self, points: int = 11, **options) -> pd.DataFrame:
        """Sales of the current split and of the best plan for total budgets from 50% to 150% of the current one."""
        rows = []
        for k in np.linspace(*BUDGET_RANGE, points):
            t = self.recommend(k * self.budget, **options).totals()
            rows.append({"budget_cr": t["budget_cr"], "current_split_sales_cr": t["current_sales_cr"]["mean"],
                         "plan_sales_cr": t["plan_sales_cr"]["mean"], "plan_low_90_cr": t["plan_sales_cr"]["low_90"],
                         "plan_high_90_cr": t["plan_sales_cr"]["high_90"], "gain_cr": t["gain_cr"]["mean"]})
        d = pd.DataFrame(rows)
        d["extra_sales_per_extra_rupee"] = np.gradient(d["plan_sales_cr"], d["budget_cr"])
        return d

    def weekly_plan(self, plan: Plan) -> pd.DataFrame:
        """The plan week by week, in rupees, dated 52 weeks after the weeks it copies its timing from."""
        d = pd.DataFrame(self.pattern * plan.multiplier, columns=self.r.media).round(0)
        d.insert(0, "week_start_date", (self.r.weeks[-PLAN_WEEKS:] + pd.Timedelta(weeks=PLAN_WEEKS)).strftime("%Y-%m-%d"))
        d["total"] = d[self.r.media].sum(axis=1)
        return d

    # ---- facts about the model ------------------------------------------------------------------------------------
    def channels(self, grouped: bool = False) -> pd.DataFrame:
        """Contribution and ROI of each media input in the training weeks (same numbers as docs/model/channel_roi.csv).
        grouped: Shopping, Search and PMax together as Google Ads."""
        s = self.r.spend[: self.r.n_train]
        c, total = self.r.contributions(s).sum(1), s.sum(0)
        media, labels, synthetic = self.r.media, self.r.labels, self.r.synthetic
        if grouped:
            g = channel_groups(media, labels)
            media, labels, synthetic = [m for m, _, _ in g], [l for _, l, _ in g], [bool(synthetic[i].all()) for _, _, i in g]
            c, total = [np.stack([x[..., i].sum(-1) for _, _, i in g], -1) for x in (c, total)]
        roi = c / total
        q = lambda a, p: np.percentile(a, p, axis=0)
        return pd.DataFrame({"media": media, "label": labels, "synthetic": synthetic, "spend_cr": total / CR,
                             "sales_cr": c.mean(0) / CR, "sales_low_90_cr": q(c, 5) / CR, "sales_high_90_cr": q(c, 95) / CR,
                             "roi": roi.mean(0), "roi_low_90": q(roi, 5), "roi_high_90": q(roi, 95)})

    def google_curve(self, points: int = 41) -> pd.DataFrame:
        """The response curve of Google Ads: its three ad types grow together and keep their share of the last 52 weeks."""
        i = self._index(GOOGLE_ADS)
        share, seen = self.last_year[i] / self.last_year[i].sum(), float(self.r.spend[: self.r.n_train][:, i].sum(1).max())
        x = np.linspace(0, 1.5 * seen, points)
        grid = np.zeros((points, len(self.r.media)))
        grid[:, i] = x[:, None] * share
        y = self.r.weekly_curve(grid)[:, :, i].sum(-1)
        return pd.DataFrame({"weekly_spend": x, "weekly_sales": y.mean(0), "low_90": np.percentile(y, 5, axis=0),
                             "high_90": np.percentile(y, 95, axis=0), "seen_in_training": x <= seen * 1.0001})

    def response_curve(self, media: str, points: int = 41) -> pd.DataFrame:
        """Weekly sales at each constant weekly spend, up to 1.5 times the largest weekly spend seen in training."""
        if media == "google_ads":
            return self.google_curve(points)
        i = self._index([media])[0]
        x = np.linspace(0, 1.5 * self.seen_max[i], points)
        grid = np.zeros((points, len(self.r.media)))
        grid[:, i] = x
        y = self.r.weekly_curve(grid)[:, :, i]
        return pd.DataFrame({"weekly_spend": x, "weekly_sales": y.mean(0), "low_90": np.percentile(y, 5, axis=0),
                             "high_90": np.percentile(y, 95, axis=0), "seen_in_training": x <= self.seen_max[i] * 1.0001})
