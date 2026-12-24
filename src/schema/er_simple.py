"""Simple logical ER diagram that follows Objective 1 word for word.

Objective 1: "Document the weekly modelling dataset and its sources: sales by zone, media spend and
impressions, price and promotions, distribution, competitor activity, festival calendar and macro
factors. Cover granularity, relationships and lags, draw an ER diagram, and flag commercially
sensitive fields."

Run: python src/schema/er_simple.py -> docs/schema/er_diagram_simple.{dot,png,svg}
"""
import json
import re
import subprocess
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "docs" / "schema"

CODES = {
    "D": ("Direct (Conjura)", "#173d24", "#7fd18b"),
    "E": ("Easy derivation", "#1b2b40", "#8fb4e0"),
    "J": ("Joined public data", "#3d2f12", "#e3b04f"),
    "D/S": ("Direct online / synthetic offline", "#2a3320", "#b9d98a"),
    "J/S": ("Public data / synthetic for missing months", "#3a3020", "#e0c48a"),
    "S": ("Synthetic (generated)", "#3a2342", "#d09ae0"),
}
DIM, FACT, MODEL, GREY = "#86b6d6", "#6fbfaa", "#e0a17a", "#8a8f94"

# (name, header colour, grain, [(key, attribute, type, src, sensitive)])
T = {
    "DIM_ZONE": (DIM, "One row per sales zone", [
        ("PK", "zone_id", "INT", "E", 0), ("", "zone_name", "TEXT", "E", 0),
        ("", "country_code", "TEXT", "E", 0), ("", "currency_code", "TEXT", "E", 0)]),
    "DIM_WEEK": (DIM, "One row per week (Monday start)", [
        ("PK", "week_id", "INT", "E", 0), ("", "week_start_date", "DATE", "E", 0),
        ("", "month_start", "DATE", "E", 0), ("", "week_of_year", "INT", "E", 0),
        ("", "month_of_year", "INT", "E", 0), ("", "quarter", "INT", "E", 0)]),
    "DIM_CHANNEL": (DIM, "One row per media channel (online and offline)", [
        ("PK", "channel_id", "INT", "E", 0), ("", "channel_name", "TEXT", "D", 0),
        ("", "media_type", "TEXT", "E", 0), ("", "channel_group", "TEXT", "E", 0),
        ("", "model_group", "TEXT", "E", 0)]),
    "DIM_OUTLET": (DIM, "One row per outlet type (kirana, supermarket, quick-commerce)", [
        ("PK", "outlet_id", "INT", "E", 0), ("", "outlet_name", "TEXT", "E", 0),
        ("", "trade_type", "TEXT", "E", 0)]),
    "DIM_FESTIVAL": (DIM, "One row per festival per zone", [
        ("PK", "festival_id", "INT", "E", 0), ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("", "festival_name", "TEXT", "J", 0), ("", "festival_date", "DATE", "J", 0),
        ("", "festival_type", "TEXT", "E", 0)]),
    "FACT_WEEKLY_SALES": (FACT, "Zone × week (one row per zone_id + week_id)", [
        ("PK", "sales_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("", "orders", "INT", "D", 1), ("", "units", "INT", "D", 1),
        ("", "gross_sales", "DECIMAL", "D", 1), ("", "net_sales", "DECIMAL", "E", 1)]),
    "FACT_MEDIA": (FACT, "Zone × week × channel (one row per zone_id + week_id + channel_id)", [
        ("PK", "media_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("FK", "channel_id", "INT", "E", 0), ("", "spend", "DECIMAL", "D/S", 1),
        ("", "impressions", "INT", "D/S", 0)]),
    "FACT_PRICE_PROMOTION": (FACT, "Zone × week (one row per zone_id + week_id)", [
        ("PK", "price_promotion_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("", "list_price", "DECIMAL", "S", 1), ("", "gross_discount", "DECIMAL", "D", 1),
        ("", "avg_selling_price", "DECIMAL", "E", 1), ("", "avg_unit_value", "DECIMAL", "E", 1),
        ("", "discount_rate", "DECIMAL", "E", 1),
        ("", "promo_type", "TEXT", "S", 0)]),
    "FACT_DISTRIBUTION": (FACT, "Zone × week (one row per zone_id + week_id; synthetic)", [
        ("PK", "distribution_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("", "numeric_distribution_pct", "DECIMAL", "S", 1), ("", "weighted_distribution_pct", "DECIMAL", "S", 1),
        ("", "stockout_days", "INT", "S", 1)]),
    "FACT_COMPETITOR": (FACT, "Zone × week × competitor (one row per zone_id + week_id + competitor)", [
        ("PK", "competitor_activity_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("", "competitor_name", "TEXT", "S", 0), ("", "competitor_ad_spend", "DECIMAL", "S", 0),
        ("", "competitor_price", "DECIMAL", "S", 0), ("", "competitor_promotion", "BOOL", "S", 0)]),
    "FACT_OUTLET_SALES": (FACT, "Zone × week × outlet type (one row per zone_id + week_id + outlet_id)", [
        ("PK", "outlet_sales_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("FK", "outlet_id", "INT", "E", 0), ("", "sales_share", "DECIMAL", "S", 1),
        ("", "net_sales", "DECIMAL", "E", 1)]),
    "FACT_MACRO_MONTHLY": (FACT, "Zone (country) × month (one row per zone_id + month_start)", [
        ("PK", "macro_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("", "month_start", "DATE", "E", 0),
        ("", "cpi_index", "DECIMAL", "J", 0), ("", "unemployment_rate", "DECIMAL", "J", 0),
        ("", "consumer_confidence", "DECIMAL", "J", 0), ("", "retail_sales_index", "DECIMAL", "S", 0),
        ("", "interest_rate_3m", "DECIMAL", "J", 0), ("", "fuel_price", "DECIMAL", "J/S", 0),
        ("", "covid_stringency", "DECIMAL", "J", 0)]),
    "WEEKLY_MODELLING_DATASET": (MODEL, "Zone × week (view built from the tables above, not stored twice)", [
        ("PK", "model_row_id", "INT", "E", 0),
        ("FK", "zone_id", "INT", "E", 0), ("FK", "week_id", "INT", "E", 0),
        ("", "net_sales (target)", "DECIMAL", "E", 1), ("", "spend_<model_group>", "DECIMAL", "E", 1),
        ("", "impressions_<model_group>", "INT", "E", 0), ("", "avg_unit_value", "DECIMAL", "E", 1),
        ("", "discount_rate", "DECIMAL", "E", 1), ("", "distribution_pct", "DECIMAL", "S", 1),
        ("", "stockout_days", "INT", "S", 1),
        ("", "competitor_ad_spend", "DECIMAL", "S", 0),
        ("", "festival_flag", "INT", "E", 0),
        ("", "cpi, unemployment, confidence, retail_sales (lag 1 month)", "DECIMAL", "E", 0),
        ("", "interest_rate, fuel_price, covid_stringency (same month)", "DECIMAL", "E", 0),
        ("", "trend, seasonality", "DECIMAL", "E", 0)]),
}

# (parent, child, kind): "1N" solid one-to-many, "via" dashed shared-value join
RELS = [("DIM_ZONE", c, "1N") for c in ("FACT_WEEKLY_SALES", "FACT_MEDIA", "FACT_PRICE_PROMOTION",
                                         "FACT_DISTRIBUTION", "FACT_COMPETITOR", "FACT_OUTLET_SALES",
                                         "FACT_MACRO_MONTHLY", "DIM_FESTIVAL", "WEEKLY_MODELLING_DATASET")]
RELS += [("DIM_WEEK", c, "1N") for c in ("FACT_WEEKLY_SALES", "FACT_MEDIA", "FACT_PRICE_PROMOTION",
                                         "FACT_DISTRIBUTION", "FACT_COMPETITOR", "FACT_OUTLET_SALES",
                                         "DIM_FESTIVAL", "WEEKLY_MODELLING_DATASET")]
RELS += [("DIM_CHANNEL", "FACT_MEDIA", "1N"), ("DIM_OUTLET", "FACT_OUTLET_SALES", "1N"), ("DIM_WEEK", "FACT_MACRO_MONTHLY", "via")]


def esc(x):
    return x.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def label(name, head, grain, cols):
    out = ['<TABLE BORDER="1" COLOR="#3a3f44" CELLBORDER="0" CELLSPACING="0" CELLPADDING="5" BGCOLOR="#1b1e21">',
           f'<TR><TD COLSPAN="4" BGCOLOR="{head}"><FONT COLOR="#101214" POINT-SIZE="16"><B>{name}</B></FONT></TD></TR>',
           '<TR>' + ''.join(f'<TD BGCOLOR="#262a2e" ALIGN="LEFT"><FONT COLOR="#d7dadd" POINT-SIZE="11"><B>{h}</B></FONT></TD>'
                            for h in ("Key", "Attribute", "Type", "Src")) + '</TR>']
    for i, (k, a, t, src, sens) in enumerate(cols):
        bg = "#1b1e21" if i % 2 == 0 else "#202427"
        kc = "#e8a050" if k.startswith("PK") else "#7fb2d4"
        kcell = f'<FONT COLOR="{kc}" POINT-SIZE="11"><B>{k}</B></FONT>' if k else " "
        att = esc(a) + (' <FONT COLOR="#e05252">■</FONT>' if sens else "")
        _, cbg, cfg = CODES[src]
        out.append(f'<TR><TD BGCOLOR="{bg}" ALIGN="LEFT">{kcell}</TD>'
                   f'<TD BGCOLOR="{bg}" ALIGN="LEFT"><FONT COLOR="#e6e8ea" POINT-SIZE="12">{att}</FONT></TD>'
                   f'<TD BGCOLOR="{bg}" ALIGN="LEFT"><FONT COLOR="#b8bdc2" POINT-SIZE="11">{t}</FONT></TD>'
                   f'<TD BGCOLOR="{cbg}"><FONT COLOR="{cfg}" POINT-SIZE="12"><B>{src}</B></FONT></TD></TR>')
    out.append(f'<TR><TD COLSPAN="4" BGCOLOR="#1f2a28" ALIGN="LEFT"><FONT COLOR="#7fc7b2" POINT-SIZE="10">Grain: {esc(grain)}</FONT></TD></TR></TABLE>')
    return "".join(out)


def legend():
    cells = "".join(f'<TD BGCOLOR="{bg}" BORDER="1" COLOR="#3a3f44" CELLPADDING="8"><FONT COLOR="{fg}" POINT-SIZE="13">{c} — {lab}</FONT></TD><TD WIDTH="12"> </TD>'
                    for c, (lab, bg, fg) in CODES.items())
    return ('<TABLE BORDER="0" CELLSPACING="0" CELLPADDING="3">'
            '<TR><TD ALIGN="LEFT"><FONT COLOR="#9fc3e0" POINT-SIZE="32"><B>AQUAVEIL | MMM ER DIAGRAM</B></FONT></TD></TR>'
            '<TR><TD ALIGN="LEFT"><FONT COLOR="#d7dadd" POINT-SIZE="17">Media Mix Modelling &amp; Spend Planner | 13 entities | Weekly modelling dataset and its sources (Objective 1) | Zone: India, money in INR</FONT></TD></TR>'
            '<TR><TD ALIGN="LEFT"><FONT COLOR="#9aa0a6" POINT-SIZE="13">Src: D = direct from Conjura | E = easy derivation (keys, formulas) | J = joined public data | S = synthetic (generated; real sales unchanged) | D/S = direct for online, synthetic for offline channels | J/S = public data, synthetic for missing months. '
            '<FONT COLOR="#e05252">■</FONT> = commercially sensitive.</FONT></TD></TR>'
            '<TR><TD ALIGN="LEFT"><FONT COLOR="#9aa0a6" POINT-SIZE="13">Granularity: zone × week (macro: zone × month). Relationships: 1 zone : N weeks of facts; 1 zone : N festivals; 1 week : N festivals; 1 channel : N media rows; 1 outlet type : N outlet-sales rows. '
            'Lags: 4 macro factors enter one month late; ad carry-over is estimated in the model.</FONT></TD></TR>'
            f'<TR><TD ALIGN="LEFT"><TABLE BORDER="0" CELLSPACING="0"><TR>{cells}</TR></TABLE></TD></TR></TABLE>')


L = ['digraph ER {',
     f'  graph [rankdir=LR, splines=ortho, nodesep=0.5, ranksep=1.8, bgcolor="#121314", pad=0.5, labelloc=t, labeljust=l, label=<{legend()}>, fontname="Helvetica"];',
     '  node [shape=plain, fontname="Helvetica"];',
     '  edge [color="#8a9096", penwidth=1.4, arrowsize=1.0, dir=both];']
for n, (h, g, c) in T.items():
    L.append(f'  {n} [label=<{label(n, h, g, c)}>];')
L.append('  { rank=same; DIM_ZONE; DIM_WEEK; DIM_CHANNEL; DIM_OUTLET; }')
L.append('  { rank=same; FACT_WEEKLY_SALES; FACT_MEDIA; FACT_PRICE_PROMOTION; FACT_DISTRIBUTION; FACT_COMPETITOR; FACT_OUTLET_SALES; DIM_FESTIVAL; FACT_MACRO_MONTHLY; }')
for p, c, k in RELS:
    st = 'style=dashed, arrowtail=crowodot, arrowhead=teetee' if k == "via" else 'arrowtail=teetee, arrowhead=crowodot'
    L.append(f'  {p} -> {c} [{st}];')
L.append('}')
dot = OUT / "er_diagram_simple.dot"
dot.write_text("\n".join(L) + "\n", encoding="utf-8")


def drawn_backwards():
    """Lines whose two ends Graphviz swaps (a bug with straight lines and splines=ortho)."""
    g = json.loads(subprocess.run(["dot", "-Tjson", str(dot)], capture_output=True, check=True).stdout)
    box = {o["_gvid"]: o for o in g["objects"] if "pos" in o}

    def gap(node, points):
        x, y = map(float, node["pos"].split(","))
        w, h = float(node["width"]) * 36, float(node["height"]) * 36
        return min(max(abs(px - x) - w, 0) + max(abs(py - y) - h, 0) for px, py in points)

    out = set()
    for e in g["edges"]:
        head_end = [q for d in e["_hdraw_"] if "points" in d for q in d["points"]]
        if gap(box[e["head"]], head_end) > gap(box[e["tail"]], head_end):
            out.add((box[e["tail"]]["name"], box[e["head"]]["name"]))
    return out


# the picture is drawn from a copy in which the ends of these lines are swapped back
swap = drawn_backwards()
picture = []
for line in L:
    m = re.match(r"  (\w+) -> (\w+) \[", line)
    if m and m.groups() in swap:
        line = line.replace("arrowtail", "arrow_t").replace("arrowhead", "arrowtail").replace("arrow_t", "arrowhead")
    picture.append(line)
for fmt, extra in (("png", ["-Gdpi=110"]), ("svg", [])):
    subprocess.run(["dot", f"-T{fmt}", *extra, "-o", str(OUT / f"er_diagram_simple.{fmt}")],
                   input="\n".join(picture).encode("utf-8"), check=True)
print("written", dot)
