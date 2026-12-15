"""Editable draw.io version of the simple ER diagram (same tables as er_simple.py).

Run: python src/schema/er_drawio.py -> docs/schema/er_diagram_simple.drawio
Open in https://app.diagrams.net (File > Open from > Device), then save to Google Drive and share.
"""
from pathlib import Path
from xml.sax.saxutils import escape

ns = {"__file__": str(Path(__file__).resolve().parent / "er_simple.py")}
exec(open(ns["__file__"]).read().split("def esc")[0], ns)
T, RELS = ns["T"], ns["RELS"]
CODES = {"D": ("Direct (Conjura)", "#d4edda", "#1e6b34"), "E": ("Easy derivation", "#dbe7f5", "#24507f"),
         "J": ("Joined public data", "#f6e7c4", "#7a5410"), "D/S": ("Direct online / synthetic offline", "#e8f2d6", "#41621a"),
         "S": ("Synthetic (generated)", "#efdff5", "#6a2f80"),
         "J/S": ("Public data / synthetic for missing months", "#f3e9d2", "#6b5520")}
HEADC = {"#86b6d6": "#3d7fb0", "#6fbfaa": "#2a8f78", "#e0a17a": "#c46f3c", "#8a8f94": "#7d8287"}
OUT = Path(__file__).resolve().parents[2] / "docs" / "schema"

W = [70, 250, 80, 40]          # Key | Attribute | Type | Src
HEAD_H, COLH_H, ROW_H, FOOT_H = 32, 24, 24, 22
TW = sum(W)

LEFT = ["DIM_CHANNEL", "DIM_ZONE", "DIM_WEEK", "DIM_OUTLET"]
RIGHT = ["FACT_MEDIA", "FACT_WEEKLY_SALES", "FACT_PRICE_PROMOTION", "FACT_DISTRIBUTION", "FACT_COMPETITOR",
         "FACT_OUTLET_SALES", "DIM_FESTIVAL", "FACT_MACRO_MONTHLY", "WEEKLY_MODELLING_DATASET"]
W_MODEL = [70, 420, 80, 40]


def height(n):
    return HEAD_H + COLH_H + ROW_H * len(T[n][2]) + FOOT_H


POS, y = {}, 200
for n in RIGHT:
    POS[n] = (1000, y); y += height(n) + 50
y = 330
for n in LEFT:
    POS[n] = (40, y); y += height(n) + 160

cells, nid = [], [2]
row_id = {}  # (table, attribute) -> cell id
row_y = {}   # (table, attribute) -> absolute y of the row centre


def new_id():
    nid[0] += 1
    return f"c{nid[0]}"


def cell(value, style, x, y, w, h, parent="1", vertex=True):
    i = new_id()
    v = escape(value, {'"': "&quot;"})
    cells.append(f'<mxCell id="{i}" value="{v}" style="{style}" vertex="1" parent="{parent}">'
                 f'<mxGeometry x="{x}" y="{y}" width="{w}" height="{h}" as="geometry"/></mxCell>')
    return i


TXT = "html=1;whiteSpace=wrap;overflow=hidden;top=0;left=0;bottom=0;right=0;shape=partialRectangle;connectable=0;"
for name, (head, grain, cols) in T.items():
    widths = W_MODEL if name == "WEEKLY_MODELLING_DATASET" else W
    tw = sum(widths)
    x0, y0 = POS[name]
    h = HEAD_H + COLH_H + ROW_H * len(cols) + FOOT_H
    tid = cell(name, f"shape=table;startSize={HEAD_H};container=1;collapsible=0;childLayout=tableLayout;fixedRows=1;"
               f"rowLines=0;fontStyle=1;align=center;resizeLast=1;html=1;fillColor={HEADC[head]};fontColor=#ffffff;"
               f"strokeColor=#9aa3ab;fontSize=15;swimlaneFillColor=#ffffff;", x0, y0, tw, h)
    y = HEAD_H

    def row(values, styles, rh, fill, key=None):
        global y
        rid = cell("", f"shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;fillColor={fill};"
                   "collapsible=0;dropTarget=0;points=[[0,0.5],[1,0.5]];portConstraint=eastwest;top=0;left=0;"
                   "right=0;bottom=0;strokeColor=none;", 0, y, tw, rh, parent=tid)
        x = 0
        for v, st, w in zip(values, styles, widths):
            cell(v, TXT + st, x, 0, w, rh, parent=rid)
            x += w
        y += rh
        return rid

    hdr = "fillColor=#e9edf1;fontColor=#2b3036;fontStyle=1;fontSize=11;align=left;spacingLeft=4;"
    row(["Key", "Attribute", "Type", "Src"], [hdr] * 4, COLH_H, "#e9edf1")
    for i, (k, a, t, src, sens) in enumerate(cols):
        fill = "#ffffff" if i % 2 == 0 else "#f4f6f8"
        kc = "#c0601a" if k.startswith("PK") else "#2f6fa3"
        _, cbg, cfg = CODES[src]
        att = escape(a) + (' <font color="#d12b2b">■</font>' if sens else "")
        rid = row([k.replace(" ", ", "), att, t, src],
                  [f"fillColor=none;fontColor={kc};fontStyle=1;fontSize=11;align=left;spacingLeft=4;",
                   "fillColor=none;fontColor=#1d2125;fontSize=12;align=left;spacingLeft=4;",
                   "fillColor=none;fontColor=#5c646c;fontSize=11;align=left;spacingLeft=4;",
                   f"fillColor={cbg};fontColor={cfg};fontStyle=1;fontSize=12;align=center;"],
                  ROW_H, fill)
        row_id[(name, a)] = rid
        row_y[(name, a)] = y0 + y - ROW_H / 2
    foot = cell("", f"shape=tableRow;horizontal=0;startSize=0;swimlaneHead=0;swimlaneBody=0;fillColor=#eef5f3;"
                "collapsible=0;dropTarget=0;top=0;left=0;right=0;bottom=0;strokeColor=none;", 0, y, tw, FOOT_H, parent=tid)
    cell(f"Grain: {grain}", TXT + "fillColor=none;fontColor=#2a7a66;fontSize=10;align=left;spacingLeft=4;",
         0, 0, tw, FOOT_H, parent=foot)

# relationship lines, row to row (PK row of the parent -> FK row of the child)
KEY_OF = {"DIM_ZONE": "zone_id", "DIM_WEEK": "week_id", "DIM_CHANNEL": "channel_id", "DIM_OUTLET": "outlet_id"}
LANE = {"DIM_OUTLET": 530, "DIM_CHANNEL": 580, "DIM_ZONE": 680, "DIM_WEEK": 780, "via": 880}  # one vertical lane per dimension
COLOR = {"DIM_OUTLET": "#c0392b", "DIM_CHANNEL": "#9b59b6", "DIM_ZONE": "#2e86c1", "DIM_WEEK": "#28a06e", "via": "#d68910"}
for p, c, kind in RELS:
    if kind == "via":
        k = "month_start"
        style = "dashed=1;startArrow=ERzeroToMany;endArrow=ERmandOne;"
        lane, col = LANE["via"], COLOR["via"]
    else:
        k = KEY_OF[p]
        style = "startArrow=ERmandOne;endArrow=ERzeroToMany;"
        lane, col = LANE[p], COLOR[p]
    src_row, dst_row = row_id[(p, k)], row_id[(c, k)]
    y1, y2 = row_y[(p, k)], row_y[(c, k)]
    pts = f'<Array as="points"><mxPoint x="{lane}" y="{y1}"/><mxPoint x="{lane}" y="{y2}"/></Array>'
    i = new_id()
    cells.append(f'<mxCell id="{i}" style="edgeStyle=orthogonalEdgeStyle;html=1;rounded=0;orthogonalLoop=1;jettySize=auto;'
                 f'exitX=1;exitY=0.5;exitDx=0;exitDy=0;entryX=0;entryY=0.5;entryDx=0;entryDy=0;strokeColor={col};'
                 f'jumpStyle=arc;jumpSize=10;strokeWidth=2;endFill=0;startFill=0;{style}" edge="1" parent="1" source="{src_row}" target="{dst_row}">'
                 f'<mxGeometry relative="1" as="geometry">{pts}</mxGeometry></mxCell>')

# title, subtitle and legend
cell("AQUAVEIL | MMM ER DIAGRAM", "text;html=1;fontSize=30;fontStyle=1;fontColor=#2b5d86;align=left;verticalAlign=top;", 40, 20, 900, 40)
cell("Media Mix Modelling &amp; Spend Planner | 13 entities | Weekly modelling dataset and its sources (Objective 1) | Zone: India, money in INR",
     "text;html=1;fontSize=16;fontColor=#2b3036;align=left;", 40, 64, 1100, 26)
cell("Src: D = direct from Conjura | E = easy derivation | J = joined public data | S = synthetic (generated; real sales unchanged) | D/S = direct for online, synthetic for offline channels | J/S = public data, synthetic for missing months. "
     "<font color='#d12b2b'>■</font> = commercially sensitive. Grain: zone × week (macro: zone × month). "
     "Lags: 4 macro factors enter one month late; ad carry-over is estimated in the model.",
     "text;html=1;fontSize=12;fontColor=#5c646c;align=left;whiteSpace=wrap;", 40, 92, 1500, 36)
cell("Lines: <font color='#9b59b6'><b>purple</b></font> = DIM_CHANNEL | <font color='#2e86c1'><b>blue</b></font> = DIM_ZONE | "
     "<font color='#28a06e'><b>green</b></font> = DIM_WEEK | <font color='#c0392b'><b>red</b></font> = DIM_OUTLET | <font color='#d68910'><b>orange dashed</b></font> = month join (many weeks : 1 month). "
     "Crow's foot = many; bar = one; arc = lines cross, not joined.",
     "text;html=1;fontSize=12;fontColor=#5c646c;align=left;whiteSpace=wrap;", 40, 178, 1500, 24)
x = 40
for code, (lab, bg, fg) in CODES.items():
    cell(f"{code} — {lab}", f"rounded=0;html=1;fillColor={bg};fontColor={fg};strokeColor=#9aa3ab;fontSize=12;", x, 140, 300, 30)
    x += 315

xml = ('<mxfile host="app.diagrams.net"><diagram name="Aquaveil ER (simple)" id="aquaveil-er">'
       '<mxGraphModel dx="1600" dy="1200" grid="0" gridSize="10" guides="1" tooltips="1" connect="1" arrows="1" '
       'fold="1" page="0" pageScale="1" math="0" shadow="0" background="#ffffff"><root>'
       '<mxCell id="0"/><mxCell id="1" parent="0"/>' + "".join(cells) +
       '</root></mxGraphModel></diagram></mxfile>')
(OUT / "er_diagram_simple.drawio").write_text(xml, encoding="utf-8")
print("written", OUT / "er_diagram_simple.drawio", len(cells), "cells")
