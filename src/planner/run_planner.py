"""Phase 6: write the planner report: the best plan at the current budget and at other budgets.

Usage: make plan   (python src/planner/run_planner.py)
Output: docs/planner/planner_report.md, 3 CSV tables and 3 charts (docs/planner/figures/)
"""
import sys
from pathlib import Path

import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parent))
from planner import CR, Planner  # noqa: E402

OUT = Path(__file__).resolve().parents[2] / "docs" / "planner"
FIG = OUT / "figures"
NOW, BEST, INK, GREY = "#9ec5f4", "#256abf", "#1f2328", "#6e7681"
matplotlib.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                            "axes.edgecolor": "#b6bcc2", "axes.labelcolor": GREY, "xtick.color": GREY, "ytick.color": GREY,
                            "axes.titleweight": "bold", "axes.titlecolor": INK, "savefig.dpi": 150, "savefig.bbox": "tight"})


def md(df: pd.DataFrame) -> str:
    return "\n".join(["| " + " | ".join(df.columns) + " |", "|" + "---|" * df.shape[1]] +
                     ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)])


def span(s: dict, sign: bool = False, digits: int = 0) -> str:
    f = (lambda v: f"{v:+.{digits}f}") if sign else (lambda v: f"{v:.{digits}f}")
    return f"{f(s['mean'])} ({f(s['low_90'])} to {f(s['high_90'])})"


def title(ax, name: str, line: str) -> None:
    ax.set_title(name, pad=22, fontsize=11)
    ax.text(0.5, 1.03, line, transform=ax.transAxes, ha="center", color=GREY, fontsize=8.5)


def spend_chart(t: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(9, 4))
    x = np.arange(len(t))
    for off, col, color, name in ((-0.2, "current_spend_cr", NOW, "current plan"), (0.2, "plan_spend_cr", BEST, "recommended plan")):
        ax.bar(x + off, t[col], 0.37, color=color, label=name, zorder=2)
    for i, r in enumerate(t.itertuples()):
        change = t["change_%"].iloc[i]
        ax.text(i, max(r.current_spend_cr, r.plan_spend_cr) + 0.8, "same" if abs(change) < 0.5 else f"{change:+.0f}%", ha="center", color=INK)
    ax.set_xticks(x, [s.replace(" (", "\n(").replace("Display + ", "Display +\n") for s in t["label"]])
    ax.set_ylabel("spend in 52 weeks (₹ crore)")
    ax.grid(axis="y", color="#e6e8eb", zorder=0)
    ax.legend(frameon=False)
    title(ax, "Spend Plan", "Recommended plan and current plan at the same total budget")
    ax.text(0, -0.29, "* synthetic data: kept at the current spend. PMax is a campaign type that runs across many channels.", transform=ax.transAxes, color=GREY, fontsize=7.5)
    fig.savefig(FIG / "01_spend_plan.png")
    plt.close(fig)


def gain_chart(plan) -> None:
    g, s = plan.gain / CR, plan.totals()["gain_cr"]
    fig, ax = plt.subplots(figsize=(9, 3.4))
    edges = np.arange(np.floor(np.percentile(g, 0.5) / 5) * 5, np.percentile(g, 99.5) + 5, 5)
    n, _ = np.histogram(g, edges)
    ax.bar(edges[:-1], n / len(g) * 100, 4.6, align="edge", color=[BEST if e >= 0 else NOW for e in edges[:-1]], zorder=2)
    ax.axvline(s["mean"], color=INK, lw=1.2)
    top = ax.get_ylim()[1]
    ax.set_ylim(0, top * 1.15)
    ax.text(s["mean"] + 1, top * 1.07, f"average {s['mean']:+.0f}", color=INK)
    ax.set_xlabel("extra sales of the recommended plan in a year (₹ crore)")
    ax.set_ylabel("chance (%)")
    ax.grid(axis="y", color="#e6e8eb", zorder=0)
    title(ax, "Gain and Uncertainty", f"Dark blue: the recommended plan sells more ({min((g > 0).mean() * 100, 99):.0f}% chance). Light blue: it sells less")
    fig.savefig(FIG / "02_gain.png")
    plt.close(fig)


def budget_chart(c: pd.DataFrame, budget: float) -> None:
    fig, ax = plt.subplots(figsize=(9, 3.8))
    ax.fill_between(c["budget_cr"], c["plan_low_90_cr"], c["plan_high_90_cr"], color=BEST, alpha=0.12, lw=0, label="90% range of the recommended plan")
    ax.plot(c["budget_cr"], c["plan_sales_cr"], color=BEST, lw=2, label="recommended plan")
    ax.plot(c["budget_cr"], c["current_split_sales_cr"], color=GREY, lw=2, ls="--", label="current split")
    ax.axvline(budget, color="#b6bcc2", lw=1)
    ax.text(budget + 0.8, ax.get_ylim()[1] * 0.96, "current budget", color=GREY)
    ax.set_ylim(0)
    ax.set_xlabel("total ad budget in 52 weeks (₹ crore)")
    ax.set_ylabel("sales from ads (₹ crore)")
    ax.grid(axis="y", color="#e6e8eb")
    ax.legend(frameon=False, loc="lower right")
    title(ax, "Budget Curve", "More budget brings more sales, but each extra rupee brings less")
    fig.savefig(FIG / "03_budget_curve.png")
    plt.close(fig)


def stress_lines() -> list[str]:
    """Report section with the results of stress_test.py, when they exist."""
    if not (OUT / "stress_known_truth.csv").exists():
        return []
    a, b = pd.read_csv(OUT / "stress_assumptions.csv"), pd.read_csv(OUT / "stress_known_truth.csv")
    ta = pd.DataFrame({"Model fitted with": a["assumption"], "Gain of the recommended plan": a["gain_cr"].map("{:+.0f} crore".format),
                       "Chance it is better": a["chance_better_%"].map(lambda v: f"{min(v, 99):.0f}%")})
    t = b["true_gain_cr"]
    return ["", "## Is the plan still good if the model is a little wrong?", "", "From `src/planner/stress_test.py` (`make stress-test`).", "",
            "**Test 1: other starting assumptions.** The same plan, judged by models fitted with other assumptions:", "", md(ta), "",
            f"**Test 2: known truth.** {len(b)} sets of fake sales with media effects that we know. Each time a new model is fitted and the planner makes its plan from that model:", "",
            "| | Result |", "|---|---|", f"| Really better than the current plan | {(t > 0).sum()} of {len(b)} |", f"| True gain, average | {t.mean():+.0f} crore |",
            f"| Gain the planner expected, average | {b['expected_cr'].mean():+.0f} crore |", f"| Worst case | {t.min():+.0f} crore |",
            f"| Best possible gain with perfect knowledge, average | {b['best_possible_cr'].mean():+.0f} crore |", "",
            "The test assumes that the model's structure is right, so it cannot prove the gain in the real market. Only a lift test can."]


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    p = Planner()
    best = p.recommend()
    t, tot = best.table(), best.totals()
    curve = p.budget_curve()
    t.round(2).to_csv(OUT / "recommended_plan.csv", index=False)
    curve.round(2).to_csv(OUT / "budget_curve.csv", index=False)
    p.weekly_plan(best).to_csv(OUT / "weekly_plan.csv", index=False)
    spend_chart(t)
    gain_chart(best)
    budget_chart(curve, p.budget / CR)

    show = pd.DataFrame({"Media input": t["label"], "Current (₹ crore)": t["current_spend_cr"].map("{:.1f}".format),
                         "Recommended (₹ crore)": t["plan_spend_cr"].map("{:.1f}".format),
                         "Change": t["change_%"].map(lambda v: "same" if abs(v) < 0.5 else f"{v:+.0f}%"),
                         "Sales now (₹ crore)": t["current_sales_cr"].map("{:.0f}".format),
                         "Sales in the plan (₹ crore, 90% range)": [f"{r.plan_sales_cr:.0f} ({r.plan_sales_low_90_cr:.0f} to {r.plan_sales_high_90_cr:.0f})" for r in t.itertuples()]})
    bud = pd.DataFrame({"Budget (₹ crore)": curve["budget_cr"].map("{:.0f}".format), "Current split: sales from ads": curve["current_split_sales_cr"].map("{:.0f}".format),
                        "Recommended: sales from ads": [f"{r.plan_sales_cr:.0f} ({r.plan_low_90_cr:.0f} to {r.plan_high_90_cr:.0f})" for r in curve.itertuples()],
                        "Extra sales for the next ₹1": curve["extra_sales_per_extra_rupee"].map("₹{:.1f}".format)})
    lines = ["# Planner report (Phase 6)", "", "Generated by `src/planner/run_planner.py` (`make plan`). Money in ₹ crore for 52 weeks. "
             "Sales are net sales, not profit. * = synthetic data.", "",
             "## Recommended plan at the current budget", "",
             f"The current plan is the spend of the last 52 weeks ({p.r.weeks[-52]:%d %b %Y} – {p.r.weeks[-1] + pd.Timedelta(days=6):%d %b %Y}): **₹{tot['budget_cr']:.1f} crore**.", "",
             "| | Sales from ads (₹ crore, 90% range) |", "|---|---|",
             f"| Current plan | {span(tot['current_sales_cr'])} |", f"| Recommended plan | {span(tot['plan_sales_cr'])} |",
             f"| **Gain at the same budget** | **{span(tot['gain_cr'], True)}** |",
             f"| Chance that the recommended plan is better | {min(tot['chance_plan_is_better'] * 100, 99):.0f}% |", "",
             md(show), "", "![Spend plan](figures/01_spend_plan.png)", "", "![Gain and uncertainty](figures/02_gain.png)", ""]
    lines += [f"- {n}" for n in best.notes]
    lines += stress_lines()
    lines += ["", "## Other budgets", "", md(bud), "", "![Budget curve](figures/03_budget_curve.png)", "",
              "## How to use it", "",
              f"- **The gain is not certain.** The 90% range goes from {tot['gain_cr']['low_90']:+.0f} to {tot['gain_cr']['high_90']:+.0f} crore, so the plan can also sell less than the current one. "
              "Move in steps, and check each step with a lift test.",
              "- **PMax is the least certain part.** In the recovery test, its estimated ROI was 25% too low in one case and 45% too high in the other, so a cut in PMax should be tested first. `fixed=[\"google_pmax\"]` keeps it unchanged.",
              "- **Shopping, PMax and Facebook change places** when the model's starting assumptions change (`docs/model/prior_sensitivity.csv`), and the split changes with them.",
              "- **TV, Outdoor and Sampling** are synthetic. Do not use their results for a real budget.",
              "- **Most of the gain comes from Shopping.** Its ROI is high and depends on our starting assumptions and on the assumed size of the Diwali peak (`docs/data/indian_season.md`). The 99% is the chance *if the model is right*. Test Shopping with a lift test before moving money.",
              "- **Limits of the plan:** the timing of each input stays as in the last 52 weeks (so Diwali moves by some days), budgets are limited to 50–150% of the current one, and prices, promotions and competitors are assumed to stay the same.",
              "", "## Files", "", "| File | What it has |", "|---|---|", "| `recommended_plan.csv` | Spend and sales of each media input, current and recommended |",
              "| `weekly_plan.csv` | The recommended plan week by week, in rupees |",
              "| `budget_curve.csv` | Sales for budgets from 50% to 150% of the current one |",
              "| `stress_assumptions.csv`, `stress_known_truth.csv` | Results of the two tests |"]
    (OUT / "planner_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"budget ₹{tot['budget_cr']:.1f} crore: gain {span(tot['gain_cr'], True, 1)} crore, "
          f"{min(tot['chance_plan_is_better'] * 100, 99):.0f}% chance of being better; report: docs/planner/planner_report.md")


if __name__ == "__main__":
    main()
