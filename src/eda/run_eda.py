"""Phase 4 EDA as a script: the same analysis as notebooks/01_eda.ipynb, without a notebook.

Answers the 15 EDA questions for the use case, saves the 13 charts to docs/eda/figures/, the tables to
docs/eda/tables/ and prints the key numbers. The written insights are in docs/eda/eda_findings.md.

Usage (after make dataset):  make eda   or   python src/eda/run_eda.py
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")   # save charts to files, no window
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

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
                     "axes.grid": True, "axes.grid.axis": "y", "grid.color": GRID, "grid.linewidth": 0.8,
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
DIVERGING = LinearSegmentedColormap.from_list("bwr_soft", ["#257de0", "#efefef", "#ec4647"])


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


def heatmap(data, name, title):
    fig, ax = plt.subplots(figsize=(6.4, 5))
    im = ax.imshow(data.values, cmap=DIVERGING, vmin=-1, vmax=1)
    ax.set_xticks(range(len(data)), data.columns, rotation=45, ha="right", fontsize=8)
    ax.set_yticks(range(len(data)), data.index, fontsize=8); ax.grid(False)
    for i in range(len(data)):
        for j in range(len(data)):
            ax.text(j, i, f"{data.values[i, j]:.2f}", ha="center", va="center", fontsize=7, color=INK)
    fig.colorbar(im, ax=ax, shrink=0.8)
    ax.set_title(title)
    save(fig, name)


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
    outlets = pd.read_csv(TABLES / "fact_outlet_sales.csv").merge(pd.read_csv(TABLES / "dim_outlet.csv"), on="outlet_id")
    return m, festivals, price, outlets


def shares(frame):
    s = frame[SPEND].sum()
    return s / s.sum() * 100


def q1_size_and_growth(m):
    heading("1. How big is the business, and how fast is it growing?")
    sales = m["net_sales"]
    yr = m.groupby("year").agg(weeks=("week_id", "size"), net_sales=("net_sales", "sum"))
    yr["ad_spend"] = m.groupby("year")[SPEND].sum().sum(axis=1)
    yr["online_spend"] = m.groupby("year")[[f"spend_{c}" for c in ONLINE]].sum().sum(axis=1)
    yr["avg_week_sales_cr"] = (yr["net_sales"] / yr["weeks"] / CR).round(1)
    yr["ad_to_sales_%"] = (yr["ad_spend"] / yr["net_sales"] * 100).round(1)
    for c in ["net_sales", "ad_spend", "online_spend"]:
        yr[c] = (yr[c] / CR).round(1)
    table(yr.rename(columns={"net_sales": "net_sales_cr", "ad_spend": "ad_spend_cr", "online_spend": "online_spend_cr"}),
          "01_yearly_sales_and_spend", "Sales and ad spend by year (₹ crore)")
    fig, ax = plt.subplots(figsize=(10, 3.4))
    ax.plot(m["date"], sales / CR, color="#257de0")
    for _, r in m.nlargest(4, "net_sales").iterrows():
        ax.annotate(f"{r['date']:%d %b %Y}\n₹{r['net_sales']/CR:.0f} cr", (r["date"], r["net_sales"] / CR),
                    xytext=(8, -4), textcoords="offset points", fontsize=8, color=INK2)
    ax.set_title("Weekly net sales (₹ crore): steady growth with a big late-November peak every year")
    ax.set_ylabel("₹ crore")
    save(fig, "01_weekly_sales")


def q2_budget_split(m):
    heading("2. How is the budget split today, and does it copy last year?")
    n = len(m)
    split = pd.DataFrame({str(y): shares(m[m["year"] == y]) for y in [2021, 2022, 2023]})
    split["2024 (Jan–May)"] = shares(m[m["year"] == 2024])   # data ends in May 2024
    split.index = [CHANNELS[c.replace("spend_", "")][0] for c in split.index]
    table(split.round(1), "02_budget_split", "Share of ad spend by channel (%)")
    last52 = m.iloc[-52:][SPEND].sum()   # current plan for the planner: the last full year of weeks
    print(f"Last 52 weeks: total ₹{last52.sum()/CR:.1f} crore, online ₹{last52[[f'spend_{c}' for c in ONLINE]].sum()/CR:.1f} "
          f"crore; average over all weeks: ₹{m[SPEND].sum().sum()/CR/(n/52.18):.1f} crore a year")
    fig, ax = plt.subplots(figsize=(10, 2.8))
    left = np.zeros(split.shape[1])
    for (label, row), c in zip(split.iterrows(), CHANNELS):
        ax.barh(split.columns, row.values, left=left, color=CHANNELS[c][1], edgecolor="white", linewidth=1.5, label=label)
        for i, v in enumerate(row.values):
            if v >= 6:
                ax.text(left[i] + v / 2, i, f"{v:.0f}%", ha="center", va="center", color="white", fontsize=8,
                        fontweight="bold")
        left += row.values
    ax.invert_yaxis(); ax.set_xlim(0, 100); ax.grid(False); ax.set_xlabel("% of ad spend")
    ax.set_title("Budget split by year: the mix changes slowly (Shopping + PMax about half every year)")
    ax.legend(ncol=4, fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.42))
    save(fig, "02_budget_split")


def q3_agency_claims(m):
    heading("3. Why do agency ROI claims add up to more than the real effect?")
    sales = m["net_sales"]
    claims = {}
    for c in CHANNELS:
        s = m[f"spend_{c}"]
        high = s > 0 if (s > 0).mean() < 0.5 else s > s.median()     # on/off channels: on-weeks are "high"
        claims[c] = (sales[high].mean() - sales[~high].mean()) * high.sum()
    claims = pd.Series(claims) / sales.sum() * 100
    tab = pd.DataFrame({"share_of_spend_%": shares(m).values, "claimed_share_of_sales_%": claims.values},
                       index=[CHANNELS[c][0] for c in CHANNELS]).round(1)
    table(tab, "03_agency_claims", "High-spend vs low-spend weeks: what each channel would claim")
    print(f"Together the channels claim {claims.sum():.0f}% of all sales — as if only {100-claims.sum():.0f}% would "
          "happen without ads.")
    fig, ax = plt.subplots(figsize=(10, 3.2))
    x = np.arange(len(tab))
    ax.bar(x - 0.2, tab["share_of_spend_%"], 0.38, color="#9dc8f7", label="share of ad spend")
    ax.bar(x + 0.2, tab["claimed_share_of_sales_%"], 0.38, color="#257de0", label="claimed share of all sales")
    ax.set_xticks(x, [lbl.replace(" (", "\n(") for lbl in tab.index], fontsize=8)
    ax.axhline(0, color=INK2, linewidth=0.8); ax.set_ylabel("%")
    ax.set_title(f"Each channel claims the same seasonal lift: claims add up to {claims.sum():.0f}% of all sales")
    ax.legend(fontsize=8)
    save(fig, "03_agency_claims")


def q4_measurable(m):
    heading("4. Which channels can the model actually measure?")
    meas = pd.DataFrame({
        "share_of_spend_%": shares(m).values,
        "weekly_variation_CV": (m[SPEND].std() / m[SPEND].mean()).values,
        "zero_weeks_%": ((m[SPEND] == 0).mean() * 100).values,
        "data": [CHANNELS[c][2] for c in CHANNELS]}, index=[CHANNELS[c][0] for c in CHANNELS]).round(2)
    meas["measurable"] = np.where(meas["data"] == "synthetic", "synthetic (assumption)",
                                  np.where(meas["share_of_spend_%"] < 2, "small: wide uncertainty", "yes"))
    table(meas, "04_measurable_channels", "Can each channel be measured?")


def q5_spend_vs_sales(m):
    heading("5. Does more spend mean more sales, or does spend just follow demand?")
    sales = m["net_sales"]
    nov_dec = m["month_of_year"].isin([11, 12])
    fig, ax = plt.subplots(figsize=(10, 3.8))
    x = np.arange(1, 6)
    ax.axvspan(4.5, 5.5, color="#cce3fd", alpha=0.6, linewidth=0)
    rows = {}
    for c in ONLINE:
        q = pd.qcut(m[f"spend_{c}"], 5, labels=False, duplicates="drop")
        vals = sales.groupby(q).mean() / CR
        top = q == q.max()
        rows[CHANNELS[c][0]] = vals.round(1).to_list() + [f"{int((top & nov_dec).sum())} of {int(top.sum())}"]
        ax.plot(x[:len(vals)], vals.values, color=CHANNELS[c][1], marker="o", markersize=6,
                label=f"{CHANNELS[c][0]}: {int((top & nov_dec).sum())} of {int(top.sum())} top weeks in Nov–Dec")
    lo, hi = ax.get_ylim()
    ax.text(5, lo + (hi - lo) * 0.05, "top-spend weeks:\nup to half in Nov–Dec", ha="center", va="bottom", fontsize=8, color=INK2)
    ax.set_xticks(x, ["1\nlowest 20%", "2", "3", "4", "5\nhighest 20%"])
    ax.set_xlim(0.6, 5.5)
    ax.set_xlabel("weeks grouped by that channel's spend (about 36 weeks per group)")
    ax.set_ylabel("average weekly sales, ₹ crore")
    ax.legend(fontsize=7.5, loc="upper left", title="Channel (Nov–Dec are 17% of all weeks)", title_fontsize=8)
    ax.set_title("More spend, more sales? Sales rise slowly, then jump in the top-spend weeks, up to half of which are sale weeks")
    spend_groups = pd.DataFrame(rows, index=[f"group {i}" for i in range(1, 6)] + ["top weeks in Nov–Dec"]).T
    save(fig, "05_spend_quintiles")
    table(spend_groups, "05_sales_by_spend_quintile",
          "Average weekly sales (₹ crore) by spend group (group 5 = top 20% of spend weeks)")


def q6_spend_timing(m):
    heading("6. When is the money spent compared with when sales happen?")
    full = m[m["year"].between(2021, 2023)]
    online = [f"spend_{c}" for c in ONLINE]
    by_month = pd.DataFrame({
        "sales_%": full.groupby("month_of_year")["net_sales"].sum() / full["net_sales"].sum() * 100,
        "online_spend_%": full.groupby("month_of_year")[online].sum().sum(axis=1) / full[online].sum().sum() * 100})
    fig, ax = plt.subplots(figsize=(10, 3))
    x = np.arange(1, 13)
    ax.bar(x - 0.2, by_month["sales_%"], 0.38, color="#257de0", label="share of yearly sales")
    ax.bar(x + 0.2, by_month["online_spend_%"], 0.38, color="#f47230", label="share of yearly online spend")
    ax.set_xticks(x, ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"])
    ax.set_ylabel("% of the year"); ax.legend(fontsize=8)
    ax.set_title("Spend follows demand: November has 17% of sales and 15% of spend (2021–2023)")
    save(fig, "06_spend_timing")
    table(by_month.round(1), "06_spend_timing_by_month", "Share of yearly sales and online spend by month (2021–2023)")


def q7_carry_over(m):
    heading("7. How long does an ad keep working (carry-over)?")
    lags = range(0, 7)
    lag_corr = pd.DataFrame({CHANNELS[c][0]: [m["sales_index"].corr(rel(m[f"spend_{c}"]).shift(L)) for L in lags]
                             for c in ONLINE}, index=list(lags))
    lag_corr.index.name = "weeks_since_spend"
    fig, ax = plt.subplots(figsize=(10, 3.2))
    for c in ONLINE:
        lbl = CHANNELS[c][0]
        ax.plot(lag_corr.index, lag_corr[lbl], color=CHANNELS[c][1], marker="o", markersize=5, label=lbl)
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_xlabel("weeks since the spend"); ax.set_ylabel("correlation with sales")
    ax.set_title("Most of the effect is in the same week; Facebook and Instagram last 1–2 weeks longer")
    ax.legend(fontsize=8, ncol=3)
    save(fig, "07_carry_over")
    table(lag_corr.round(2), "07_carry_over", "Correlation of sales with spend 0–6 weeks earlier")


def q8_channel_correlation(m):
    heading("8. Do channels move together so much that they cannot be separated?")
    corr = m[SPEND].corr()
    corr.index = corr.columns = [CHANNELS[c.replace("spend_", "")][0].split(" (")[0] for c in SPEND]
    heatmap(corr, "08_channel_correlation", "Correlation between channel spends")
    v = vif(m[SPEND]).rename("VIF").round(1).to_frame()
    v.index = corr.index
    table(v, "08_channel_vif", "Variance inflation factor (VIF) of channel spends (below 5 = can be separated)")


def q9_season(m):
    heading("9. How strong is the year-end season?")
    sales = m["net_sales"]
    prof = m.groupby("week_of_year")["sales_index"].mean()
    fig, ax = plt.subplots(figsize=(10, 3))
    ax.plot(prof.index, prof.values, color="#257de0")
    ax.axhline(1, color=INK2, linewidth=0.8)
    ax.axvspan(46.5, 52.5, color="#cce3fd", alpha=0.6, linewidth=0)
    ax.text(49, prof.max() * 0.85, "late Nov – Dec", fontsize=8, color=INK2)
    ax.set_xlabel("week of the year"); ax.set_ylabel("sales ÷ 13-week median")
    ax.set_title("Sales by week of the year: one sharp peak in week 47–48 (Black Friday / Cyber Week)")
    save(fig, "09_season")
    nd = m["month_of_year"].isin([11, 12])
    print(f"Nov–Dec: {nd.mean()*100:.0f}% of weeks, {sales[nd].sum()/sales.sum()*100:.0f}% of sales")
    top = m.nlargest(8, "sales_index")[["date", "net_sales", "sales_index"]]
    top["net_sales"] = (top["net_sales"] / CR).round(1)
    table(top.round(2).set_index("date"), "09_top_weeks", "Weeks furthest above their neighbourhood")


def q10_festivals(m, festivals):
    heading("10. Which Indian festivals actually move sales?")
    f = festivals.merge(m[["week_id", "sales_index"]], on="week_id")
    fest = f.groupby("festival_name")["sales_index"].agg(["mean", "count"])
    fest["uplift_%"] = (fest["mean"] - 1) * 100
    fest = fest.sort_values("uplift_%")
    fig, ax = plt.subplots(figsize=(8, 5))
    colors = ["#ec4647" if v < 0 else "#257de0" for v in fest["uplift_%"]]
    ax.barh(fest.index, fest["uplift_%"], color=colors, height=0.65)
    for i, (v, k) in enumerate(zip(fest["uplift_%"], fest["count"])):
        ax.text(v + (1 if v >= 0 else -1), i, f"{v:+.0f}% (n={k})", va="center", ha="left" if v >= 0 else "right",
                fontsize=7, color=INK2)
    ax.axvline(0, color=INK2, linewidth=0.8); ax.grid(axis="x", color=GRID); ax.grid(axis="y", visible=False)
    ax.set_xlim(-32, 55)
    ax.set_xlabel("sales vs a normal week, %"); ax.tick_params(axis="y", labelsize=8)
    ax.set_title("Festival weeks: only a few move sales")
    save(fig, "10_festivals")
    table(fest[["uplift_%", "count"]].sort_values("uplift_%", ascending=False).round(1), "10_festival_uplift",
          "Sales in festival weeks vs a normal week (%)")
    gn = f[f["festival_name"] == "Guru Nanak's Birthday"].merge(m[["week_id", "date", "week_of_year"]], on="week_id")
    print("Guru Nanak's Birthday weeks:", "; ".join(f"{d:%d %b %Y} (week {w}, index {r:.2f})"
                                                     for d, w, r in zip(gn["date"], gn["week_of_year"], gn["sales_index"])))


def q11_price_promotions(m, price):
    heading("11. Do price and promotions move sales?")
    pp = price.merge(m[["week_id", "date", "sales_index", "month_of_year"]], on="week_id")
    promo = pp.groupby("promo_type").agg(weeks=("week_id", "size"), sales_vs_normal=("sales_index", "mean"),
                                         november_weeks=("month_of_year", lambda s: int((s == 11).sum())))
    promo["uplift_%"] = ((promo["sales_vs_normal"] - 1) * 100).round(1)
    table(promo.drop(columns="sales_vs_normal"), "11_promotion_types", "Sales in promotion weeks vs a normal week")
    q = pd.qcut(m["discount_rate"], 5, labels=False)          # 5 equal groups of weeks, lightest to deepest discount
    disc = pd.DataFrame({"discount_from_%": m["discount_rate"].groupby(q).min() * 100,
                         "discount_to_%": m["discount_rate"].groupby(q).max() * 100,
                         "weeks": q.value_counts().sort_index(),
                         "sales_vs_normal_%": (m["sales_index"].groupby(q).mean() - 1) * 100})
    disc.index = [f"group {g + 1}" for g in disc.index]
    r = m["discount_rate"].corr(m["sales_index"])
    label = lambda v: "0%" if abs(v) < 0.5 else f"{v:+.0f}%"
    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(12, 3.6), gridspec_kw={"width_ratios": [1.15, 1]})
    # left: discount (price)
    x = np.arange(1, 6)
    ax.plot(x, disc["sales_vs_normal_%"], color="#257de0", marker="o", markersize=8)
    for xi, v in zip(x, disc["sales_vs_normal_%"]):
        ax.annotate(label(v), (xi, v), xytext=(0, 9), textcoords="offset points", ha="center", fontsize=9, color=INK)
    ax.axhline(0, color=INK2, linewidth=0.8)
    ax.set_xticks(x, [f"{a:.1f}–{b:.1f}%" for a, b in zip(disc["discount_from_%"], disc["discount_to_%"])], fontsize=8)
    ax.set_ylim(disc["sales_vs_normal_%"].min() - 4, disc["sales_vs_normal_%"].max() + 7)
    ax.set_xlabel("discount on the price (5 groups of about 36 weeks, lightest → deepest)")
    ax.set_ylabel("sales vs a normal week, %")
    ax.set_title(f"Price: deeper discounts, more sales ({label(disc['sales_vs_normal_%'].iloc[-1])} in the deepest group)",
                 fontsize=10)
    # right: promotion type
    pp = price.merge(m[["week_id", "sales_index", "month_of_year"]], on="week_id")
    pr = pp.groupby("promo_type").agg(weeks=("week_id", "size"), uplift=("sales_index", "mean"),
                                      nov=("month_of_year", lambda s: int((s == 11).sum())))
    pr["uplift"] = (pr["uplift"] - 1) * 100
    names = {"none": "No promotion", "percent_off": "Percent off", "bundle": "Bundle (buy 2 get 1)",
             "free_shipping": "Free shipping", "seasonal_sale": "Seasonal sale"}
    pr = pr.loc[["none", "percent_off", "bundle", "free_shipping", "seasonal_sale"]]
    y = np.arange(len(pr))[::-1]
    colors = ["#c4c4c4" if k == "none" else ("#ec4647" if v < 0 else "#257de0") for k, v in zip(pr.index, pr["uplift"])]
    ax2.barh(y, pr["uplift"], color=colors, height=0.6)
    for yi, (k, row) in zip(y, pr.iterrows()):
        note = " – all in November sale weeks" if row["nov"] == row["weeks"] else ""
        ax2.text(max(row["uplift"], 0) + 1.5, yi, f"{label(row['uplift'])} ({int(row['weeks'])} weeks){note}",
                 va="center", fontsize=8, color=INK)
    ax2.axvline(0, color=INK2, linewidth=0.8)
    ax2.set_yticks(y, [names[k] for k in pr.index], fontsize=9)
    ax2.set_xlim(min(pr["uplift"].min(), 0) - 5, pr["uplift"].max() * 1.9)
    ax2.grid(axis="x", color=GRID); ax2.grid(axis="y", visible=False); ax2.set_axisbelow(True)
    ax2.set_xlabel("sales vs a normal week, %")
    ax2.set_title("Promotions: only the seasonal sale stands out (all in November)", fontsize=10)
    fig.suptitle(f"Do price and promotions move sales? Yes: deep discounts lift sales (r = {r:.2f}); offers matter only in the sale season",
                 fontsize=11, fontweight="bold")
    table(disc.round(1), "11_discount_groups", "Sales by discount level (5 groups of weeks)")
    print(f"Correlation of discount rate with sales index: {r:.2f}")
    save(fig, "11_discount")


def q12_other_factors(m):
    heading("12. Do distribution, stock-outs and competitors matter?")
    other = pd.DataFrame({
        "correlation_with_sales_index": [m["distribution_pct"].corr(m["sales_index"]),
                                         m["stockout_days"].corr(m["sales_index"]),
                                         rel(m["competitor_ad_spend"]).corr(m["sales_index"])],
        "data": ["synthetic", "synthetic", "synthetic"]},
        index=["weighted distribution %", "stock-out days", "competitor ad spend"]).round(2)
    other.loc["stock-out days", "note"] = (f"{(m['stockout_days'] > 0).sum()} stock-out weeks; sales index "
                                          f"{m.loc[m['stockout_days'] > 0, 'sales_index'].mean():.2f} vs "
                                          f"{m.loc[m['stockout_days'] == 0, 'sales_index'].mean():.2f}")
    table(other, "12_other_factors", "Distribution, stock-outs and competitors vs sales")


def q13_macro(m):
    heading("13. Which macro factors can the model use?")
    n = len(m)
    macro = ["cpi", "unemployment", "confidence", "interest_rate", "retail_sales", "fuel_price", "covid_stringency"]
    heatmap(m[macro + ["trend"]].corr(), "13_macro", "Macro factors move with the trend")
    table(vif(m[macro + ["trend"]]).rename("VIF").round(1).to_frame(), "13_macro_vif", "VIF of macro factors and trend")
    tr = m.iloc[: n - HOLDOUT]
    print("COVID stringency is 0 from", m.loc[m["covid_stringency"] == 0, "date"].min().strftime("%d %b %Y"),
          "| holdout confidence above the training maximum in",
          int((m.iloc[n - HOLDOUT:]["confidence"] > tr["confidence"].max()).sum()), "of 12 weeks")


def q14_outlets(m, outlets):
    heading("14. How is the outlet mix changing?")
    o = outlets.merge(m[["week_id", "date"]], on="week_id").pivot_table(index="date", columns="outlet_name",
                                                                       values="sales_share") * 100
    o = o[["KIRANA", "SUPERMARKET", "QUICK_COMMERCE"]]
    fig, ax = plt.subplots(figsize=(10, 3))
    ax.stackplot(o.index, o.T.values, colors=["#257de0", "#f47230", "#00b894"],
                 labels=["Kirana", "Supermarket", "Quick-commerce"], edgecolor="white", linewidth=0.3)
    ax.set_ylim(0, 100); ax.set_ylabel("% of net sales")
    ax.legend(fontsize=8, loc="upper center", bbox_to_anchor=(0.5, -0.12), ncol=3)
    ax.set_title("Outlet mix: quick-commerce grows from 1% to 5% (synthetic split)")
    save(fig, "14_outlets")
    table(outlets.merge(m[["week_id", "year"]], on="week_id").pivot_table(index="year", columns="outlet_name",
                                                                          values="sales_share").mul(100).round(1),
          "14_outlet_mix", "Share of net sales by outlet type (%)")


def q15_holdout(m):
    heading("15. Are the last 12 weeks (the MAPE test) like the training weeks?")
    n = len(m)
    tr, ho = m.iloc[: n - HOLDOUT], m.iloc[n - HOLDOUT:]
    cmp_ = pd.DataFrame({"train_mean": tr[SPEND].mean() / CR, "holdout_mean": ho[SPEND].mean() / CR})
    cmp_["holdout_vs_train"] = (cmp_["holdout_mean"] / cmp_["train_mean"]).round(2)
    cmp_.index = [CHANNELS[c.replace("spend_", "")][0] for c in cmp_.index]
    table(cmp_.round(2), "15_holdout_vs_train", "Average weekly spend (₹ crore): training vs holdout weeks")
    print(f"Holdout: {ho['date'].min():%d %b %Y} – {ho['date'].max():%d %b %Y}; year-end weeks in holdout: "
          f"{int(ho['month_of_year'].isin([11, 12]).sum())}; sales ₹{ho['net_sales'].min()/CR:.1f}–"
          f"{ho['net_sales'].max()/CR:.1f} crore a week")
    fig, ax = plt.subplots(figsize=(10, 3))
    recent = m.iloc[-40:]
    ax.plot(recent["date"], recent["net_sales"] / CR, color="#257de0")
    ax.axvspan(ho["date"].min(), ho["date"].max(), color="#cce3fd", alpha=0.6, linewidth=0)
    ax.axvline(pd.Timestamp("2024-03-04"), color=INK2, linewidth=1, linestyle="--")
    ax.text(pd.Timestamp("2024-03-06"), recent["net_sales"].max() / CR * 0.72, "brand 200b4005 stops", fontsize=8, color=INK2)
    ax.text(ho["date"].min(), recent["net_sales"].max() / CR * 0.98, " holdout (last 12 weeks)", fontsize=8, color=INK2)
    ax.set_ylabel("₹ crore"); ax.set_title("Last 40 weeks: the MAPE test period has no sale peak but includes a brand stopping")
    save(fig, "15_holdout")


MAIN_CHARTS = [   # ranked by importance for the use case and the model (docs/eda/eda_findings.md)
    ("03_agency_claims", "Agency-style claims add up to 84% of sales", "estimate all channels together"),
    ("09_season", "Black Friday ~2.8x, Cyber Week ~1.8x", "Black Friday, Cyber Week, November build-up flags"),
    ("07_carry_over", "How long each channel's effect lasts", "adstock priors per channel"),
    ("05_spend_quintiles", "Spend rises when demand is already high", "sale-week flags"),
    ("02_budget_split", "The budget copies last year", "current plan for the planner"),
    ("01_weekly_sales", "+18% a year growth", "trend input"),
    ("08_channel_correlation", "Can the channels be separated?", "all 8 channels kept; lift test for Facebook"),
    ("13_macro", "Macro factors move with the trend", "macro factors dropped"),
    ("10_festivals", "Only Diwali has its own effect", "Diwali flag"),
    ("11_discount", "Deeper discounts, higher sales", "discount rate input"),
    ("15_holdout", "The MAPE test weeks have no sale peak", "explains the test result"),
]


def main_charts():
    heading("Main charts for the use case and the model (ranked)")
    for rank, (name, finding, model_use) in enumerate(MAIN_CHARTS, 1):
        print(f"{rank:>2}. {name + '.png':<28} {finding:<45} -> {model_use}")
    print("Background only (no model input): 06_spend_timing.png, 14_outlets.png")


def main() -> None:
    m, festivals, price, outlets = load()
    print(f"aquaveil_india: {len(m)} weeks × {m.shape[1]} columns, {m['date'].min():%d %b %Y} – {m['date'].max():%d %b %Y}")
    q1_size_and_growth(m)
    q2_budget_split(m)
    q3_agency_claims(m)
    q4_measurable(m)
    q5_spend_vs_sales(m)
    q6_spend_timing(m)
    q7_carry_over(m)
    q8_channel_correlation(m)
    q9_season(m)
    q10_festivals(m, festivals)
    q11_price_promotions(m, price)
    q12_other_factors(m)
    q13_macro(m)
    q14_outlets(m, outlets)
    q15_holdout(m)
    main_charts()
    heading("Done")
    print("13 charts in docs/eda/figures/, tables in docs/eda/tables/; insights and decisions: docs/eda/eda_findings.md")


if __name__ == "__main__":
    main()
