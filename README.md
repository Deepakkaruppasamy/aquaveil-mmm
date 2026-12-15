# Aquaveil MMM & Spend Planner

A Bayesian media mix model (MMM) and budget planner for Aquaveil, a fictional Indian home-care brand.

The model measures how much each ad channel adds to weekly sales after allowing for price, promotions, seasonality, holidays and competitors. It captures how long each channel's effect lasts (carry-over) and where extra spend stops paying back (saturation). It then recommends the budget split that brings the most extra sales, with uncertainty ranges.

**Data.** Real data is used wherever it exists, and the rest is generated synthetically, as agreed with the mentor:

- **Real (Conjura):** weekly sales, discounts and online media spend and impressions for brand **df208255** (US, USD) from the public [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841) (CC BY 4.0).
- **Real (public):** US festivals from their official date rules, and seven monthly macro factors from FRED and the Oxford COVID tracker (CPI, unemployment, consumer sentiment, retail sales, 3-month interest rate, petrol price, COVID stringency).
- **Synthetic, like real-time data:** offline media (TV, outdoor, sampling), distribution, stock-outs, competitor activity, list price and promotion type. Each series has a realistic level, week-to-week memory (AR(1)), random noise, on/off bursts and rare shocks, and is checked not to copy real sales. See the [synthetic data assumptions](docs/data/synthetic_data_assumptions.md).

See the [project brief](docs/project_brief.md), the [data-sourcing note](docs/data_sourcing_note.md), the [data README](data/README.md) and the [brand and zone choice](docs/data/brand_and_zone_choice.md).

## Progress

| # | Objective | Status | Output |
|---|---|---|---|
| 1 | Schema and data design | Done | [Final ER diagram](docs/schema/er_diagram_simple.png) ([draw.io](docs/schema/er_diagram_simple.drawio), [hosted](https://viewer.diagrams.net/?tags=%7B%7D&lightbox=1&viewer-ui=modern&highlight=0000ff&edit=_blank&layers=1&nav=1&title=Aquaveil_ER_Diagram_Simple.drawio&dark=auto#Uhttps%3A%2F%2Fdrive.google.com%2Fuc%3Fid%3D1CyTXwDiaYcBFxoPfPYKE0Szfb5mrGTss%26export%3Ddownload)), [design doc](docs/schema/schema_and_data_design.md), [data dictionary](docs/schema/data_dictionary.csv), [changes after review](docs/schema/er_changes.png) |
| 2 | Data sourcing | Done | [Data-sourcing note](docs/data_sourcing_note.md), [data README](data/README.md), [synthetic data assumptions](docs/data/synthetic_data_assumptions.md), [brand and zone choice](docs/data/brand_and_zone_choice.md), [dataset (Google Drive)](https://drive.google.com/drive/folders/1lVytulR2nR_gy-wn6P90YcLF1p78o-0a?usp=sharing) |
| 3 | Data validation and quality | Done | [Quality report: 35 of 35 checks passed](docs/data/data_quality_report_df208255.md) |
| 4 | EDA and feature engineering | To do | |
| 5 | Bayesian MMM | To do | |
| 6 | Planner, API, dashboard, Docker | To do | |
| 7 | Business readout | To do | |

## ER diagram

**Final ER diagram (Objective 1):** 11 entities, 81 attributes and 16 foreign keys at a zone × week grain. Every table has its own ID as primary key, and DIM_CHANNEL has media_type (Online / Offline), so offline channels share FACT_MEDIA with online ones. Every attribute shows its key, type and source: D direct from Conjura, E derived, J joined from public data, S synthetic, D/S real for online and synthetic for offline. ■ marks commercially sensitive fields. `make validate-er` checks every key and line (0 problems). [Editable draw.io file](docs/schema/er_diagram_simple.drawio).

![Final ER diagram](docs/schema/er_diagram_simple.png)

An earlier detailed physical schema (16 tables, brand × zone × week) is kept for reference in the [full ER diagram](docs/schema/er_diagram.png); the dataset follows the final ER above.

## Repository layout

```
aquaveil-mmm/
├── data/            raw/ interim/ processed/ (not in Git; see data/README.md)
├── docs/            brief, sourcing note, schema/ (design doc, ER diagram, dictionary, SQL)
├── src/schema/      schema generator and validation script
├── scripts/         download_data.sh
├── notebooks/       EDA (coming)
├── models/          fitted models (not in Git)
├── api/             FastAPI service (coming)
├── dashboard/       Streamlit planner (coming)
├── tests/
├── deck/            weekly progress slides
├── Makefile
└── requirements.txt
```

## Quick start

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
make data       # download Conjura data into data/raw/
make validate   # load the candidate brand into the schema and check keys and totals
make schema er  # regenerate schema files and the ER diagram (needs Graphviz)
make er-simple validate-er  # simple ER diagram (PNG, SVG, draw.io) and its key check
```

## Data attribution

Anderson, A. (2024). *Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands*, version 3. Figshare. <https://doi.org/10.6084/m9.figshare.25314841>. Licensed under CC BY 4.0.
