"""Phase 6: draw the architecture diagram -> docs/architecture/architecture_diagram.png and .svg

Run:   python src/architecture/draw_architecture.py   (make architecture)

The boxes and pipes come from dashboard/data/architecture.json, the same file as the Architecture page of the dashboard.
"""
import json
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Patch  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "dashboard" / "data" / "architecture.json"
OUT = ROOT / "docs" / "architecture"
INK, PIPE = "#07364a", "#2b98b1"
GROUPS = {"data": ("#aee9cf", "Data"), "synthetic": ("#ffffff", "Synthetic data*"), "model": ("#cfc6ff", "Model"),
          "service": ("#8fdcec", "Planner, API and dashboard"), "user": ("#ffc9d9", "User"), "next": ("#ffffff", "Next step (not built yet)")}
W, H, DX, DY = 2.5, 1.12, 3.15, 1.85          # size of a box, distance between boxes


def main() -> None:
    a = json.loads(SOURCE.read_text(encoding="utf-8"))
    part = {p["id"]: p for p in a["parts"]}
    centre = lambda i: ((part[i]["at"][0] - 1) * DX, -(part[i]["at"][1] - 1) * DY)
    plt.rcParams.update({"font.family": "DejaVu Sans", "svg.fonttype": "path", "svg.hashsalt": "aquaveil", "hatch.linewidth": 2.2})
    fig, ax = plt.subplots(figsize=(16, 7.6))
    for start, end, *way in a["pipes"]:
        (x, y), (u, v) = centre(start), centre(end)
        if y == v:
            s = 1 if u > x else -1
            p, q = (x + s * W / 2, y), (u - s * W / 2, v)
        elif x == u:
            s = 1 if v > y else -1
            p, q = (x, y + s * H / 2), (u, v - s * H / 2)
        else:                                                    # "up": out at the side, in from below
            mid, low = (x + u) / 2, (y + v) / 2
            p, q = (u - W / 3, low), (u - W / 3, v - H / 2)
            ax.plot([x + W / 2, mid, mid, p[0], p[0]], [y, y, low, low, low + 0.02], color=PIPE, lw=3.2, solid_joinstyle="round", solid_capstyle="round")
        ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>,head_width=.42,head_length=.7", color=PIPE, lw=3.2,
                                                         shrinkA=0, shrinkB=1))
    for p in a["parts"]:
        x, y = centre(p["id"])
        colour = GROUPS[p["group"]][0]
        ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H, boxstyle="round,pad=0,rounding_size=.16", facecolor=colour, lw=1.6,
                                    edgecolor="#7f9da8" if p["group"] == "next" else INK, linestyle="--" if p["group"] == "next" else "-"))
        if p["group"] == "synthetic":
            ax.add_patch(FancyBboxPatch((x - W / 2, y - H / 2), W, H, boxstyle="round,pad=0,rounding_size=.16", facecolor="none", lw=0,
                                        edgecolor="#d3f0f7", hatch="//"))
        lines = textwrap.wrap(p["short"], 25)
        ax.text(x, y + 0.1 + 0.1 * len(lines), p["name"], ha="center", va="center", fontsize=14 if len(p["name"]) < 16 else 12.5, fontweight="bold", color=INK)
        ax.text(x, y - 0.17, "\n".join(lines), ha="center", va="center", fontsize=10.5, color=INK, linespacing=1.3)
    ax.legend(handles=[Patch(facecolor=c, edgecolor="#d3f0f7" if k == "synthetic" else "#7f9da8" if k == "next" else INK, hatch="//" if k == "synthetic" else None,
                             linestyle="--" if k == "next" else "-", label=t) for k, (c, t) in GROUPS.items()],
              loc="upper center", bbox_to_anchor=(0.5, 0.02), ncol=6, frameon=False, fontsize=11, handlelength=1.8, labelcolor=INK)
    ax.set_title(a["title"], fontsize=20, fontweight="bold", color=INK, loc="left", pad=16)
    ax.set_xlim(-W / 2 - 0.15, 4 * DX + W / 2 + 0.15)
    ax.set_ylim(-2 * DY - H / 2 - 0.35, H / 2 + 0.15)
    ax.set_aspect("equal")
    ax.axis("off")
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / "architecture_diagram.png", dpi=150, bbox_inches="tight", facecolor="white")
    fig.savefig(OUT / "architecture_diagram.svg", bbox_inches="tight", facecolor="white", metadata={"Date": None})
    rows = ["| Part | What it does | Details |", "|---|---|---|"]
    link = lambda n, u: f"[{n}](../../{u})" if not u.startswith("#") else None
    for p in a["parts"]:
        links = [x for x in (link(*i) for i in p["links"]) if x]
        rows.append(f"| **{p['name']}** | {p['does']} | {'; '.join(p['facts'])}{'. ' + ', '.join(links) if links else ''} |".replace("data*", "data\\*"))
    (OUT / "architecture.md").write_text("\n".join([
        "# Architecture", "", "How the data becomes a spend plan. Written by `python src/architecture/draw_architecture.py` (`make architecture`) from",
        "`dashboard/data/architecture.json`, which also makes the Architecture page of the dashboard.", "",
        "![Architecture diagram](architecture_diagram.png)", "", "## The parts", "", *rows, "",
        "## What happens when someone plans a budget", "", "1. The dashboard sends the total budget to the API (`POST /plan`).",
        "2. The API checks that the budget is between 50% and 150% of the current one.", "3. The planner finds the split that should sell the most, using the saved response file.",
        "4. It calculates the gain once for each of the 4,000 possible answers of the model.", "5. The API sends back the split, the gain and its 90% range.", "",
        "Nothing is trained while the site is used. The model is trained once, and again only when new data comes.", ""]), encoding="utf-8")
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(part)} parts, {len(a['pipes'])} pipes")


if __name__ == "__main__":
    main()
