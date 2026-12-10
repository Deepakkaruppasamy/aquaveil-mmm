# Aquaveil MMM & Spend Planner

A Bayesian media mix model (MMM) and budget planner for Aquaveil, a fictional Indian home-care brand.

The model measures how much each ad channel adds to weekly sales after allowing for price, promotions, seasonality, holidays and competitors. It captures how long each channel's effect lasts (carry-over) and where extra spend stops paying back (saturation). It then recommends the budget split that brings the most extra sales, with uncertainty ranges.

**Real data only.** Sales and digital media come from the public [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841) (CC BY 4.0). Holidays, competitor search interest and seven macro factors (CPI, unemployment, consumer confidence, retail sales, interest rate, fuel price and COVID restrictions) are added from public sources. See the [project brief](docs/project_brief.md) and the [data-sourcing note](docs/data_sourcing_note.md). TV, outdoor, sampling, quick-commerce and distribution have no public data that can be joined; the note records the datasets checked and why each was not added.

## Progress

| # | Objective | Status | Output |
|---|---|---|---|
| 1 | Schema and data design | Done | [Design doc](docs/schema/schema_and_data_design.md), [simple ER diagram](docs/schema/er_diagram_simple.png), [full ER diagram](docs/schema/er_diagram.png), [changes after review](docs/schema/er_changes.png), [data dictionary](docs/schema/data_dictionary.csv), [data by table](docs/schema/data_by_table.md), [SQL](docs/schema/schema.sql) |
| 2 | Data sourcing | Done | [Data-sourcing note](docs/data_sourcing_note.md) |
| 3 | Data validation and quality | To do | |
| 4 | EDA and feature engineering | To do | |
| 5 | Bayesian MMM | To do | |
| 6 | Planner, API, dashboard, Docker | To do | |
| 7 | Business readout | To do | |

## ER diagram

**Simple view (Objective 1):** 11 entities at a zone × week grain. Every attribute shows its key, type and source (D direct, E derived, J joined, M missing, B business rule), so missing data such as distribution and competitor activity is visible. [Editable draw.io file](docs/schema/er_diagram_simple.drawio).

![Simple ER diagram](docs/schema/er_diagram_simple.png)

**Detailed physical schema:** 16 tables and 116 columns at a brand × zone × week grain, used by the code. See the [full ER diagram](docs/schema/er_diagram.png) and the [design doc](docs/schema/schema_and_data_design.md).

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
