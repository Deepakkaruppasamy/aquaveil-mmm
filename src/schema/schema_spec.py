"""Single source of truth for the Aquaveil MMM schema.

Generates: schema.sql, data_dictionary.csv, er_diagram.mmd, er_diagram.dot
Run from repo root: python src/schema/schema_spec.py  (then `make er` to render the diagram)
"""
import csv
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "docs" / "schema" / "earlier"

# Sensitivity classes
C, I, P = "Confidential", "Internal", "Public"

# Source ids (rows of dim_source)
SOURCES = [
    ("CONJURA", "Conjura Multi-Region MMM Dataset (Figshare 25314841, v3)",
     "https://figshare.com/articles/dataset/Multi-Region_Marketing_Mix_Modeling_MMM_Dataset_for_Several_eCommerce_Brands/25314841",
     "CC BY 4.0", "Daily", "One-off download (data to 2 Jun 2024)"),
    ("NAGER", "Nager.Date public holidays API", "https://date.nager.at",
     "Free API (MIT-licensed project)", "Daily (event date)", "Yearly"),
    ("OECD", "OECD Data Explorer - Main Economic Indicators (CPI, unemployment, consumer confidence, retail trade, interest rates)",
     "https://data-explorer.oecd.org", "OECD terms (free open data)", "Monthly", "Monthly"),
    ("OXCGRT", "Oxford COVID-19 Government Response Tracker - Stringency Index",
     "https://github.com/OxCGRT/covid-policy-dataset", "CC BY 4.0", "Daily (1 Jan 2020 - 31 Dec 2022)", "Static"),
    ("FUEL", "National retail fuel prices (US EIA gasoline prices; UK weekly road fuel prices)",
     "https://www.eia.gov/petroleum/gasdiesel/ ; https://www.gov.uk/government/statistics/weekly-road-fuel-prices",
     "US public domain; UK Open Government Licence", "Weekly", "Weekly"),
    ("GTRENDS", "Google Trends", "https://trends.google.com",
     "Google terms of service", "Weekly", "Weekly"),
    ("ECB", "ECB euro foreign exchange reference rates",
     "https://www.ecb.europa.eu/stats/policy_and_exchange_rates/euro_reference_exchange_rates/html/index.en.html",
     "Free with attribution", "Daily", "Once per model run (fixed rate)"),
    ("GORDON2019", "Gordon et al. (2019), Marketing Science - Facebook field experiments",
     "https://doi.org/10.1287/mksc.2018.1135", "Journal article", "Study summary", "Static"),
    ("SHAPIRO2021", "Shapiro, Hitsch & Tuchman (2021), Econometrica - TV advertising, 288 brands",
     "https://doi.org/10.3982/ECTA17674", "Journal article", "Study summary", "Static"),
    ("DERIVED", "Derived inside the pipeline", "", "n/a", "Weekly", "Each run"),
]

# column: (name, type, key, description, source / derivation, sensitivity, unit)
T = {}

T["dim_week"] = dict(group="Dimension", grain="One row per ISO week (Monday start)", source="DERIVED", cols=[
    ("week_id", "INTEGER", "PK", "Week key, YYYYWW; ISO year = week_id // 100, ISO week = week_id % 100", "Derived from DATE_DAY", P, ""),
    ("week_start_date", "DATE", "", "Monday of the week; week end = start + 6 days", "Derived", P, "date"),
    ("month_start", "DATE", "", "First day of the month containing week_start_date; joins monthly macro data", "Derived", P, "date"),
])

T["dim_zone"] = dict(group="Dimension", grain="One row per sales zone (territory)", source="CONJURA", cols=[
    ("zone_id", "INTEGER", "PK", "Zone key", "Surrogate", I, ""),
    ("source_territory_name", "TEXT", "", "Territory as named in source, e.g. UK, US, All Territories", "TERRITORY_NAME", I, ""),
    ("country_code", "TEXT", "", "ISO 3166 alpha-2 code; NULL for All Territories. Joins holidays and CPI", "Mapped from TERRITORY_NAME", P, ""),
    ("currency_code", "TEXT", "", "Currency of money fields for this zone", "CURRENCY_CODE", I, "ISO 4217"),
    ("zone_type", "TEXT", "", "'country' or 'brand_total'. Never mix the two in one model", "Derived", I, ""),
])

T["dim_brand"] = dict(group="Dimension", grain="One row per brand (organisation)", source="CONJURA", cols=[
    ("brand_id", "INTEGER", "PK", "Brand key", "Surrogate", I, ""),
    ("source_org_id", "TEXT", "", "Anonymised organisation id from source", "ORGANISATION_ID", I, ""),
    ("vertical", "TEXT", "", "Industry vertical", "ORGANISATION_VERTICAL", I, ""),
    ("subvertical", "TEXT", "", "Industry sub-vertical", "ORGANISATION_SUBVERTICAL", I, ""),
    ("primary_country_code", "TEXT", "", "Home market", "ORGANISATION_PRIMARY_TERRITORY_NAME", I, ""),
])

T["dim_channel"] = dict(group="Dimension", grain="One row per media channel, including channels with no data", source="DERIVED", cols=[
    ("channel_id", "INTEGER", "PK", "Channel key", "Surrogate", P, ""),
    ("channel_code", "TEXT", "", "e.g. META_INSTAGRAM, GOOGLE_PMAX, TV", "Source column prefix", P, ""),
    ("channel_group", "TEXT", "", "search, shopping, social, video, display, tv, outdoor, sampling, retail_media; tv/outdoor/sampling = offline", "Derived", P, ""),
    ("aquaveil_channel", "TEXT", "", "Brief channel it stands in for: TV, YouTube, Instagram, Retail media, Outdoor, Sampling", "Mapping", P, ""),
    ("data_status", "TEXT", "", "'observed', 'prior_only' (TV) or 'not_available'", "Mapping", P, ""),
])

T["dim_event"] = dict(group="Dimension", grain="One row per holiday or event per country", source="NAGER", cols=[
    ("event_id", "INTEGER", "PK", "Event key", "Surrogate", P, ""),
    ("country_code", "TEXT", "", "Country the event applies to", "Nager.Date countryCode", P, ""),
    ("event_date", "DATE", "", "Date of the event", "Nager.Date date", P, "date"),
    ("event_name", "TEXT", "", "e.g. Christmas Day, Black Friday", "Nager.Date name / retail calendar", P, ""),
    ("event_type", "TEXT", "", "'public_holiday' or 'retail_event' (e.g. Black Friday)", "Derived", P, ""),
])

T["bridge_week_event"] = dict(group="Bridge", grain="One row per event per week it falls in", source="DERIVED", cols=[
    ("week_id", "INTEGER", "PK, FK", "Week the event falls in", "dim_week", P, ""),
    ("event_id", "INTEGER", "PK, FK", "Event", "dim_event", P, ""),
])

T["fact_sales_weekly"] = dict(group="Fact", grain="Brand x zone x week", source="CONJURA", cols=[
    ("brand_id", "INTEGER", "PK, FK", "Brand", "dim_brand", I, ""),
    ("zone_id", "INTEGER", "PK, FK", "Zone", "dim_zone", I, ""),
    ("week_id", "INTEGER", "PK, FK", "Week", "dim_week", P, ""),
    ("orders", "INTEGER", "", "All purchases (orders)", "SUM(ALL_PURCHASES)", C, "count"),
    ("units", "INTEGER", "", "Units sold", "SUM(ALL_PURCHASES_UNITS)", C, "count"),
    ("gross_revenue", "REAL", "", "Value at original price, before discount", "SUM(ALL_PURCHASES_ORIGINAL_PRICE)", C, "currency"),
    ("gross_discount", "REAL", "", "Discount given; net revenue = gross_revenue - gross_discount (in model table)", "SUM(ALL_PURCHASES_GROSS_DISCOUNT)", C, "currency"),
    ("first_orders", "INTEGER", "", "First-time customer orders (new-customer analysis)", "SUM(FIRST_PURCHASES)", C, "count"),
    ("first_net_revenue", "REAL", "", "First-purchase revenue after discount (new-customer analysis)", "SUM(FIRST_PURCHASES_ORIGINAL_PRICE - FIRST_PURCHASES_GROSS_DISCOUNT)", C, "currency"),
    ("days_covered", "INTEGER", "", "Days of data in the week; data-quality check, partial weeks (<7) are flagged", "COUNT(DATE_DAY)", I, "days"),
])

T["fact_media_weekly"] = dict(group="Fact", grain="Brand x zone x week x channel", source="CONJURA", cols=[
    ("brand_id", "INTEGER", "PK, FK", "Brand", "dim_brand", I, ""),
    ("zone_id", "INTEGER", "PK, FK", "Zone", "dim_zone", I, ""),
    ("week_id", "INTEGER", "PK, FK", "Week", "dim_week", P, ""),
    ("channel_id", "INTEGER", "PK, FK", "Channel", "dim_channel", P, ""),
    ("spend", "REAL", "", "Media spend; blank in source read as 0", "SUM(<CHANNEL>_SPEND)", C, "currency"),
    ("impressions", "INTEGER", "", "Ad impressions", "SUM(<CHANNEL>_IMPRESSIONS)", I, "count"),
    ("clicks", "INTEGER", "", "Ad clicks; used for click-through rate and cost per click in EDA, not a model input", "SUM(<CHANNEL>_CLICKS)", I, "count"),
])

T["fact_organic_weekly"] = dict(group="Fact", grain="Brand x zone x week", source="CONJURA", cols=[
    ("brand_id", "INTEGER", "PK, FK", "Brand", "dim_brand", I, ""),
    ("zone_id", "INTEGER", "PK, FK", "Zone", "dim_zone", I, ""),
    ("week_id", "INTEGER", "PK, FK", "Week", "dim_week", P, ""),
    ("email_clicks", "INTEGER", "", "Owned-media clicks; usable as a control", "SUM(EMAIL_CLICKS)", I, "count"),
    ("direct_clicks", "INTEGER", "", "Direct traffic; partly caused by ads, so EDA only, not a control", "SUM(DIRECT_CLICKS)", I, "count"),
    ("branded_search_clicks", "INTEGER", "", "Brand demand signal; partly caused by ads, so EDA only, not a control", "SUM(BRANDED_SEARCH_CLICKS)", I, "count"),
    ("organic_search_clicks", "INTEGER", "", "Organic search traffic; partly caused by ads, so EDA only", "SUM(ORGANIC_SEARCH_CLICKS)", I, "count"),
    ("referral_clicks", "INTEGER", "", "Referral traffic; EDA only", "SUM(REFERRAL_CLICKS)", I, "count"),
    ("other_clicks", "INTEGER", "", "All other traffic; EDA only", "SUM(ALL_OTHER_CLICKS)", I, "count"),
])

T["fact_distribution_weekly"] = dict(group="Fact (not populated)", grain="Brand x zone x week", source="DERIVED", cols=[
    ("brand_id", "INTEGER", "PK, FK", "Brand", "dim_brand", I, ""),
    ("zone_id", "INTEGER", "PK, FK", "Zone", "dim_zone", I, ""),
    ("week_id", "INTEGER", "PK, FK", "Week", "dim_week", P, ""),
    ("numeric_distribution_pct", "REAL", "", "Share of stores stocking. No public data; online-only brand, so not applicable", "Not available", C, "%"),
    ("weighted_distribution_pct", "REAL", "", "Store share weighted by store sales. Not available", "Not available", C, "%"),
])

T["fact_competitor_weekly"] = dict(group="Fact", grain="Brand x country x week x competitor term", source="GTRENDS", cols=[
    ("brand_id", "INTEGER", "PK, FK", "Brand whose competitor set this is", "dim_brand", I, ""),
    ("country_code", "TEXT", "PK", "Country of the search data", "Google Trends geo", P, ""),
    ("week_id", "INTEGER", "PK, FK", "Week", "dim_week", P, ""),
    ("competitor_term", "TEXT", "PK", "Competitor brand or category term", "Chosen per brand", I, ""),
    ("search_interest_index", "REAL", "", "Relative search interest 0-100", "Google Trends", P, "index 0-100"),
])

T["fact_macro_monthly"] = dict(group="Fact", grain="Country x month", source="OECD / OXCGRT / FUEL", cols=[
    ("country_code", "TEXT", "PK", "Country", "OECD REF_AREA", P, ""),
    ("month_start", "DATE", "PK", "Month", "OECD TIME_PERIOD", P, "date"),
    ("cpi_index", "REAL", "", "Consumer price index (inflation); YoY change derived in features", "OECD MEI", P, "index"),
    ("unemployment_rate_pct", "REAL", "", "Harmonised unemployment rate, seasonally adjusted", "OECD MEI", P, "%"),
    ("consumer_confidence_index", "REAL", "", "Consumer confidence (long-term average = 100)", "OECD MEI", P, "index"),
    ("retail_sales_volume_index", "REAL", "", "Retail trade volume: overall shopping demand", "OECD MEI", P, "index"),
    ("interest_rate_3m_pct", "REAL", "", "3-month interbank rate: cost of borrowing", "OECD MEI", P, "%"),
    ("fuel_price", "REAL", "", "Monthly average retail fuel price (local currency per litre or gallon)", "US EIA / UK DESNZ", P, "currency per unit"),
    ("covid_stringency_index", "REAL", "", "Monthly average COVID restriction level 0-100; 0 after Dec 2022", "OxCGRT", P, "index 0-100"),
])

T["ref_fx_rate"] = dict(group="Reference", grain="One row per currency per model run", source="ECB", cols=[
    ("currency_code", "TEXT", "PK", "Currency converted from", "ECB", P, "ISO 4217"),
    ("reporting_currency", "TEXT", "PK", "Currency converted to", "Chosen per brand", P, "ISO 4217"),
    ("rate", "REAL", "", "Fixed period-average rate (not weekly)", "ECB reference rates", P, "ratio"),
    ("period_start", "DATE", "", "Start of averaging period", "Derived", P, "date"),
    ("period_end", "DATE", "", "End of averaging period", "Derived", P, "date"),
])

T["ref_lift_evidence"] = dict(group="Reference", grain="One row per experiment or study result", source="GORDON2019 / SHAPIRO2021 / CONJURA", cols=[
    ("evidence_id", "INTEGER", "PK", "Evidence key", "Surrogate", P, ""),
    ("channel_id", "INTEGER", "FK", "Channel the evidence is about", "dim_channel", P, ""),
    ("brand_id", "INTEGER", "FK", "Brand, for natural experiments in our data; NULL for published studies", "dim_brand", I, ""),
    ("zone_id", "INTEGER", "FK", "Treated zone, if any", "dim_zone", I, ""),
    ("control_zone_id", "INTEGER", "FK", "Comparison zone, if any", "dim_zone", I, ""),
    ("evidence_type", "TEXT", "", "'natural_experiment', 'published_experiment' or 'published_study'", "Derived", P, ""),
    ("start_week_id", "INTEGER", "FK", "First week of a pause or test", "dim_week", P, ""),
    ("end_week_id", "INTEGER", "FK", "Last week of a pause or test", "dim_week", P, ""),
    ("metric", "TEXT", "", "e.g. ROI, lift %, elasticity", "Study / analysis", P, ""),
    ("value_low", "REAL", "", "Lower bound", "Study / analysis", C, ""),
    ("value_mid", "REAL", "", "Central estimate", "Study / analysis", C, ""),
    ("value_high", "REAL", "", "Upper bound", "Study / analysis", C, ""),
    ("use", "TEXT", "", "'prior' (TV) or 'validation' (lift check)", "Design", P, ""),
])

T["dim_source"] = dict(group="Reference", grain="One row per data source (lineage)", source="DERIVED", cols=[
    ("source_id", "TEXT", "PK", "Source key, e.g. CONJURA", "Design", P, ""),
    ("source_name", "TEXT", "", "Full name", "Design", P, ""),
    ("url", "TEXT", "", "Link", "Design", P, ""),
    ("licence", "TEXT", "", "Licence or terms", "Design", P, ""),
    ("native_grain", "TEXT", "", "Grain as published", "Design", P, ""),
    ("refresh", "TEXT", "", "How often it updates", "Design", P, ""),
])

T["mmm_model_weekly"] = dict(group="Model view", grain="Brand x zone x week (wide)", source="DERIVED", cols=[
    ("brand_id", "INTEGER", "PK, FK", "Brand", "fact_sales_weekly", I, ""),
    ("zone_id", "INTEGER", "PK, FK", "Zone", "fact_sales_weekly", I, ""),
    ("week_id", "INTEGER", "PK, FK", "Week", "fact_sales_weekly", P, ""),
    ("net_revenue", "REAL", "", "Target (KPI): gross_revenue - gross_discount", "fact_sales_weekly", C, "currency"),
    ("spend_<channel>", "REAL", "", "One column per modelled channel (pivot); adstock and saturation applied in the model", "fact_media_weekly", C, "currency"),
    ("impressions_<channel>", "INTEGER", "", "One column per modelled channel", "fact_media_weekly", I, "count"),
    ("avg_selling_price", "REAL", "", "net_revenue / units", "fact_sales_weekly", C, "currency per unit"),
    ("discount_rate", "REAL", "", "gross_discount / gross_revenue", "fact_sales_weekly", C, "ratio"),
    ("holiday_flag", "INTEGER", "", "1 if a public holiday falls in the week", "bridge_week_event", P, "0/1"),
    ("pre_holiday_flag", "INTEGER", "", "1 in the week before a key holiday (lead of 1 week)", "bridge_week_event", P, "0/1"),
    ("black_friday_flag", "INTEGER", "", "1 in Black Friday week", "bridge_week_event", P, "0/1"),
    ("competitor_index", "REAL", "", "Mean competitor search interest, same week", "fact_competitor_weekly", P, "index 0-100"),
    ("cpi_index_lag1m", "REAL", "", "CPI of the previous month (published with a delay)", "fact_macro_monthly", P, "index"),
    ("unemployment_rate_lag1m", "REAL", "", "Unemployment rate of the previous month", "fact_macro_monthly", P, "%"),
    ("consumer_confidence_lag1m", "REAL", "", "Consumer confidence of the previous month", "fact_macro_monthly", P, "index"),
    ("retail_sales_index_lag1m", "REAL", "", "Retail trade volume of the previous month", "fact_macro_monthly", P, "index"),
    ("interest_rate_3m", "REAL", "", "3-month interest rate, same month (known in real time)", "fact_macro_monthly", P, "%"),
    ("fuel_price", "REAL", "", "Fuel price, same month (known in real time)", "fact_macro_monthly", P, "currency per unit"),
    ("covid_stringency", "REAL", "", "COVID restriction level, same month", "fact_macro_monthly", P, "index 0-100"),
    ("email_clicks", "INTEGER", "", "Owned-media control", "fact_organic_weekly", I, "count"),
    ("trend", "INTEGER", "", "Week number 1..N", "Derived", P, ""),
    ("sin_k, cos_k", "REAL", "", "Yearly seasonality terms, k = 1..2", "Derived from week_id % 100", P, ""),
])

# relationships: (parent, child, label, child_fk)
RELS = [
    ("dim_week", "fact_sales_weekly", "1:N"), ("dim_zone", "fact_sales_weekly", "1:N"), ("dim_brand", "fact_sales_weekly", "1:N"),
    ("dim_week", "fact_media_weekly", "1:N"), ("dim_zone", "fact_media_weekly", "1:N"), ("dim_brand", "fact_media_weekly", "1:N"),
    ("dim_channel", "fact_media_weekly", "1:N"),
    ("dim_week", "fact_organic_weekly", "1:N"), ("dim_zone", "fact_organic_weekly", "1:N"), ("dim_brand", "fact_organic_weekly", "1:N"),
    ("dim_week", "fact_distribution_weekly", "1:N"), ("dim_zone", "fact_distribution_weekly", "1:N"), ("dim_brand", "fact_distribution_weekly", "1:N"),
    ("dim_week", "fact_competitor_weekly", "1:N"), ("dim_brand", "fact_competitor_weekly", "1:N"),
    ("dim_zone", "fact_competitor_weekly", "1:N via country_code"),
    ("dim_zone", "fact_macro_monthly", "1:N via country_code"),
    ("dim_week", "fact_macro_monthly", "N:1 via month_start"),
    ("dim_week", "bridge_week_event", "1:N"), ("dim_event", "bridge_week_event", "1:N"),
    ("dim_zone", "dim_event", "1:N via country_code"),
    ("dim_zone", "ref_fx_rate", "N:1 via currency_code"),
    ("dim_channel", "ref_lift_evidence", "1:N"), ("dim_brand", "ref_lift_evidence", "1:N (optional)"),
    ("dim_zone", "ref_lift_evidence", "1:N (optional; zone_id, control_zone_id)"),
    ("dim_week", "ref_lift_evidence", "1:N (optional; start_week_id, end_week_id)"),
    ("fact_sales_weekly", "mmm_model_weekly", "1:1"),
]

SQL_TYPES = {"INTEGER": "INTEGER", "REAL": "REAL", "TEXT": "TEXT", "DATE": "DATE"}
FK_TARGET = {"brand_id": "dim_brand", "zone_id": "dim_zone", "week_id": "dim_week", "channel_id": "dim_channel",
             "event_id": "dim_event", "control_zone_id": "dim_zone", "start_week_id": "dim_week", "end_week_id": "dim_week"}
FK_COL = {"control_zone_id": "zone_id", "start_week_id": "week_id", "end_week_id": "week_id"}


def write_sql():
    lines = ["-- Aquaveil MMM schema (generated by schema_spec.py). SQLite / PostgreSQL compatible.",
             "-- Sensitivity: C = Confidential (commercially sensitive), I = Internal, P = Public", ""]
    order = ["dim_source", "dim_week", "dim_zone", "dim_brand", "dim_channel", "dim_event", "bridge_week_event",
             "fact_sales_weekly", "fact_media_weekly", "fact_organic_weekly", "fact_distribution_weekly",
             "fact_competitor_weekly", "fact_macro_monthly", "ref_fx_rate", "ref_lift_evidence"]
    for t in order:
        spec = T[t]
        lines.append(f"-- {t}: {spec['grain']}  [{spec['group']}; source: {spec['source']}]")
        lines.append(f"CREATE TABLE {t} (")
        body, pks, fks = [], [], []
        for name, typ, key, desc, src, sens, unit in spec["cols"]:
            body.append(f"    {name} {SQL_TYPES[typ]}{' NOT NULL' if 'PK' in key else ''},  -- [{sens[0]}] {desc}")
            if "PK" in key:
                pks.append(name)
            if "FK" in key and name in FK_TARGET:
                fks.append(f"    FOREIGN KEY ({name}) REFERENCES {FK_TARGET[name]}({FK_COL.get(name, name)})")
        cons = [f"    PRIMARY KEY ({', '.join(pks)})"] + fks
        body[-1] = body[-1]  # keep comment on last column
        # move commas: put constraint list after columns
        lines += body
        lines += [c + ("," if i < len(cons) - 1 else "") for i, c in enumerate(cons)]
        lines.append(");")
        lines.append("")
    lines.append("-- mmm_model_weekly is built as a view/table by the feature pipeline (one wide row per brand x zone x week).")
    (OUT / "schema.sql").write_text("\n".join(lines))


def write_dictionary():
    with open(OUT / "data_dictionary.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["table", "table_group", "table_grain", "column", "type", "key", "description",
                    "source_or_derivation", "sensitivity", "unit", "status"])
        for t, spec in T.items():
            for name, typ, key, desc, src, sens, unit in spec["cols"]:
                status = "Not available" if src == "Not available" else ("Real (public research)" if spec["source"].startswith("GORDON") else "Real")
                if t == "fact_distribution_weekly" and "PK" not in key:
                    status = "Not available"
                w.writerow([t, spec["group"], spec["grain"], name, typ, key, desc, src, sens, unit, status])


def write_mermaid():
    L = ["erDiagram"]
    for parent, child, label in RELS:
        if parent == "fact_sales_weekly":
            L.append(f'    {parent} ||--|| {child} : "{label}"')
        elif label.startswith("N:1"):
            L.append(f'    {parent} }}o--|| {child} : "{label}"')
        else:
            L.append(f'    {parent} ||--o{{ {child} : "{label}"')
    for t, spec in T.items():
        if t == "dim_source":
            continue
        L.append(f"    {t} {{")
        for name, typ, key, desc, src, sens, unit in spec["cols"]:
            k = key.replace(", ", ",").replace(" ", "")
            nm = name.replace("<", "").replace(">", "").replace(", ", "_").replace(" ", "_")
            tag = " PK" if "PK" in key and "FK" in key else (" PK" if "PK" in key else (" FK" if "FK" in key else ""))
            if "PK" in key and "FK" in key:
                tag = " PK,FK"
            note = ' "SENSITIVE"' if sens == C else ""
            L.append(f"        {typ.lower()} {nm}{tag}{note}")
        L.append("    }")
    (OUT / "er_diagram.mmd").write_text("\n".join(L) + "\n")


def write_dot():
    head = {"Dimension": "#DCE8F5", "Bridge": "#E8E3F3", "Fact": "#FBE7C6", "Fact (not populated)": "#EEEEEE",
            "Reference": "#E2F0E0", "Model view": "#F9D9D6"}
    L = ['digraph ER {', '  graph [layout=neato, splines=true, overlap=false, sep="+12", fontname="Helvetica", pad=0.4,',
         '         label=<<B>Aquaveil MMM &#8212; weekly modelling schema (ER diagram)</B><BR/>'
         '<FONT POINT-SIZE="11">Crow\'s-foot lines show one-to-many. <FONT COLOR="#B00020"><B>Red &#9632; = commercially sensitive</B></FONT>. '
         'Grey table = in schema, no public data.<BR/>Dashed line = joined on a shared attribute (country_code, month_start or currency_code), not a stored key. dim_source (list of data sources, no key links) not drawn.<BR/>Lags: CPI, unemployment, confidence and retail sales enter the model one month late (_lag1m); interest rate, fuel price and COVID stringency use the same month; ad carry-over (adstock) is estimated in the model.</FONT>>, labelloc=t, fontsize=18];',
         '  node [shape=plain, fontname="Helvetica", fontsize=10];',
         '  edge [color="#555555", arrowsize=0.8, fontname="Helvetica", fontsize=9, fontcolor="#333333"];']
    for t, spec in T.items():
        if t == "dim_source":
            continue
        color = head[spec["group"]]
        rows = [f'<TR><TD COLSPAN="3" BGCOLOR="{color}"><B>{t}</B><BR/><FONT POINT-SIZE="8">{spec["grain"]}</FONT></TD></TR>']
        for name, typ, key, desc, src, sens, unit in spec["cols"]:
            nm = name.replace("<", "&lt;").replace(">", "&gt;")
            k = key.replace("PK, FK", "PK FK")
            k = f"<B>{k}</B>" if k else " "
            if sens == C:
                rows.append(f'<TR><TD ALIGN="LEFT"><FONT COLOR="#B00020">&#9632; {nm}</FONT></TD><TD ALIGN="LEFT"><FONT COLOR="#777777">{typ.lower()}</FONT></TD> <TD ALIGN="LEFT">{k}</TD></TR>')
            else:
                rows.append(f'<TR><TD ALIGN="LEFT">{nm}</TD><TD ALIGN="LEFT"><FONT COLOR="#777777">{typ.lower()}</FONT></TD> <TD ALIGN="LEFT">{k}</TD></TR>')
        L.append(f'  {t} [label=<<TABLE BORDER="1" CELLBORDER="0" CELLSPACING="0" CELLPADDING="3" COLOR="#888888">{"".join(rows)}</TABLE>>];')
    POS = {  # pinned centre positions in inches (x, y); neato -n2 style layout
        "dim_brand": (2.0, 12.2), "dim_week": (2.0, 7.6), "dim_zone": (2.0, 3.4),
        "fact_media_weekly": (8.2, 14.4), "fact_sales_weekly": (8.2, 9.9), "fact_organic_weekly": (8.2, 5.6),
        "fact_distribution_weekly": (8.2, 1.9),
        "dim_channel": (14.4, 15.0), "mmm_model_weekly": (14.4, 9.6), "fact_competitor_weekly": (14.4, 4.4),
        "ref_lift_evidence": (20.2, 13.6),
        "dim_event": (2.0, -1.4), "bridge_week_event": (8.2, -1.4), "fact_macro_monthly": (14.4, -0.6), "ref_fx_rate": (20.2, 1.6),
    }
    for n, (x, y) in POS.items():
        L.append(f'  {n} [pos="{x},{y}!"];')
    for parent, child, label in RELS:
        if label.startswith("N:1"):
            L.append(f'  {parent} -> {child} [dir=both, arrowtail=crowodot, arrowhead=teetee, style=dashed];')
        elif parent == "fact_sales_weekly":
            L.append(f'  {parent} -> {child} [dir=both, arrowtail=teetee, arrowhead=teetee, label="1:1"];')
        else:
            extra = ', style=dashed' if "via" in label else ''
            lab = label.split("; ")[1].rstrip(")") if "; " in label else ""
            L.append(f'  {parent} -> {child} [dir=both, arrowtail=teetee, arrowhead=crowodot{extra}' + (f', label="{lab}"' if lab else '') + '];')
    L.append("}")
    (OUT / "er_diagram.dot").write_text("\n".join(L) + "\n")


if __name__ == "__main__":
    write_sql()
    write_dictionary()
    write_mermaid()
    write_dot()
    print("Generated schema.sql, data_dictionary.csv, er_diagram.mmd, er_diagram.dot")
