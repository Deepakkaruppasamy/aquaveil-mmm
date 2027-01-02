"""Phase 4 EDA as a script: the same analysis as notebooks/01_eda.ipynb, without a notebook.

Answers the 10 EDA questions that matter most for the use case and the model, numbered by importance (1 = most
important). Saves one chart per question to docs/eda/figures/ and the numbers to docs/eda/tables/, and prints both.
The written insights are in docs/eda/eda_findings.md.

Usage (after make dataset):  make eda   or   python src/eda/run_eda.py
"""
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # save charts to files, no window
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "data"))
from indian_season import DIWALI, SMALL_FESTIVALS, diwali_week, shopping_week  # noqa: E402

DATA = ROOT / "data" / "processed" / "aquaveil_india"
TABLES = DATA / "tables"
FIG_DIR = ROOT / "docs" / "eda" / "figures"
OUT = ROOT / "docs" / "eda" / "tables"
CR = 1e7   # 1 crore = 10 million rupees
HOLDOUT = 12
SEASON_MONTHS = [10, 11]        # Dussehra to Diwali
PEAKS = [diwali_week(y) for y in DIWALI]     # Diwali week: the sales peak

# Chart style: one colour per channel, always the same (as in the notebook)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 10, "axes.titlesize": 11,
                     "axes.titleweight": "bold", "axes.edgecolor": INK2, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "axes.axisbelow": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
                     "lines.linewidth": 2, "legend.frameon": False})
CHANNELS = {   # model group -> (label, colour, real or synthetic)
    "google_shopping":      ("Shopping",                       "#257de0", "real"),
    "meta_facebook":        ("Facebook",                       "#f47230", "real"),
    "meta_instagram":       ("Instagram",                      "#00b894", "real"),
    "google_search":        ("Search",                         "#f2a600", "real"),
    "google_display_video": ("Display + Video (YouTube)",      "#ee7fac", "real"),
    "tv":                   ("TV*",                            "#008a17", "synthetic"),
    "outdoor":              ("Outdoor*",                       "#6a4ce2", "synthetic"),
    "sampling":             ("Sampling*",                      "#ec4647", "synthetic"),
}
ONLINE = [c for c, v in CHANNELS.items() if v[2] == "real"]
SPEND = [f"spend_{c}" for c in CHANNELS]
PMAX_SPEND = "spend_google_pmax"   # a campaign type across many channels: only in the budget split chart and in the totals
ALL_SPEND = SPEND + [PMAX_SPEND]
NOT_SHOWN = "Not shown: Google PMax, a campaign type that runs across many channels."
DIVERGING = LinearSegmentedColormap.from_list("bwr_soft", ["#257de0", "#efefef", "#ec4647"])


def chart_title(ax, name, story):
    """Topic name on top, the story in one line below it."""
    ax.set_title(name, fontsize=15, pad=24)
    ax.text(0.5, 1.025, story, transform=ax.transAxes, ha="center", va="bottom", fontsize=10, color=INK2)


def save(fig, name):
    fig.tight_layout()
    FIG_DIR.mkdir(parents=True, exist_ok=True)
    fig.savefig(FIG_DIR / f"{name}.png", bbox_inches="tight")
    plt.close(fig)
    print(f"  chart: docs/eda/figures/{name}.png")


def table(df, name, title):
    OUT.mkdir(parents=True, exist_ok=True)
    df.to_csv(OUT / f"{name}.csv")
    print(f"\n{title}\n{df.to_string()}\n  table: docs/eda/tables/{name}.csv")


def heading(text):
    print(f"\n{'=' * 100}\n{text}\n{'=' * 100}")


def rel(x):
    """Value relative to its 13-week neighbourhood (removes growth and season)."""
    return x / x.rolling(13, center=True, min_periods=5).mean().replace(0, np.nan)


def vif(frame):
    X = (frame - frame.mean()) / frame.std()
    out = {}
    for c in X:
        Z = np.c_[np.ones(len(X)), X.drop(columns=c)]
        b = np.linalg.lstsq(Z, X[c], rcond=None)[0]
        r2 = 1 - ((X[c] - Z @ b) ** 2).sum() / ((X[c] - X[c].mean()) ** 2).sum()
        out[c] = 1 / (1 - r2)
    return pd.Series(out)


def load():
    if not (DATA / "weekly_modelling_dataset.csv").exists():
        raise SystemExit(f"Dataset not found in {DATA}: run `make dataset` first")
    m = pd.read_csv(DATA / "weekly_modelling_dataset.csv")
    weeks = pd.read_csv(TABLES / "dim_week.csv", parse_dates=["week_start_date"])
    m = m.merge(weeks[["week_id", "week_start_date", "week_of_year", "month_of_year"]], on="week_id")
    m = m.sort_values("week_id").reset_index(drop=True)
    m["date"], m["year"] = m["week_start_date"], m["week_start_date"].dt.year
    # Sales relative to its own 13-week neighbourhood: removes growth so weekly ups and downs can be compared
    m["sales_index"] = m["net_sales"] / m["net_sales"].rolling(13, center=True, min_periods=5).median()
    festivals = pd.read_csv(TABLES / "dim_festival.csv")
    price = pd.read_csv(TABLES / "fact_price_promotion.csv")
    return m, festivals, price


def shares(frame):
    return frame[SPEND].sum() / frame[ALL_SPEND].sum().sum() * 100   # share of the full ad spend by channel, %


PMAX = "PMax (campaign type)"   # runs across many channels, so it is in the table but not in the chart or the total
CLAIMS = {**{c: v[0] for c, v in CHANNELS.items()}, "google_pmax": PMAX}


def agency_claims(m):
    """Share of spend and claimed share of sales (%): sales in high-spend weeks minus low-spend weeks."""
    sales, rows = m["net_sales"], {}
    total = sum(m[f"spend_{c}"].sum() for c in CLAIMS)
    for c, label in CLAIMS.items():
        s = m[f"spend_{c}"]
        high = s > 0 if (s > 0).mean() < 0.5 else s > s.median()     # on/off channels: on-weeks are "high"
        diff = (sales[high].mean() - sales[~high].mean()) * high.sum() / sales.sum() * 100
        rows[label] = [s.sum() / total * 100, diff, max(diff, 0.0)]     # no agency claims lost sales: lowest claim is 0
    return pd.DataFrame(rows, index=["share_of_spend_%", "sales_difference_%", "claimed_share_of_sales_%"]).T


def q1_agency_claims(m):
    heading("1. Agency Claims: why do agency ROI claims add up to more than the real effect?")
    tab = agency_claims(m)
    channels = tab.drop(index=PMAX)
    total = channels["claimed_share_of_sales_%"].sum()
    table(tab.round(1), "01_agency_claims", "High-spend vs low-spend weeks: what each channel would claim")
    print(f"Together the channels claim {total:.0f}% of all sales — as if only {100 - total:.0f}% would "
          "happen without ads.")
    fig, ax = plt.subplots(figsize=(10, 3.6))
    x = np.arange(len(channels))
    for dx, col, color, lbl in [(-0.2, "share_of_spend_%", "#9dc8f7", "share of ad spend"),
                                (0.2, "claimed_share_of_sales_%", "#257de0", "claimed share of all sales")]:
        ax.bar(x + dx, channels[col], 0.38, color=color, label=lbl)
        for xi, v in zip(x + dx, channels[col]):
            ax.text(xi, v + 0.6, "0" if v == 0 else f"{v:.1f}" if v < 1 else f"{v:.0f}", ha="center", fontsize=8, color=INK)
    ax.set_xticks(x, [lbl.replace(" (", "\n(") for lbl in channels.index], fontsize=8)
    ax.set_ylabel("%")
    chart_title(ax, "Agency Claims", f"Channels that grew together with sales claim the most: claims add up to {total:.0f}% of all sales")
    pmax_share = tab.loc[PMAX, "share_of_spend_%"]
    ax.text(0, -0.34, "* synthetic data.  TV, Outdoor and Sampling run before festivals by our choice, so they claim some of the season's sales.\n"
            f"Not shown: Google PMax ({pmax_share:.0f}% of ad spend), a campaign type that runs across many channels.",
            transform=ax.transAxes, fontsize=8, color=INK2)
    ax.legend(fontsize=8)
    save(fig, "01_agency_claims")


def q2_season(m):
    heading("2. Seasonality: how strong is the Diwali season?")
    sales = m["net_sales"]
    # Week counted from 1 January. Diwali moves, so its peak is in another week every year
    week = ((m["date"].dt.dayofyear - 1) // 7 + 1).rename("week")
    prof = m.groupby(week)["sales_index"].mean()
    fig, ax = plt.subplots(figsize=(10, 4))
    for i, (_, g) in enumerate(m.groupby("year")):
        ax.plot(week[g.index], g["sales_index"], color="#c4c4c4", linewidth=1, label="each year (2020–2024)" if i == 0 else None)
    ax.plot(prof.index, prof.values, color="#257de0", linewidth=2.5, label="average of the years")
    ax.axhline(1, color=INK2, linewidth=1)
    for d, dx, dy, ha in zip(PEAKS, (10, -8, 8), (-2, 4, 8), ("left", "right", "left")):
        i = m.index[m["date"] == d][0]
        ax.annotate(f"Diwali week {d.year}: {m['sales_index'][i]:.1f}×", (week[i], m["sales_index"][i]), xytext=(dx, dy),
                    textcoords="offset points", ha=ha, fontsize=8.5, color=INK)
        ax.plot(week[i], m["sales_index"][i], "o", color="#257de0", markersize=5)
    starts = pd.date_range("2023-01-01", "2024-01-01", freq="MS").dayofyear.to_numpy()[:12] / 7 + 1
    ax.set_xticks(starts + 2.1, ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_yticks([0, 0.5, 1, 1.5], ["0", "half of\nnormal", "normal week", "1.5 times\nnormal"])
    ax.set_ylim(0, 1.85); ax.set_xlim(0, 57)
    ax.set_ylabel("weekly sales compared\nwith a normal week")
    chart_title(ax, "Seasonality", "The Diwali season brings the highest weeks of most years, in October and early November")
    ax.legend(fontsize=8, loc="upper left")
    ax.text(0, -0.22, "Normal week = the middle (median) sales of the 13 weeks around it, so the brand's growth does not affect it.\n"
            "The season follows an Indian pattern that we added: the November peak of the source brands was moved to Diwali week and made smaller.",
            transform=ax.transAxes, fontsize=8, color=INK2)
    save(fig, "02_season")
    nd = m["month_of_year"].isin(SEASON_MONTHS)
    print(f"Oct–Nov: {nd.mean()*100:.0f}% of weeks, {sales[nd].sum()/sales.sum()*100:.0f}% of sales")
    top = m.nlargest(8, "sales_index")[["date", "net_sales", "sales_index"]]
    top["net_sales"] = (top["net_sales"] / CR).round(1)
    table(top.round(2).set_index("date"), "02_top_weeks", "Weeks furthest above their neighbourhood")


def q3_carry_over(m):
    heading("3. Carry-over (Adstock): how long does an ad keep working (carry-over)?")
    lags = range(0, 7)
    lag_corr = pd.DataFrame({CHANNELS[c][0]: [m["sales_index"].corr(rel(m[f"spend_{c}"]).shift(L)) for L in lags]
                             for c in ONLINE}, index=list(lags))
    lag_corr.index.name = "weeks_since_spend"
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.axhspan(-0.15, 0.15, color="#efefef", linewidth=0)                 # about 2 / sqrt(182 weeks)
    ax.text(3.05, 0.1, "grey band: too small\nto be sure, can be chance", fontsize=8, color=INK2, va="center")
    for c in ONLINE:
        lbl = CHANNELS[c][0]
        ax.plot(range(4), lag_corr[lbl].iloc[:4], color=CHANNELS[c][1], marker="o", markersize=6, label=lbl)
        ax.text(-0.06, lag_corr[lbl].iloc[0], f"{lag_corr[lbl].iloc[0]:.2f}", ha="right", va="center", fontsize=8.5, color=INK)
    for lbl, week in [("Facebook", 1), ("Instagram", 2)]:
        v = lag_corr.loc[week, lbl]
        ax.annotate(f"{lbl}: still {v:.2f}\n{week} week{'s' if week > 1 else ''} later", (week, v), xytext=(8, 8), textcoords="offset points", fontsize=8.5, color=INK)
    ax.axhline(0, color=INK2, linewidth=1)
    ax.set_xticks(range(4), ["same week\nas the ad", "1 week later", "2 weeks later", "3 weeks later"]); ax.set_xlim(-0.3, 3.6)
    ax.set_yticks([0, 0.2, 0.4, 0.6], ["no link", "0.2", "0.4", "0.6"]); ax.set_ylim(-0.25, 0.75)
    ax.set_ylabel("link between ad spend\nand sales")
    chart_title(ax, "Carry-over (Adstock)", "Shopping has a clear link with sales, in the same week; for the other channels the link is weak")
    ax.legend(fontsize=8.5, ncol=2)
    fig.tight_layout()
    fig.text(0.02, -0.05, "Link = correlation: 0 is no link, 1 is a perfect link.  " + NOT_SHOWN, fontsize=8, color=INK2)
    save(fig, "03_carry_over")
    table(lag_corr.round(2), "03_carry_over", "Correlation of sales with spend 0–6 weeks earlier")


def q4_spend_vs_sales(m):
    heading("4. Saturation (Spend vs Sales): does more spend mean more sales, or does spend just follow demand?")
    sales = m["net_sales"]
    season = m["month_of_year"].isin(SEASON_MONTHS)
    fig, ax = plt.subplots(figsize=(10, 4.4))
    x = np.arange(1, 6)
    ax.axvspan(4.5, 5.5, color="#cce3fd", alpha=0.6, linewidth=0)
    rows, in_sale = {}, []
    for c in ONLINE:
        q = pd.qcut(m[f"spend_{c}"], 5, labels=False, duplicates="drop")
        vals = sales.groupby(q).mean() / CR
        top = q == q.max()
        rows[CHANNELS[c][0]] = vals.round(1).to_list() + [f"{int((top & season).sum())} of {int(top.sum())}"]
        in_sale.append(f"{CHANNELS[c][0].split(' (')[0].replace('Display + Video', 'YouTube')} {int((top & season).sum())}")
        ax.plot(x[:len(vals)], vals.values, color=CHANNELS[c][1], marker="o", markersize=6, label=CHANNELS[c][0])
    low, high = [f(v[k] for v in rows.values() for k in range(4)) for f in (min, max)]
    ax.text(2.5, 10, f"most weeks: ₹{low:.0f}–{high:.0f} crore", ha="center", fontsize=9, color=INK)
    ax.set_xticks(x, ["lowest-spend\nweeks", "low", "middle", "high", "highest-spend\nweeks"]); ax.set_xlim(0.6, 5.5)
    ax.set_yticks([0, 10, 20, 30, 40], ["0", "₹10 crore", "₹20 crore", "₹30 crore", "₹40 crore"]); ax.set_ylim(0, 42)
    ax.set_ylabel("average weekly sales")
    ax.legend(fontsize=8.5, loc="upper left", ncol=2)
    chart_title(ax, "Saturation (Spend vs Sales)", "Sales are higher in high-spend weeks for some channels, but growth over the years is part of that")
    spend_groups = pd.DataFrame(rows, index=[f"group {i}" for i in range(1, 6)] + ["top weeks in Oct–Nov"]).T
    fig.tight_layout()
    fig.text(0.02, -0.08, f"Weeks are sorted by each channel's ad spend into 5 equal groups. Oct–Nov weeks among the 37 highest-spend weeks: "
             f"{', '.join(in_sale)}.\n" + NOT_SHOWN, fontsize=8, color=INK2)
    save(fig, "04_saturation")
    table(spend_groups, "04_sales_by_spend_quintile",
          "Average weekly sales (₹ crore) by spend group (group 5 = top 20% of spend weeks)")


def q5_budget_split(m):
    heading("5. Budget Split: how is the budget split today, and does it copy last year?")
    n = len(m)
    split = pd.DataFrame({str(y): shares(m[m["year"] == y]) for y in [2021, 2022, 2023]})
    split["2024 (Jan–May)"] = shares(m[m["year"] == 2024])   # data ends in May 2024
    split.index = [CHANNELS[c.replace("spend_", "")][0] for c in split.index]
    split.loc[PMAX] = (100 - split.sum()).clip(lower=0)   # the rest of the ad spend: a campaign type, shown apart from the channels
    table(split.round(1), "05_budget_split", "Share of ad spend by channel (%)")
    last52 = m.iloc[-52:][ALL_SPEND].sum()   # current plan for the planner: the last full year of weeks
    print(f"Last 52 weeks: total ₹{last52.sum()/CR:.1f} crore, online ₹{(last52[[f'spend_{c}' for c in ONLINE]].sum() + last52[PMAX_SPEND])/CR:.1f} "
          f"crore; average over all weeks: ₹{m[ALL_SPEND].sum().sum()/CR/(n/52.18):.1f} crore a year")
    fig, ax = plt.subplots(figsize=(10, 4.2))
    left = np.zeros(split.shape[1])
    colors = [v[1] for v in CHANNELS.values()] + ["#767676"]
    for (label, row), color in zip(split.iterrows(), colors):
        ax.barh(split.columns, row.values, left=left, color=color, edgecolor="white", linewidth=1.5, height=0.72, label=label)
        for i, v in enumerate(row.values):
            if v >= 4:
                ax.text(left[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        left += row.values
    ax.invert_yaxis(); ax.set_xlim(0, 100); ax.grid(False)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "half of the\nad budget", "75%", "full ad\nbudget"])
    chart_title(ax, "Budget Split", "Shopping falls each year as its money moves to PMax; together they stay at about half of the budget")
    ax.legend(ncol=5, fontsize=8.5, loc="upper center", bbox_to_anchor=(0.45, -0.17))
    fig.tight_layout()
    fig.text(0.02, -0.03, "PMax (Google Performance Max) is a campaign type that runs across many channels. It started in April 2022.  "
             "* synthetic data", fontsize=8, color=INK2)
    save(fig, "05_budget_split")


def q6_size_and_growth(m):
    heading("6. Sales Growth: how big is the business, and how fast is it growing?")
    sales = m["net_sales"]
    yr = m.groupby("year").agg(weeks=("week_id", "size"), net_sales=("net_sales", "sum"))
    yr["ad_spend"] = m.groupby("year")[ALL_SPEND].sum().sum(axis=1)
    yr["online_spend"] = m.groupby("year")[[f"spend_{c}" for c in ONLINE] + [PMAX_SPEND]].sum().sum(axis=1)
    yr["avg_week_sales_cr"] = (yr["net_sales"] / yr["weeks"] / CR).round(1)
    yr["ad_to_sales_%"] = (yr["ad_spend"] / yr["net_sales"] * 100).round(1)
    for c in ["net_sales", "ad_spend", "online_spend"]:
        yr[c] = (yr[c] / CR).round(1)
    table(yr.rename(columns={"net_sales": "net_sales_cr", "ad_spend": "ad_spend_cr", "online_spend": "online_spend_cr"}),
          "06_yearly_sales_and_spend", "Sales and ad spend by year (₹ crore)")
    growth_avg = ((yr.loc[2023, "net_sales"] / yr.loc[2021, "net_sales"]) ** 0.5 - 1) * 100
    fig, ax = plt.subplots(figsize=(10, 4.2))
    for y in [2021, 2022, 2023]:                                          # full years only
        total, before = [m.loc[m["year"] == k, "net_sales"].sum() / CR for k in (y, y - 1)]
        growth = f" ({(total / before - 1) * 100:+.0f}%)" if y > 2021 else ""
        ax.axvspan(pd.Timestamp(y, 1, 1), pd.Timestamp(y, 12, 31), color="#eef5fd" if y % 2 else "white", linewidth=0)
        ax.text(pd.Timestamp(y, 6, 30), 52, f"{y}\n₹{total:,.0f} crore{growth}", ha="center", fontsize=9.5, color=INK, fontweight="bold")
    ax.text(pd.Timestamp(2024, 3, 15), 52, "2024\n(to May only)", ha="center", fontsize=8.5, color=INK2)
    ax.plot(m["date"], sales / CR, color="#257de0")
    for _, r in m[m["date"].isin(PEAKS)].iterrows():
        ax.annotate(f"Diwali week\n₹{r['net_sales']/CR:.0f} crore", (r["date"], r["net_sales"] / CR), xytext=(0, 5),
                    textcoords="offset points", ha="center", va="bottom", fontsize=8.5, color=INK)
    ax.set_yticks([0, 10, 20, 30, 40, 50], ["0"] + [f"₹{v} crore" for v in range(10, 51, 10)]); ax.set_ylim(0, 60)
    ax.xaxis.set_major_locator(mdates.MonthLocator(bymonth=(1, 7))); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.set_ylabel("sales in one week")
    chart_title(ax, "Sales Growth", f"The business grows about {growth_avg:.0f}% a year, with a peak in Diwali week")
    save(fig, "06_weekly_sales")


def q7_channel_correlation(m):
    heading("7. Channel Correlation: do channels move together so much that they cannot be separated?")
    corr = m[SPEND].corr()
    corr.index = corr.columns = [CHANNELS[c.replace("spend_", "")][0].split(" (")[0].replace("Display + Video", "YouTube") for c in SPEND]
    low = corr.where(np.tril(np.ones(corr.shape, dtype=bool), -1)).iloc[1:, :-1]     # each pair once, without the 1.00 diagonal
    a, b = low.drop(index=[i for i in low.index if i.endswith("*")]).stack().idxmax()     # strongest pair of the real channels
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.imshow(low.values, cmap=DIVERGING, vmin=-1, vmax=1, aspect="auto")
    ax.set_xticks(range(low.shape[1]), low.columns, fontsize=9.5); ax.set_yticks(range(low.shape[0]), low.index, fontsize=9.5)
    ax.grid(False); ax.spines[["left", "bottom"]].set_visible(False); ax.tick_params(length=0)
    for i in range(low.shape[0]):
        for j in range(i + 1):
            v = low.values[i, j]
            top = (low.index[i], low.columns[j]) == (a, b)
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=9.5, color=INK,
                    fontweight="bold" if top else "normal")
    ax.text(3.0, 0.75, "How to read a box\n"
            "near 1 (red): the two spends rise and fall together\n"
            "near 0 (grey): not linked\n"
            "near −1 (blue): one rises when the other falls", fontsize=9.5, color=INK, va="center", linespacing=1.6)
    chart_title(ax, "Channel Correlation", f"Real channels: {b} and {a} rise together the most ({low.loc[a, b]:.2f}); the * channels share festival campaigns")
    fig.tight_layout()
    fig.text(0.02, -0.03, "* synthetic data.  " + NOT_SHOWN, fontsize=8, color=INK2)
    save(fig, "07_channel_correlation")
    v = vif(m[SPEND]).rename("VIF").round(1).to_frame()
    v.index = corr.index
    table(v, "07_channel_vif", "Variance inflation factor (VIF) of channel spends (below 5 = can be separated)")


def q8_festivals(m, festivals):
    heading("8. Festivals: which Indian festivals actually move sales?")
    # People shop before a festival, so each one counts for the week with most of the 7 days up to it
    week, f = m.set_index("date")["week_id"], festivals.loc[festivals["festival_name"] != "Diwali", ["festival_date", "festival_name"]].copy()
    f["week_id"] = [week.get(shopping_week(d)) for d in f.pop("festival_date")]
    f, known = f.dropna(), set(f["festival_name"])
    extra = [(week[shopping_week(d)], n) for n, (*_, days) in SMALL_FESTIVALS.items() if n not in known for d in days]
    extra += [(week[d - pd.Timedelta(weeks=1)], "Week before Diwali") for d in PEAKS] + [(week[d], "Diwali") for d in PEAKS]
    f = pd.concat([f, pd.DataFrame(extra, columns=["week_id", "festival_name"])]).merge(m[["week_id", "sales_index"]], on="week_id")
    fest = f.groupby("festival_name")["sales_index"].agg(["mean", "count"])
    fest["uplift_%"] = (fest["mean"] - 1) * 100
    fest = fest.sort_values("uplift_%")
    fig, ax = plt.subplots(figsize=(10, 5.8))
    colors = ["#ec4647" if v < 0 else "#257de0" for v in fest["uplift_%"]]
    ax.axvspan(-6, 6, color="#efefef", linewidth=0)
    ax.barh(fest.index, fest["uplift_%"], color=colors, height=0.65)
    why = {n: "changes a lot from year to year" for n in ["Muharram", "Id-ul-Zuha (Bakrid)"]}
    for i, (name, v) in enumerate(fest["uplift_%"].items()):
        text = "0%" if abs(v) < 0.5 else f"{v:+.0f}%"
        ax.text(v + (1 if v >= 0 else -1), i, text + (f"  ({why[name]})" if name in why else ""), va="center",
                ha="left" if v >= 0 else "right", fontsize=8.5, color=INK)
    ax.axvline(0, color=INK2, linewidth=1); ax.grid(axis="x", color=GRID); ax.grid(axis="y", visible=False)
    ax.set_xticks([-10, 0, 10, 20, 30, 40, 50], ["10% less", "normal\nweek", "10% more", "20% more", "30% more", "40% more", "50% more"], fontsize=9)
    ax.set_xlim(-24, 62); ax.tick_params(axis="y", labelsize=9)
    ax.set_xlabel("sales in the festival week compared with a normal week")
    chart_title(ax, "Festivals", "Diwali week lifts sales the most; most other festivals are near a normal week")
    fig.tight_layout()
    fig.text(0.02, -0.06, "Each bar is the average of 3–4 years (Maha Shivratri: 1 year). Grey band = within 6% of a normal week.\n"
             "The festival weeks follow the Indian season pattern that we added (docs/data/indian_season.md).", fontsize=8, color=INK2)
    save(fig, "08_festivals")
    table(fest[["uplift_%", "count"]].sort_values("uplift_%", ascending=False).round(2), "08_festival_uplift",
          "Sales in festival weeks vs a normal week (%)")
    diwali = f[f["festival_name"] == "Diwali"].merge(m[["week_id", "year"]], on="week_id")
    print("Diwali week by year:", ", ".join(f"{y}: {(r - 1) * 100:+.0f}%" for y, r in zip(diwali["year"], diwali["sales_index"])))


def q9_price_promotions(m, price):
    heading("9. Price and Promotions: do price and promotions move sales?")
    pp = price.merge(m[["week_id", "date", "sales_index", "month_of_year"]], on="week_id")
    promo = pp.groupby("promo_type").agg(weeks=("week_id", "size"), sales_vs_normal=("sales_index", "mean"),
                                         festive_weeks=("month_of_year", lambda s: int(s.isin(SEASON_MONTHS).sum())))
    promo["uplift_%"] = ((promo["sales_vs_normal"] - 1) * 100).round(1)
    table(promo.drop(columns="sales_vs_normal"), "09_promotion_types", "Sales by offer label vs a normal week (offer names are synthetic)")
    t = pd.qcut(m["discount_rate"], 3, labels=False)                    # 3 equal groups of weeks by discount
    disc = pd.DataFrame({"discount_from_%": m["discount_rate"].groupby(t).min() * 100,
                         "discount_to_%": m["discount_rate"].groupby(t).max() * 100,
                         "weeks": t.value_counts().sort_index(),
                         "sales_vs_normal_%": (m["sales_index"].groupby(t).mean() - 1) * 100})
    disc.index = ["small discount", "medium discount", "large discount"]
    r = m["discount_rate"].corr(m["sales_index"])
    no_sale = ~m["month_of_year"].isin(SEASON_MONTHS)
    disc["without_oct_nov_%"] = ((m.loc[no_sale, "sales_index"].groupby(t[no_sale]).mean() - 1) * 100).values
    label = lambda v: "0%" if abs(v) < 0.5 else f"{v:+.0f}%"
    fig, ax = plt.subplots(figsize=(10, 4.2))
    x = np.arange(3)
    for dx, col, color, name in [(-0.2, "sales_vs_normal_%", "#257de0", "all weeks"),
                                 (0.2, "without_oct_nov_%", "#9dc8f7", "without October and November")]:
        ax.bar(x + dx, disc[col], 0.38, color=color, label=name)
        for xi, v in zip(x + dx, disc[col]):
            ax.text(xi, max(v, 0) + 0.4, label(v), ha="center", fontsize=10, color=INK)
    ax.axhline(0, color=INK2, linewidth=1)
    ax.set_xticks(x, [f"{n.capitalize()}\n({a:.0f}–{b:.0f}% off)" for n, a, b in
                      zip(disc.index, disc["discount_from_%"], disc["discount_to_%"])], fontsize=9.5)
    ax.set_yticks([0, 5, 10, 15, 20], ["normal\nweek", "5% more", "10% more", "15% more", "20% more"]); ax.set_ylim(-1, 21)
    ax.set_ylabel("sales compared\nwith a normal week")
    chart_title(ax, "Price and Promotions", f"Large discounts seem to add {disc['sales_vs_normal_%'].iloc[-1]:.0f}% to sales "
                 f"({label(disc['without_oct_nov_%'].iloc[-1])} without the Diwali season)")
    ax.legend(fontsize=9, loc="upper left")
    fig.tight_layout()
    fig.text(0.02, -0.04, "The weeks are cut into 3 equal groups by the discount on the price.", fontsize=8, color=INK2)
    table(disc.round(1), "09_discount_groups", "Sales by discount level (3 groups of weeks)")
    print(f"Correlation of discount rate with sales index: {r:.2f}")
    print(f"Large discount without Oct–Nov: {(m.loc[no_sale & (t == 2), 'sales_index'].mean() - 1) * 100:+.0f}% vs a normal week")
    save(fig, "09_discount")


def q10_holdout(m):
    heading("10. Test Period (Holdout): are the last 12 weeks (the MAPE test) like the training weeks?")
    n = len(m)
    tr, ho = m.iloc[: n - HOLDOUT], m.iloc[n - HOLDOUT:]
    cmp_ = pd.DataFrame({"train_mean": tr[ALL_SPEND].mean() / CR, "holdout_mean": ho[ALL_SPEND].mean() / CR})
    cmp_["holdout_vs_train"] = (cmp_["holdout_mean"] / cmp_["train_mean"]).round(2)
    cmp_.index = [CHANNELS[c.replace("spend_", "")][0] for c in SPEND] + [PMAX]
    table(cmp_.round(2), "10_holdout_vs_train", "Average weekly spend (₹ crore): training vs holdout weeks")
    print(f"Holdout: {ho['date'].min():%d %b %Y} – {ho['date'].max():%d %b %Y}; Diwali-season weeks in holdout: "
          f"{int(ho['month_of_year'].isin(SEASON_MONTHS).sum())}; sales ₹{ho['net_sales'].min()/CR:.1f}–"
          f"{ho['net_sales'].max()/CR:.1f} crore a week")
    fig, ax = plt.subplots(figsize=(10, 4.2))
    recent = m.iloc[-40:]
    start, end = ho["date"].min() - pd.Timedelta(days=3), ho["date"].max() + pd.Timedelta(days=3)
    ax.axvspan(start, end, color="#cce3fd", alpha=0.6, linewidth=0)
    ax.plot(recent["date"], recent["net_sales"] / CR, color="#257de0")
    peak = recent.loc[recent["net_sales"].idxmax()]
    ax.annotate(f"Diwali week\n₹{peak['net_sales']/CR:.0f} crore", (peak["date"], peak["net_sales"] / CR), xytext=(8, -2),
                textcoords="offset points", va="top", fontsize=9, color=INK)
    middle = start + (end - start) / 2
    ax.text(middle, 50, "TEST: last 12 weeks\n(the model did not learn from these)", ha="center", fontsize=9, fontweight="bold", color=INK)
    ax.text(recent["date"].min(), 50, f"LEARNING: first {len(tr)} weeks\n(only the last {40 - HOLDOUT} are shown)", fontsize=9, fontweight="bold", color=INK)
    ax.text(middle, 16, f"₹{ho['net_sales'].min()/CR:.0f}–{ho['net_sales'].max()/CR:.0f} crore a week,\nno Diwali peak", ha="center", fontsize=9, color=INK)
    ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.set_yticks([0, 10, 20, 30, 40, 50], ["0"] + [f"₹{v} crore" for v in range(10, 51, 10)]); ax.set_ylim(0, 58)
    ax.set_ylabel("sales in one week")
    chart_title(ax, "Test Period (Holdout)", "The model is tested on 12 weeks without Diwali: a fair test for usual sales, but not for the peak")
    fig.tight_layout()
    fig.text(0.02, -0.04, "A small brand (0.9% of sales) stops selling in the second test week.", fontsize=8, color=INK2)
    save(fig, "10_holdout")


INSIGHTS = [   # numbered by importance for the use case and the model (docs/eda/eda_findings.md)
    ("01_agency_claims", "Agency-style claims add up to 40% of sales", "estimate all channels together"),
    ("02_season", "Diwali week ~1.4x a normal week", "pre-Diwali, Diwali and build-up flags"),
    ("03_carry_over", "Only Shopping has a clear same-week link", "adstock priors per channel"),
    ("04_saturation", "Spend and sales grow together", "trend and Diwali flags"),
    ("05_budget_split", "Shopping money moved to PMax; others change slowly", "current plan for the planner"),
    ("06_weekly_sales", "+16% a year growth", "trend input"),
    ("07_channel_correlation", "The channels can be separated", "all channels kept, PMax as its own input; lift test for Facebook"),
    ("08_festivals", "The Diwali season lifts sales the most", "small-festival flag"),
    ("09_discount", "Large discounts: only about +5%", "discount rate input"),
    ("10_holdout", "The MAPE test weeks have no Diwali peak", "explains the test result"),
]


def summary():
    heading("The 10 insights for the use case and the model")
    for number, (name, finding, model_use) in enumerate(INSIGHTS, 1):
        print(f"{number:>2}. {name + '.png':<28} {finding:<45} -> {model_use}")


def main() -> None:
    m, festivals, price = load()
    print(f"aquaveil_india: {len(m)} weeks × {m.shape[1]} columns, {m['date'].min():%d %b %Y} – {m['date'].max():%d %b %Y}")
    q1_agency_claims(m)
    q2_season(m)
    q3_carry_over(m)
    q4_spend_vs_sales(m)
    q5_budget_split(m)
    q6_size_and_growth(m)
    q7_channel_correlation(m)
    q8_festivals(m, festivals)
    q9_price_promotions(m, price)
    q10_holdout(m)
    summary()
    heading("Done")
    print("10 charts in docs/eda/figures/, tables in docs/eda/tables/; insights and decisions: docs/eda/eda_findings.md")


if __name__ == "__main__":
    main()
