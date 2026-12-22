"""Phase 4 EDA as a script: the same analysis as notebooks/01_eda.ipynb, without a notebook.

Answers the 10 EDA questions that matter most for the use case and the model, numbered by importance (1 = most
important). Saves one chart per question to docs/eda/figures/ and the numbers to docs/eda/tables/, and prints both.
The written insights are in docs/eda/eda_findings.md.

Usage (after make dataset):  make eda   or   python src/eda/run_eda.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # save charts to files, no window
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed" / "aquaveil_india"
TABLES = DATA / "tables"
FIG_DIR = ROOT / "docs" / "eda" / "figures"
OUT = ROOT / "docs" / "eda" / "tables"
CR = 1e7   # 1 crore = 10 million rupees
HOLDOUT = 12

# Chart style: one colour per channel, always the same (as in the notebook)
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"figure.dpi": 110, "savefig.dpi": 150, "font.size": 10, "axes.titlesize": 11,
                     "axes.titleweight": "bold", "axes.edgecolor": INK2, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "text.color": INK,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "axes.axisbelow": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
                     "lines.linewidth": 2, "legend.frameon": False})
CHANNELS = {   # model group -> (label, colour, real or synthetic)
    "google_shopping_pmax": ("Shopping + PMax (retail media)", "#257de0", "real"),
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
    # Shopping and PMax separately (insight 1); the model uses their sum, spend_google_shopping_pmax
    media = pd.read_csv(TABLES / "fact_media.csv").merge(pd.read_csv(TABLES / "dim_channel.csv"), on="channel_id")
    for name in ["GOOGLE_SHOPPING", "GOOGLE_PMAX"]:
        weekly = media[media["channel_name"] == name].groupby("week_id")["spend"].sum()
        m[f"spend_{name.lower()}"] = m["week_id"].map(weekly).fillna(0.0)
    festivals = pd.read_csv(TABLES / "dim_festival.csv")
    price = pd.read_csv(TABLES / "fact_price_promotion.csv")
    return m, festivals, price


def shares(frame):
    s = frame[SPEND].sum()
    return s / s.sum() * 100


PMAX = "PMax (campaign type)"   # runs across many channels, so it is in the table but not in the chart or the total
CLAIMS = {"google_shopping": "Shopping", "google_pmax": PMAX,
          **{c: v[0] for c, v in CHANNELS.items() if c != "google_shopping_pmax"}}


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
    heading("1. Why do agency ROI claims add up to more than the real effect?")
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
    ax.set_title(f"If every channel takes credit on its own, ads would claim {total:.0f}% of all sales")
    pmax_share = tab.loc[PMAX, "share_of_spend_%"]
    ax.text(0, -0.34, "* synthetic data.  TV: sales were not higher in TV weeks, so its claim is 0.\n"
            f"Not shown: Google PMax ({pmax_share:.0f}% of ad spend), a campaign type that runs across many channels.",
            transform=ax.transAxes, fontsize=8, color=INK2)
    ax.legend(fontsize=8)
    save(fig, "01_agency_claims")


def q2_season(m):
    heading("2. How strong is the year-end season?")
    sales = m["net_sales"]
    # Week counted from 1 January, so Black Friday is week 47 every year (by ISO number it is week 48 in 2020)
    week = ((m["date"].dt.dayofyear - 1) // 7 + 1).rename("week")
    prof = m.groupby(week)["sales_index"].mean()
    fig, ax = plt.subplots(figsize=(10, 4))
    for i, (_, g) in enumerate(m.groupby("year")):
        ax.plot(week[g.index], g["sales_index"], color="#c4c4c4", linewidth=1, label="each year (2020–2024)" if i == 0 else None)
    ax.plot(prof.index, prof.values, color="#257de0", linewidth=2.5, label="average of the years")
    ax.axhline(1, color=INK2, linewidth=1)
    for w, text, dx, dy, ha in [(47, "Black Friday week", -12, 0, "right"), (48, "Cyber Week", 10, 6, "left"),
                                (51, "week before\nChristmas", 0, -30, "center"), (1, "New Year", 4, 14, "left")]:
        ax.annotate(f"{text}: {prof[w]:.1f}×", (w, prof[w]), xytext=(dx, dy), textcoords="offset points", ha=ha,
                    fontsize=8.5, color=INK)
        ax.plot(w, prof[w], "o", color="#257de0", markersize=5)
    starts = pd.date_range("2023-01-01", "2024-01-01", freq="MS").dayofyear.to_numpy()[:12] / 7 + 1
    ax.set_xticks(starts + 2.1, ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_yticks([0, 1, 2, 3], ["0", "normal week", "2 times\nnormal", "3 times\nnormal"])
    ax.set_ylim(0, 3.4); ax.set_xlim(0, 55)
    ax.set_ylabel("weekly sales compared\nwith a normal week")
    ax.set_title("Sales are near normal all year, except the Black Friday sale in late November")
    ax.legend(fontsize=8, loc="upper left")
    ax.text(0, -0.17, "Normal week = the middle (median) sales of the 13 weeks around it, so the brand's growth does not affect it.",
            transform=ax.transAxes, fontsize=8, color=INK2)
    save(fig, "02_season")
    nd = m["month_of_year"].isin([11, 12])
    print(f"Nov–Dec: {nd.mean()*100:.0f}% of weeks, {sales[nd].sum()/sales.sum()*100:.0f}% of sales")
    top = m.nlargest(8, "sales_index")[["date", "net_sales", "sales_index"]]
    top["net_sales"] = (top["net_sales"] / CR).round(1)
    table(top.round(2).set_index("date"), "02_top_weeks", "Weeks furthest above their neighbourhood")


def q3_carry_over(m):
    heading("3. How long does an ad keep working (carry-over)?")
    lags = range(0, 7)
    lag_corr = pd.DataFrame({CHANNELS[c][0]: [m["sales_index"].corr(rel(m[f"spend_{c}"]).shift(L)) for L in lags]
                             for c in ONLINE}, index=list(lags))
    lag_corr.index.name = "weeks_since_spend"
    order = ["google_shopping_pmax", "google_search", "meta_facebook", "meta_instagram", "google_display_video"]
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.axhspan(-0.15, 0.15, color="#efefef", linewidth=0)                 # about 2 / sqrt(182 weeks)
    x = np.arange(len(order))
    for L, name, color in [(0, "same week", "#1a5fb4"), (1, "1 week later", "#6aaaf0"), (2, "2 weeks later", "#bcd9f8")]:
        vals = [lag_corr.loc[L, CHANNELS[c][0]] for c in order]
        ax.bar(x + (L - 1) * 0.27, vals, 0.25, color=color, label=name)
        for xi, v in zip(x + (L - 1) * 0.27, vals):
            ax.text(xi, max(v, 0) + 0.012, f"{v:.2f}", ha="center", fontsize=8, color=INK)
    ax.axhline(0, color=INK2, linewidth=1)
    ax.set_xticks(x, [CHANNELS[c][0].replace(" (", "\n(") for c in order], fontsize=9)
    ax.set_yticks([0, 0.2, 0.4, 0.6], ["no link", "0.2", "0.4", "0.6"]); ax.set_ylim(-0.17, 0.75)
    ax.set_ylabel("link between ad spend\nand sales")
    ax.set_title("Shopping and Search ads work in the same week; Facebook and Instagram seem to work 1–2 weeks longer")
    ax.legend(fontsize=9, title="sales measured in the", title_fontsize=8)
    ax.text(0, -0.24, "Link = correlation: 0 is no link, 1 is a perfect link. Grey band: too small to be sure, it can be chance.",
            transform=ax.transAxes, fontsize=8, color=INK2)
    save(fig, "03_carry_over")
    table(lag_corr.round(2), "03_carry_over",
          "Correlation of sales with spend 0–6 weeks earlier")


def q4_spend_vs_sales(m):
    heading("4. Does more spend mean more sales, or does spend just follow demand?")
    sales = m["net_sales"]
    nov_dec = m["month_of_year"].isin([11, 12])
    rows = {}
    for c in ONLINE:
        q = pd.qcut(m[f"spend_{c}"], 5, labels=False, duplicates="drop")
        top = q == q.max()
        rows[CHANNELS[c][0]] = (sales.groupby(q).mean() / CR).round(1).to_list() + [f"{int((top & nov_dec).sum())} of {int(top.sum())}"]
    online = m[[f"spend_{c}" for c in ONLINE]].sum(axis=1)               # all online channels together
    q = pd.qcut(online, 5, labels=False)
    avg, avg_no_sale = sales.groupby(q).mean() / CR, sales[~nov_dec].groupby(q[~nov_dec]).mean() / CR
    spend_avg, top = online.groupby(q).mean() / CR, q == 4
    rows["All online channels"] = avg.round(1).to_list() + [f"{int((top & nov_dec).sum())} of {int(top.sum())}"]
    rows["All online, without Nov–Dec"] = avg_no_sale.round(1).to_list() + ["-"]
    spend_groups = pd.DataFrame(rows, index=[f"group {i}" for i in range(1, 6)] + ["top weeks in Nov–Dec"]).T
    fig, ax = plt.subplots(figsize=(10, 4))
    x = np.arange(5)
    for dx, vals, color, name in [(-0.2, avg, "#257de0", "all weeks"), (0.2, avg_no_sale, "#bcd9f8", "without November and December")]:
        ax.bar(x + dx, vals, 0.38, color=color, label=name)
        for xi, v in zip(x + dx, vals):
            ax.text(xi, v + 0.5, f"₹{v:.0f} cr", ha="center", fontsize=8.5, color=INK)
    names = ["lowest-spend weeks", "low", "middle", "high", "highest-spend weeks"]
    ax.set_xticks(x, [f"{n}\n(₹{s:.1f} cr on ads a week)" for n, s in zip(names, spend_avg)], fontsize=8.5)
    ax.set_ylim(0, 44); ax.set_ylabel("average weekly sales, ₹ crore")
    ax.set_title("Sales are highest when ad spend is highest, but about half of those weeks are in the Nov–Dec sale season")
    ax.legend(fontsize=9, loc="upper left")
    ax.text(0, -0.25, f"Weeks sorted by online ad spend into 5 equal groups; {int((top & nov_dec).sum())} of the {int(top.sum())} highest-spend "
            "weeks are in Nov–Dec.\nThe rest of the rise also includes the brand's growth, so this chart alone does not prove that ads work.",
            transform=ax.transAxes, fontsize=8, color=INK2, va="top")
    save(fig, "04_spend_quintiles")
    table(spend_groups, "04_sales_by_spend_quintile",
          "Average weekly sales (₹ crore) by spend group (group 5 = top 20% of spend weeks)")


def q5_budget_split(m):
    heading("5. How is the budget split today, and does it copy last year?")
    n = len(m)
    split = pd.DataFrame({str(y): shares(m[m["year"] == y]) for y in [2021, 2022, 2023]})
    split["2024 (Jan–May)"] = shares(m[m["year"] == 2024])   # data ends in May 2024
    split.index = [CHANNELS[c.replace("spend_", "")][0] for c in split.index]
    table(split.round(1), "05_budget_split", "Share of ad spend by channel (%)")
    last52 = m.iloc[-52:][SPEND].sum()   # current plan for the planner: the last full year of weeks
    print(f"Last 52 weeks: total ₹{last52.sum()/CR:.1f} crore, online ₹{last52[[f'spend_{c}' for c in ONLINE]].sum()/CR:.1f} "
          f"crore; average over all weeks: ₹{m[SPEND].sum().sum()/CR/(n/52.18):.1f} crore a year")
    fig, ax = plt.subplots(figsize=(10, 3.8))
    left = np.zeros(split.shape[1])
    for (label, row), c in zip(split.iterrows(), CHANNELS):
        ax.barh(split.columns, row.values, left=left, color=CHANNELS[c][1], edgecolor="white", linewidth=1.5, height=0.7, label=label)
        for i, v in enumerate(row.values):
            if v >= 4:
                ax.text(left[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center", color="white", fontsize=9, fontweight="bold")
        left += row.values
    ax.invert_yaxis(); ax.set_xlim(0, 100); ax.grid(False)
    ax.set_xticks([0, 25, 50, 75, 100], ["0%", "25%", "half of the\nad budget", "75%", "100%"])
    insta = split.loc["Instagram"]
    ax.set_title(f"The budget split hardly changes: about half goes to Shopping + PMax every year\n"
                 f"The one big change is Instagram ({insta.iloc[0]:.0f}% → {insta.iloc[-1]:.0f}%)")
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.2))
    save(fig, "05_budget_split")


def q6_size_and_growth(m):
    heading("6. How big is the business, and how fast is it growing?")
    sales = m["net_sales"]
    yr = m.groupby("year").agg(weeks=("week_id", "size"), net_sales=("net_sales", "sum"))
    yr["ad_spend"] = m.groupby("year")[SPEND].sum().sum(axis=1)
    yr["online_spend"] = m.groupby("year")[[f"spend_{c}" for c in ONLINE]].sum().sum(axis=1)
    yr["avg_week_sales_cr"] = (yr["net_sales"] / yr["weeks"] / CR).round(1)
    yr["ad_to_sales_%"] = (yr["ad_spend"] / yr["net_sales"] * 100).round(1)
    for c in ["net_sales", "ad_spend", "online_spend"]:
        yr[c] = (yr[c] / CR).round(1)
    table(yr.rename(columns={"net_sales": "net_sales_cr", "ad_spend": "ad_spend_cr", "online_spend": "online_spend_cr"}),
          "06_yearly_sales_and_spend", "Sales and ad spend by year (₹ crore)")
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(m["date"], sales / CR, color="#257de0")
    for y in [2021, 2022, 2023]:                                          # full years only
        g = m[m["year"] == y]
        total, before = g["net_sales"].sum() / CR, m.loc[m["year"] == y - 1, "net_sales"].sum() / CR
        growth = f" ({(total / before - 1) * 100:+.0f}%)" if y > 2021 else ""
        ax.axvspan(pd.Timestamp(y, 1, 1), pd.Timestamp(y, 12, 31), color="#f3f8fe" if y % 2 else "white", linewidth=0)
        ax.text(pd.Timestamp(y, 6, 15), 126, f"{y}\n₹{total:,.0f} crore{growth}", ha="center", fontsize=9.5, color=INK, fontweight="bold")
    ax.text(pd.Timestamp(2024, 3, 15), 126, "2024\n(to May only)", ha="center", fontsize=8.5, color=INK2)
    bf = m[(m["month_of_year"] == 11) & (m["date"].dt.day.between(20, 23))]
    for _, r in bf.iterrows():
        ax.annotate(f"Black Friday\n₹{r['net_sales']/CR:.0f} cr", (r["date"], r["net_sales"] / CR), xytext=(-6, 0) if r["year"] > 2020 else (8, 0),
                    textcoords="offset points", ha="right" if r["year"] > 2020 else "left", va="top", fontsize=8, color=INK2)
    ax.set_ylim(0, 146); ax.set_yticks(range(0, 121, 20)); ax.set_ylabel("weekly sales, ₹ crore")
    ax.set_title("The business grows almost 20% a year, with one big sale peak every November")
    save(fig, "06_weekly_sales")


def q7_channel_correlation(m):
    heading("7. Do channels move together so much that they cannot be separated?")
    corr = m[SPEND].corr()
    corr.index = corr.columns = [CHANNELS[c.replace("spend_", "")][0].split(" (")[0].replace("Display + Video", "YouTube") for c in SPEND]
    real = corr.index[:len(ONLINE)]
    pairs = pd.Series({f"{a} and {b}": corr.loc[a, b] for i, a in enumerate(real) for b in real[i + 1:]}).sort_values()
    offline = corr.iloc[len(ONLINE):].where(lambda t: t < 0.999).abs().max().max()
    fig, ax = plt.subplots(figsize=(10, 4.2))
    ax.barh(pairs.index, pairs.values, color=["#9dc8f7"] * (len(pairs) - 1) + ["#257de0"], height=0.65)
    for i, v in enumerate(pairs.values):
        ax.text(v + 0.01, i, f"{v:.2f}", va="center", fontsize=8.5, color=INK)
    ax.set_xlim(0, 1); ax.set_xticks([0, 0.25, 0.5, 0.75, 1], ["0\nnot linked", "0.25", "0.50", "0.75", "1\nalways rise together"])
    ax.grid(axis="x", color=GRID); ax.grid(axis="y", visible=False); ax.tick_params(axis="y", labelsize=9)
    ax.set_xlabel("how much the spend of two channels rises and falls together")
    ax.set_title("Shopping and Facebook spend rise together the most, but every channel can still be measured on its own")
    ax.text(0, -0.3, f"TV, outdoor and sampling are synthetic and hardly linked to any channel (largest {offline:.2f}). "
            f"Extra check (VIF): largest {vif(m[SPEND]).max():.1f}, the usual limit is 5.", transform=ax.transAxes, fontsize=8, color=INK2)
    save(fig, "07_channel_correlation")
    v = vif(m[SPEND]).rename("VIF").round(1).to_frame()
    v.index = corr.index
    table(corr.round(2), "07_channel_correlation",
          "Correlation between channel spends")
    table(v, "07_channel_vif",
          "Variance inflation factor (VIF) of channel spends (below 5 = can be separated)")


def q8_festivals(m, festivals):
    heading("8. Which Indian festivals actually move sales?")
    f = festivals.merge(m[["week_id", "date", "sales_index"]], on="week_id")
    f["uplift"] = (f["sales_index"] - 1) * 100
    fest = f.groupby("festival_name")["uplift"].agg(["mean", "min", "max", "count"]).sort_values("mean")
    fest.columns = ["uplift_%", "lowest_year_%", "highest_year_%", "count"]
    diwali = f[f["festival_name"] == "Diwali"].sort_values("date")
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.axvspan(-10, 10, color="#efefef", linewidth=0, label="within 10% of normal")
    for i, name in enumerate(fest.index):
        g = f[f["festival_name"] == name]
        ax.plot(g["uplift"], [i] * len(g), "o", color="#9dc8f7", markersize=6, label="each year" if i == 0 else None)
        ax.plot(fest.loc[name, "uplift_%"], i, "D", color="#1a5fb4", markersize=7, label="average" if i == 0 else None)
    pos = {n: i for i, n in enumerate(fest.index)}
    ax.text(70, pos["Guru Nanak's Birthday"], "falls in the November sale\nevery year", va="center", fontsize=8.5, color=INK)
    ax.text(diwali["uplift"].max() + 2.5, pos["Diwali"], "2023: close to the November sale;  "
            + ",  ".join(f"{d.year}: {u:+.0f}%" for d, u in zip(diwali["date"], diwali["uplift"]) if d.year < 2023),
            va="center", fontsize=8.5, color=INK)
    ax.axvline(0, color=INK2, linewidth=1)
    ax.set_yticks(range(len(fest)), fest.index, fontsize=9); ax.set_ylim(-0.7, len(fest) - 0.3)
    ax.set_xticks([-30, -10, 0, 10, 30, 50, 70], ["-30%", "-10%", "normal\nweek", "+10%", "+30%", "+50%", "+70%"]); ax.set_xlim(-38, 95)
    ax.grid(axis="x", color=GRID); ax.grid(axis="y", visible=False)
    ax.set_xlabel("sales in the festival week compared with a normal week")
    ax.set_title("No Indian festival clearly lifts sales on its own: most weeks stay close to normal")
    ax.legend(fontsize=9, loc="lower right")
    save(fig, "08_festivals")
    table(fest.sort_values("uplift_%", ascending=False).round(1), "08_festival_uplift",
          "Sales in festival weeks vs a normal week (%)")


def q9_price_promotions(m, price):
    heading("9. Do price and promotions move sales?")
    pp = price.merge(m[["week_id", "sales_index", "month_of_year"]], on="week_id")
    promo = pp.groupby("promo_type").agg(weeks=("week_id", "size"), sales_vs_normal=("sales_index", "mean"),
                                         november_weeks=("month_of_year", lambda s: int((s == 11).sum())))
    promo["uplift_%"] = ((promo["sales_vs_normal"] - 1) * 100).round(1)
    table(promo.drop(columns="sales_vs_normal"), "09_promotion_types",
          "Sales by offer label vs a normal week (offer names are synthetic: do not compare them)")
    nov_dec = m["month_of_year"].isin([11, 12])
    t = pd.qcut(m["discount_rate"], 3, labels=False)                    # 3 equal groups of weeks by discount
    disc = pd.DataFrame({"discount_from_%": m["discount_rate"].groupby(t).min() * 100,
                         "discount_to_%": m["discount_rate"].groupby(t).max() * 100,
                         "weeks": t.value_counts().sort_index(),
                         "sales_vs_normal_%": (m["sales_index"].groupby(t).mean() - 1) * 100,
                         "without_nov_dec_%": (m.loc[~nov_dec, "sales_index"].groupby(t[~nov_dec]).mean() - 1) * 100})
    disc.index = ["small discount", "medium discount", "large discount"]
    fig, ax = plt.subplots(figsize=(10, 4))
    x = np.arange(3)
    for dx, col, color, name in [(-0.2, "sales_vs_normal_%", "#257de0", "all weeks"),
                                 (0.2, "without_nov_dec_%", "#bcd9f8", "without November and December")]:
        ax.bar(x + dx, disc[col], 0.38, color=color, label=name)
        for xi, v in zip(x + dx, disc[col]):
            ax.text(xi, max(v, 0) + 0.4, "0%" if abs(v) < 0.5 else f"{v:+.0f}%", ha="center", fontsize=10, color=INK)
    ax.axhline(0, color=INK2, linewidth=1)
    ax.set_xticks(x, [f"{n.capitalize()}\n({a:.0f}–{b:.0f}% off)" for n, a, b in
                      zip(disc.index, disc["discount_from_%"], disc["discount_to_%"])], fontsize=9.5)
    ax.set_yticks([0, 5, 10, 15, 20], ["normal\nweek", "+5%", "+10%", "+15%", "+20%"]); ax.set_ylim(-1, 21)
    ax.set_ylabel("sales compared\nwith a normal week")
    ax.set_title(f"Big discounts seem to add {disc['sales_vs_normal_%'].iloc[-1]:.0f}% to sales, but most of that is the November sale "
                 f"({disc['without_nov_dec_%'].iloc[-1]:+.0f}% without it)")
    ax.legend(fontsize=9, loc="upper left")
    save(fig, "09_discount")
    table(disc.round(1), "09_discount_groups",
          "Sales by discount level (3 groups of weeks)")
    print(f"Correlation of discount rate with sales index: {m['discount_rate'].corr(m['sales_index']):.2f}; "
          f"without Nov–Dec {m.loc[~nov_dec, 'discount_rate'].corr(m.loc[~nov_dec, 'sales_index']):.2f}")


def q10_holdout(m):
    heading("10. Are the last 12 weeks (the MAPE test) like the training weeks?")
    n = len(m)
    tr, ho = m.iloc[: n - HOLDOUT], m.iloc[n - HOLDOUT:]
    cmp_ = pd.DataFrame({"train_mean": tr[SPEND].mean() / CR, "holdout_mean": ho[SPEND].mean() / CR})
    cmp_["holdout_vs_train"] = (cmp_["holdout_mean"] / cmp_["train_mean"]).round(2)
    cmp_.index = [CHANNELS[c.replace("spend_", "")][0] for c in cmp_.index]
    table(cmp_.round(2), "10_holdout_vs_train", "Average weekly spend (₹ crore): training vs holdout weeks")
    print(f"Holdout: {ho['date'].min():%d %b %Y} – {ho['date'].max():%d %b %Y}; year-end weeks in holdout: "
          f"{int(ho['month_of_year'].isin([11, 12]).sum())}; sales ₹{ho['net_sales'].min()/CR:.1f}–"
          f"{ho['net_sales'].max()/CR:.1f} crore a week")
    fig, ax = plt.subplots(figsize=(10, 3.8))
    recent = m.iloc[-40:]
    start = ho["date"].min() - pd.Timedelta(days=3)
    ax.axvspan(start, ho["date"].max() + pd.Timedelta(days=3), color="#cce3fd", alpha=0.6, linewidth=0)
    ax.plot(recent["date"], recent["net_sales"] / CR, color="#257de0")
    peak = recent.loc[recent["net_sales"].idxmax()]
    ax.annotate(f"Black Friday\n₹{peak['net_sales']/CR:.0f} cr", (peak["date"], peak["net_sales"] / CR), xytext=(8, -2),
                textcoords="offset points", va="top", fontsize=9, color=INK)
    ax.text(start + pd.Timedelta(days=43), 104, "TEST: last 12 weeks\nthe model never saw these", ha="center", fontsize=9, fontweight="bold", color=INK)
    ax.text(recent["date"].min(), 104, f"LEARNING: the first {len(tr)} weeks\n(only the last {40 - HOLDOUT} are shown)", fontsize=9,
            fontweight="bold", color=INK)
    ax.text(start + pd.Timedelta(days=43), 48, f"normal weeks:\n₹{ho['net_sales'].min()/CR:.0f}–{ho['net_sales'].max()/CR:.0f} crore, no big sale",
            ha="center", fontsize=9, color=INK)
    ax.xaxis.set_major_locator(mdates.MonthLocator()); ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.set_ylim(0, 122); ax.set_ylabel("weekly sales, ₹ crore")
    ax.set_title("The model is tested on 12 normal weeks: a fair test for usual sales, but not for the November peak")
    save(fig, "10_holdout")


INSIGHTS = [   # numbered by importance for the use case and the model (docs/eda/eda_findings.md)
    ("01_agency_claims", "Agency-style claims add up to 72% of sales", "estimate all channels together"),
    ("02_season", "Black Friday ~2.7x, Cyber Week ~1.5x", "Black Friday, Cyber Week, November build-up flags"),
    ("03_carry_over", "How long each channel's effect lasts", "adstock priors per channel"),
    ("04_spend_quintiles", "Spend rises when demand is already high", "sale-week flags"),
    ("05_budget_split", "The budget changes slowly year to year", "current plan for the planner"),
    ("06_weekly_sales", "+18% a year growth", "trend input"),
    ("07_channel_correlation", "The channels can be separated", "all 8 channels kept; lift test for Facebook"),
    ("08_festivals", "No festival clearly lifts sales on its own", "Diwali kept as a control only"),
    ("09_discount", "Large discounts: +17%, but +3% without Nov–Dec", "discount rate input with sale-week flags"),
    ("10_holdout", "The MAPE test weeks have no sale peak", "explains the test result"),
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
