"""Phase 6 planner: the best spend plan for a total budget, compared with the current plan at the same budget.

How a plan works
- The current plan is the last 52 weeks of spend. A new plan keeps each media input's own timing (its busy and quiet
  weeks) and multiplies its spend by one number. So a plan is one multiplier per media input.
- At another total budget, the current plan is scaled up or down evenly: that is the plan to beat.
- Each media input may move at most `max_change` (50% by default) from that plan, because the response curves are only
  reliable near spend levels seen in the data.
- The synthetic channels (TV, Outdoor, Sampling) keep their current share unless `include_synthetic=True`: their
  effects are assumptions, not evidence.
- goal="average" (default): the plan with the highest average sales over all 4,000 draws of the model. Each response
  curve only gets flatter, so giving each next rupee to the input with the highest extra sales finds the best plan.
- goal="safe": the plan with the best result in the worse half of the draws. It gains less on average, but it is more
  often better than the current plan, and it loses less when it is wrong.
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
GOALS = ("average", "safe")
WORSE_HALF = 0.5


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
        # sales of each media input at each multiplier of its last-52-weeks spend, in every draw and on average
        self.grid = np.arange(0, TOP + STEP / 2, STEP)
        self.sales = self.r.sales_at(self.pattern, self.grid)                                   # (grid, draws, media)
        self.mean_sales = self.sales.mean(1, dtype=float)                                       # (grid, media)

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
                  fixed: list[str] | None = None, goal: str = "average") -> Plan:
        """The best plan for a yearly budget (rupees; default: the current budget)."""
        if goal not in GOALS:
            raise PlanError(f"Unknown goal: {goal}. Use one of: {', '.join(GOALS)}.")
        if not 0 <= max_change <= 1:
            raise PlanError("The largest change must be between 0% and 100%.")
        scale = self._scale(budget)
        low, high = np.full(len(self.r.media), scale * (1 - max_change)), np.full(len(self.r.media), scale * (1 + max_change))
        keep = set(self._index(fixed or []))
        notes = []
        if not include_synthetic:
            keep |= set(np.flatnonzero(self.r.synthetic))
            notes.append("TV, Outdoor and Sampling keep their share of the budget, because their data is synthetic.")
        else:
            notes.append("TV, Outdoor and Sampling may change, but their effects are synthetic assumptions, not evidence.")
        for i in keep:
            low[i] = high[i] = scale
        best = self._fill(low, high, scale * self.budget)
        if goal == "safe":
            best = self._safe(low, high, scale, best)
        return self.compare(best, scale, notes)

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

    def _safe(self, low: np.ndarray, high: np.ndarray, scale: float, best: np.ndarray) -> np.ndarray:
        """The plan with the highest average gain in the worse half of the draws. It starts from the current plan and
        from the best-average plan, and moves money between two inputs at a time, in smaller and smaller steps, as long
        as that helps."""
        def sales(i: int, m: float) -> np.ndarray:
            k = min(int(m / STEP), len(self.grid) - 2)
            w = np.float32(m / STEP - k)
            return self.sales[k, :, i] * (1 - w) + self.sales[k + 1, :, i] * w

        half = int(len(self.r.alpha) * WORSE_HALF)
        score = lambda gain: float(np.partition(gain, half - 1)[:half].mean(dtype=float))
        free = [i for i in range(len(low)) if high[i] - low[i] > 1e-12]
        now = [sales(i, scale) for i in range(len(low))]
        results = []
        for start in (np.full(len(low), scale), best):
            m = start.copy()
            part = [sales(i, m[i]) - now[i] for i in range(len(low))]
            total = np.sum(part, axis=0)
            top = score(total)
            for step in self.budget * scale * np.array([0.04, 0.02, 0.01, 0.005, 0.002, 0.001]):
                while True:
                    moves = []
                    for a in free:
                        for b in free:
                            money = min(step, (m[a] - low[a]) * self.last_year[a], (high[b] - m[b]) * self.last_year[b])
                            if a == b or money < step * 0.01:
                                continue
                            ma, mb = m[a] - money / self.last_year[a], m[b] + money / self.last_year[b]
                            pa, pb = sales(a, ma) - now[a], sales(b, mb) - now[b]
                            t = total - part[a] - part[b] + pa + pb
                            moves.append((score(t), a, b, ma, mb, pa, pb, t))
                    if not moves:
                        break
                    new, a, b, ma, mb, pa, pb, t = max(moves, key=lambda v: v[0])
                    if new <= top + 1e3:                                          # less than ₹1,000 better
                        break
                    top, total, m[a], m[b], part[a], part[b] = new, t, ma, mb, pa, pb
            results.append((top, m))
        return max(results, key=lambda v: v[0])[1]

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
        notes = ["TV, Outdoor and Sampling results are synthetic assumptions, not evidence."] if any(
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
    def channels(self) -> pd.DataFrame:
        """Contribution and ROI of each media input in the training weeks (same numbers as docs/model/channel_roi.csv)."""
        s = self.r.spend[: self.r.n_train]
        c, total = self.r.contributions(s).sum(1), s.sum(0)
        roi = c / total
        q = lambda a, p: np.percentile(a, p, axis=0)
        return pd.DataFrame({"media": self.r.media, "label": self.r.labels, "synthetic": self.r.synthetic, "spend_cr": total / CR,
                             "sales_cr": c.mean(0) / CR, "sales_low_90_cr": q(c, 5) / CR, "sales_high_90_cr": q(c, 95) / CR,
                             "roi": roi.mean(0), "roi_low_90": q(roi, 5), "roi_high_90": q(roi, 95)})

    def response_curve(self, media: str, points: int = 41) -> pd.DataFrame:
        """Weekly sales at each constant weekly spend, up to 1.5 times the largest weekly spend seen in training."""
        i = self._index([media])[0]
        x = np.linspace(0, 1.5 * self.seen_max[i], points)
        grid = np.zeros((points, len(self.r.media)))
        grid[:, i] = x
        y = self.r.weekly_curve(grid)[:, :, i]
        return pd.DataFrame({"weekly_spend": x, "weekly_sales": y.mean(0), "low_90": np.percentile(y, 5, axis=0),
                             "high_90": np.percentile(y, 95, axis=0), "seen_in_training": x <= self.seen_max[i] * 1.0001})
