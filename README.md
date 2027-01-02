# Aquaveil MMM & Spend Planner

A Bayesian media mix model (MMM) and budget planner for Aquaveil, a fictional Indian home-care brand (detergents, dishwash, surface cleaners).

**Live app:** [dashboard](https://aquaveil-mmm.vercel.app) · [spend planner](https://aquaveil-mmm.vercel.app/planner/) · [API](https://aquaveil-mmm.vercel.app/docs). It runs on a free server that sleeps when nobody uses it, so the first page can take some seconds.

The model measures how much each ad channel adds to weekly sales after allowing for price, promotions, seasonality, holidays and competitors. It captures how long each channel's effect lasts (carry-over) and where extra spend stops paying back (saturation). It then recommends the budget split that brings the most extra sales, with uncertainty ranges.

**Data.** Real data is used wherever it exists, and the rest is generated synthetically, as agreed with the mentor:

- **Real (Conjura):** weekly sales, discounts and online media spend and impressions of **15 brands** from the public [Conjura MMM dataset](https://doi.org/10.6084/m9.figshare.25314841) (CC BY 4.0), combined into one zone, **India**, and converted to **rupees** at fixed rates: online ad spend **₹80 crore a year**, as in the use case.
- **Adjusted season:** these brands sell mostly in Western countries, so their sales peak on Black Friday. For the Indian use case that peak was moved to Diwali week and made smaller, together with the online ads, small festivals got a small lift, and festive weeks got offers. The size of these changes is an assumption, not a finding: [Indian season](docs/data/indian_season.md).
- **Real (Indian public data):** Government of India gazetted holidays, and monthly macro factors: CPI and 3-month interest rate (OECD), urban unemployment (PLFS), consumer confidence (RBI), petrol price (PPAC, from December 2021) and COVID stringency (Oxford tracker).
- **Synthetic, like real-time data:** offline media (TV, outdoor, sampling), distribution, stock-outs, competitor activity, list price, promotion type, the sales split by outlet type (kirana, supermarket, quick-commerce), the retail sales index and petrol before December 2021. Each series has a realistic level, week-to-week memory (AR(1)), random noise, on/off bursts and rare shocks, and is checked not to copy real sales. See the [synthetic data assumptions](docs/data/synthetic_data_assumptions.md).

See the [project brief](docs/project_brief.md), the [data-sourcing note](docs/data_sourcing_note.md), the [data README](data/README.md) and the [brand and zone choice](docs/data/brand_and_zone_choice.md).

## Progress

Every phase runs as plain Python scripts (`src/`) or as notebooks in VS Code or Google Colab: see [Three ways to run the project](#three-ways-to-run-the-project).

| # | Objective | Status | Output |
|---|---|---|---|
| 1 | Schema and data design | Done | [Final ER diagram](docs/schema/er_diagram_simple.png) ([draw.io](docs/schema/er_diagram_simple.drawio), [hosted](https://viewer.diagrams.net/?tags=%7B%7D&lightbox=1&viewer-ui=modern&highlight=0000ff&edit=_blank&layers=1&nav=1&title=er_diagram_simple.drawio&dark=auto#Uhttps%3A%2F%2Fdrive.google.com%2Fuc%3Fid%3D1X0FqIkc6sNgIzmB0KUpZuqgshBc7qtp_%26export%3Ddownload)), [design doc](docs/schema/schema_and_data_design.md), [data dictionary](docs/schema/data_dictionary.csv), [SQL](docs/schema/schema.sql), [change log](docs/schema/er_change_log.md) |
| 2 | Data sourcing | Done | [Data-sourcing note](docs/data_sourcing_note.md), [data README](data/README.md), [synthetic data assumptions](docs/data/synthetic_data_assumptions.md), [brand and zone choice](docs/data/brand_and_zone_choice.md), [dataset (Google Drive)](https://drive.google.com/drive/folders/1JM67wYaawPvdN8RCBeOW728bROsBfqU3?usp=sharing) |
| 3 | Data validation and quality | Done | [Quality report: 137 checks in 11 quality dimensions, 0 failed](docs/data/data_quality_report_aquaveil_india.md) · script: [`src/data/validate_data.py`](src/data/validate_data.py) |
| 4 | EDA and feature engineering | Done | Scripts: [`src/eda/run_eda.py`](src/eda/run_eda.py), [`src/features/`](src/features/) · [EDA notebook](notebooks/01_eda.ipynb) ([Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/01_eda.ipynb)) · [EDA findings](docs/eda/eda_findings.md) · [Feature notebook](notebooks/02_feature_engineering.ipynb) ([Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/02_feature_engineering.ipynb)) · [Feature engineering](docs/features/feature_engineering.md): 28 model inputs, 23 checks (3 warnings, 0 failed), screening MAPE 5.0% validation / 9.4% holdout |
| 5 | Bayesian MMM | Done | Scripts: [`src/model/`](src/model/) · [Model notebook](notebooks/03_mmm.ipynb) ([Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/03_mmm.ipynb)) · [Model card](docs/model/model_card.md) · [Evaluation](docs/model/model_evaluation.md): 10 of 10 criteria passed, version 3.0, 9 media inputs (Shopping, Search and PMax are shown together as Google Ads), holdout MAPE 7.2% (accuracy 92.6%), rolling backtest 7.8%, Meta ROI 2.84 vs lift test 1.86 · [Baselines](docs/model/baseline_models.md): linear and ridge regression forecast as well as the MMM, but their channel ROIs do not agree with the lift test · [Macro test](docs/model/macro_test.md): 7 macro factors do not clearly improve the forecast and overlap with the trend, so they are left out · ROIs checked with a recovery test and prior sensitivity · [Model selection](docs/model/model_selection.md) · [Improvements](docs/model/model_improvements.md) |
| 6 | Planner, API, dashboard, MLOps, Docker and hosting | Done | [Live dashboard](https://aquaveil-mmm.vercel.app) · [Live API](https://aquaveil-mmm.vercel.app/docs) · [`Dockerfile`](Dockerfile) · [Dashboard](dashboard/README.md) · [Architecture](docs/architecture/architecture.md) · Scripts: [`src/planner/`](src/planner/) · [Planner report](docs/planner/planner_report.md): recommended plan against the current plan at the same budget, with 90% ranges and two stress tests · [API](api/README.md) |
| 7 | Business readout | To do | |

## ER diagram

**Final ER diagram (Objective 1):** 13 entities, 90 attributes and 19 foreign keys at a zone × week grain. Every table has its own ID as primary key, and DIM_CHANNEL has media_type (Online / Offline), so offline channels share FACT_MEDIA with online ones. Every attribute shows its key, type and source: D direct from Conjura, E derived, J joined from public data, S synthetic, D/S real for online and synthetic for offline, J/S public data with synthetic for missing months. Money is in rupees (INR). ■ marks commercially sensitive fields. `make validate-er` checks every key and line (0 problems). [Editable draw.io file](docs/schema/er_diagram_simple.drawio).

![Final ER diagram](docs/schema/er_diagram_simple.png)

An earlier detailed physical schema (16 tables, brand × zone × week) is kept for reference in the [earlier ER diagram](docs/schema/earlier/er_diagram.png); the dataset follows the final ER above.

## Dataset

Dataset **aquaveil_india**: 15 Conjura brands combined into one zone, **India**, money in **INR** (₹78.71 per $, ₹100.94 per £), **182 full weeks** from 23 Nov 2020 to 19 May 2024. Online ad spend ₹80 crore a year; net sales ≈ ₹1,236 crore a year. For the choice of the brands see the [brand and zone choice](docs/data/brand_and_zone_choice.md). The sales are presented as Aquaveil's home-care sales; the numbers come from Conjura brands in other categories. Use-case channels in the data: YouTube = GOOGLE_VIDEO, Instagram = META_INSTAGRAM, retail media = GOOGLE_SHOPPING + GOOGLE_PMAX; TV, outdoor and sampling are synthetic. Files: [Google Drive](https://drive.google.com/drive/folders/1JM67wYaawPvdN8RCBeOW728bROsBfqU3?usp=sharing).

| Table | Rows × columns | Source |
|---|---|---|
| dim_zone | 1 × 4 | India, INR |
| dim_week | 182 × 6 | Conjura dates (Monday weeks) |
| dim_channel | 12 × 5 | 9 Conjura channels + 3 offline |
| dim_outlet | 3 × 3 | Use case: kirana, supermarket, quick-commerce |
| dim_festival | 59 × 6 | Government of India gazetted holidays |
| fact_weekly_sales | 182 × 7 | Conjura (15 brands, INR) |
| fact_media | 2,002 × 6 | Conjura online + synthetic offline |
| fact_price_promotion | 182 × 9 | Conjura + synthetic list price and promotion type |
| fact_distribution | 182 × 6 | Synthetic |
| fact_competitor | 546 × 7 | Synthetic (3 fictional rivals) |
| fact_outlet_sales | 546 × 6 | Synthetic split of the real net sales by outlet type |
| fact_macro_monthly | 45 × 10 | OECD, MoSPI PLFS, RBI, PPAC, Oxford COVID tracker; synthetic retail sales and early petrol |
| **weekly_modelling_dataset** | **182 × 40** | Join of all tables; no empty cells |
| lift_evidence | 1 × 17 | Meta switch-on of brand f7e5ba: iROAS 1.86 (90% range −1.28 to 4.99) |

## Repository layout

```
aquaveil-mmm/
├── data/            raw/ interim/ synthetic/ processed/ for the final dataset aquaveil_india (see data/README.md)
├── docs/            brief, sourcing note, schema/ (ER diagram, design doc, dictionary, SQL, change log; earlier/),
│                    data/ (quality reports, synthetic assumptions, brand and zone choice), eda/, features/, model/
├── src/schema/      ER diagram, key check, data dictionary and SQL generator
├── src/data/        dataset build: real tables, public data, synthetic data, modelling dataset, checks
├── src/eda/         EDA script: the same charts and tables as notebooks/01_eda.ipynb (make eda)
├── src/features/    feature engineering: build, transforms (adstock, saturation), selection test, checks
├── src/model/       Bayesian MMM (PyMC-Marketing): config, training, evaluation, model selection
├── scripts/         data downloads, brand and zone screening test
├── notebooks/       01_eda.ipynb, 02_feature_engineering.ipynb, 03_mmm.ipynb (run in VS Code or Google Colab)
├── .vscode/         VS Code settings and recommended extensions
├── src/planner/     spend planner: small response file, best plan, what-if, report
├── models/          fitted MMM (mmm_aquaveil_india.nc, about 82 MB) and the small response file for the planner
├── src/mlops/       training pipeline, model registry, MLflow tracking, monitoring (see docs/mlops/mlops.md)
├── api/             FastAPI service (see api/README.md)
├── dashboard/       the website in Next.js: results, insights and the budget planner (see dashboard/README.md)
├── tests/           unit tests (pytest), run by GitHub after every push (.github/workflows/)
├── deck/            weekly progress slides
├── Makefile
└── requirements.txt
```

## Quick start

The raw and processed data are in the repository (`data/`), so after a clone the EDA, features and model can be run directly. The lines from `make data` to `make lift` are only needed to rebuild the data from its sources.

```bash
python -m venv .venv && source .venv/bin/activate   # Windows (Git Bash): source .venv/Scripts/activate
pip install -r requirements.txt
make data                      # download Conjura data into data/raw/
python scripts/download_external.py   # download exchange rates, Indian macro series and COVID index
python scripts/india_reference_data.py # write Indian holiday, PLFS, RBI and PPAC tables
make dataset                   # build all ER tables and the weekly modelling dataset (aquaveil_india)
make lift                      # measure the Meta lift evidence
make check-data                # run the 135 data checks (11 quality dimensions) and write the quality report
make er-simple validate-er     # render the final ER diagram and check its keys
make dictionary                # data dictionary and SQL for the final ER
make eda                       # Phase 4 EDA as a script: 10 insights, 10 charts and 11 tables (same as the EDA notebook)
make features                  # Phase 4: model-ready features (data/processed/aquaveil_india/features/)
make evaluate-features         # forecast test of each feature group
make check-features            # 23 feature checks (leakage, scaling, encoding, VIF)
make train                     # Phase 5: fit the Bayesian MMM (models/mmm_aquaveil_india.nc)
make evaluate-model            # 10 model checks: convergence, holdout MAPE, contributions, lift test
make select-model              # compare model settings on validation windows (about 35 minutes)
make backtest                  # rolling backtest: 5 windows of 12 weeks vs naive forecasts
make baselines                 # baseline models: linear and ridge regression on the same weeks as the MMM
make macro-test                # the final model with and without the 7 macro factors (about 20 minutes)
make season-test               # media and non-media with and without the assumed Indian season (about 15 minutes)
make recovery                  # parameter recovery test: does the model find known ROIs?
make sensitivity               # prior sensitivity: how much do ROIs depend on the assumptions?
make export-model              # Phase 6: save the small response file the planner and the API use
make plan                      # best plan at the current budget and other budgets, with charts
make stress-test               # is the plan still good if the model is a little wrong? (about 10 minutes)
make contributions             # what made the sales of each week (base, season, price, ads ...), from the fitted model
make dashboard-data            # write the EDA numbers and checks for the dashboard
make architecture              # draw the architecture diagram -> docs/architecture
make site                      # build the Next.js dashboard once (needs Node.js)
make api                       # start the dashboard (http://127.0.0.1:8000) and the API (http://127.0.0.1:8000/docs)
make pipeline                  # MLOps: train a new model, test it and compare it with the live one (about 2 minutes)
make monitor                   # MLOps: is the live model still good?
make test                      # unit tests
python scripts/test_india_dataset.py  # forecast test of the built dataset
python scripts/test_brand_zones.py    # brand and zone screening test
```

## Three ways to run the project

| Way | What you use | Best for |
|---|---|---|
| **Python scripts** | `.py` files in `src/`, run from a terminal (`python ...` or `make ...`) | Rebuilding everything, the same way every time |
| **Notebooks in VS Code** | `notebooks/*.ipynb` with the `.venv` kernel | Reading the analysis step by step with charts |
| **Notebooks in Google Colab** | the same notebooks, data from Google Drive | Running without installing anything |

## Running the Python scripts (no notebook)

Every phase is a set of plain Python scripts. Run them from the repository folder in a terminal (VS Code terminal or Git Bash), after creating the environment (step 2 of [In VS Code](#in-vs-code)). Each script prints its results and saves its charts and reports in `docs/`. The `make` commands run the same lines; if `make` is not installed (common on Windows), use the `python` lines.

| Phase | Command (`python ...`) | Same as | Output |
|---|---|---|---|
| 2 Data | `cd src/data`, then `python build_tables.py`, `python build_external.py`, `python generate_synthetic.py`, `python build_dataset.py`, `python build_lift_evidence.py`, then `cd ../..` | `make dataset`, `make lift` | `data/processed/aquaveil_india/` (not in Git) |
| 3 Validation | `cd src/data`, then `python validate_data.py`, then `cd ../..` | `make check-data` | `docs/data/data_quality_report_aquaveil_india.md` |
| 4 EDA | `python src/eda/run_eda.py` | `make eda` | 10 charts in `docs/eda/figures/`, 11 tables in `docs/eda/tables/` |
| 4 Features | `python src/features/build_features.py` | `make features` | `data/processed/aquaveil_india/features/`, `docs/features/` |
| | `python src/features/evaluate_features.py` | `make evaluate-features` | `docs/features/feature_selection_mape.csv` |
| | `python src/features/check_features.py` | `make check-features` | `docs/features/feature_checks.md` |
| 5 Model | `python src/model/train_mmm.py` | `make train` | `models/mmm_aquaveil_india.nc` |
| | `python src/model/evaluate_mmm.py` | `make evaluate-model` | `docs/model/model_evaluation.md` |
| | `python src/model/backtest_mmm.py` | `make backtest` | `docs/model/backtest.csv` |
| | `python src/model/macro_test.py` | `make macro-test` | `docs/model/macro_test.md` |
| | `python src/model/season_test.py` | `make season-test` | `docs/model/season_test.md` |
| | `python src/model/baseline_models.py` | `make baselines` | `docs/model/baseline_models.md`, `models/baseline_*.joblib` |
| | `python src/model/recovery_test.py` | `make recovery` | `docs/model/recovery_test.csv` |
| | `python src/model/sensitivity.py` | `make sensitivity` | `docs/model/prior_sensitivity.csv` |
| | `python src/model/select_model.py` (about 35 minutes) | `make select-model` | `docs/model/model_selection.csv` |
| 6 Planner | `python src/planner/export_response.py` (only after training the model again) | `make export-model` | `models/response_aquaveil_india.npz` |
| | `python src/planner/run_planner.py` | `make plan` | `docs/planner/` |
| | `python src/planner/stress_test.py` (about 10 minutes) | `make stress-test` | `docs/planner/stress_*.csv` |
| 6 Dashboard | `cd dashboard`, then `npm ci`, `npm run build`, then `cd ..` ([Node.js](https://nodejs.org) 20.9 or newer; once, and again after a change) | `make site` | `dashboard/out/` (not in Git) |
| 6 Dashboard and API | `python -m uvicorn api.main:app --reload` | `make api` | http://127.0.0.1:8000 (dashboard), http://127.0.0.1:8000/docs (API) |
| 6 MLOps | `python src/mlops/run_pipeline.py` | `make pipeline` | `models/candidate/` (not in Git), `docs/mlops/pipeline_run.json` |
| | `python src/mlops/monitor.py` | `make monitor` | `docs/mlops/monitoring.md` |
| | `python src/mlops/registry.py list` | `make registry` | model versions in the terminal |
| | `python src/mlops/track.py`, then `mlflow ui --backend-store-uri sqlite:///mlflow.db` | `make mlflow` | http://127.0.0.1:5000 |
| Tests | `python -m pytest -q tests` | `make test` | pass / fail in the terminal |

Run them in this order: each phase uses the output of the one before it. Phase 2 first needs the raw data downloads (`make data` and the two `python scripts/...` download lines in [Quick start](#quick-start)).

## Running with Docker

Only [Docker Desktop](https://www.docker.com/products/docker-desktop/) is needed on the computer, and it must be running. Python and Node.js are not needed.

```bash
docker compose up --build
```

Open http://localhost:8000 for the dashboard, or http://localhost:8000/docs for the API. Press Ctrl+C to stop it.

| What | Command |
|---|---|
| Website and API | `docker compose up --build` |
| Train a new model and compare it with the live one | `docker compose run --rm pipeline` |
| Is the live model still good? | `docker compose run --rm monitor` |
| MLflow with all models, http://localhost:5000 | `docker compose up mlflow` |
| All tests | `docker compose run --rm tests` |
| Stop everything | `docker compose down` |

| Question | Answer |
|---|---|
| What is inside the app? | Only what it needs: `api/`, the built dashboard, the planner, the small response file (0.4 MB) and the model registry. No Node.js, no PyMC, no raw data and no 82 MB model |
| Why a second image? | Training needs PyMC-Marketing and MLflow (`Dockerfile.pipeline`). The live app stays small without them. This image is built the first time you use one of the other commands, which takes some minutes |
| Is it always the same? | Yes. `api/constraints.txt`, `constraints.txt` and `dashboard/package-lock.json` fix the version of every package |
| Which port? | 8000. If it is taken: `APP_PORT=8080 docker compose up`. A hosting service can choose one with `PORT` |
| How is it checked? | Docker asks `/health` every 30 seconds, and GitHub builds and tests the image after every push |

## Hosting

The app is live on Vercel (free plan): https://aquaveil-mmm.vercel.app. Vercel builds the same `Dockerfile` again after every merge to `main`.

| Setting | Value |
|---|---|
| Preset and region | Container, Mumbai (`vercel.json`) |
| Environment variable | `PORT` = `8000` |
| Check the live app | `python scripts/smoke_test.py https://aquaveil-mmm.vercel.app` |

Only the dashboard, the API and the small response file are online. Training and MLflow stay on the computer.

## MLOps

Pipeline, model registry, MLflow, monitoring and automatic checks: see [`docs/mlops/mlops.md`](docs/mlops/mlops.md). The state of the live model: [`docs/mlops/monitoring.md`](docs/mlops/monitoring.md), or the page **Model health** of the dashboard.

## Running the notebooks

The notebooks detect where they run: in **VS Code** they read the repository's `data/processed/aquaveil_india`, in **Google Colab** they read the dataset folder from Google Drive.

### In VS Code

1. Open the repository folder in VS Code and install the recommended extensions when asked (Python, Pylance, Jupyter; listed in `.vscode/extensions.json`).
2. Create the environment in the VS Code terminal:
   ```bash
   python -m venv .venv
   source .venv/bin/activate        # Windows (PowerShell): .venv\Scripts\Activate.ps1   Git Bash: source .venv/Scripts/activate
   pip install -r requirements.txt
   ```
3. Build the data: `make dataset`, then `make features` and `make evaluate-features` (see Quick start). For the model notebook also run `make train`.
4. Open `notebooks/01_eda.ipynb`, `02_feature_engineering.ipynb` or `03_mmm.ipynb`, choose **Select Kernel → .venv**, then **Run All**. Charts are saved to `docs/eda/figures/`, `docs/features/figures/` and `docs/model/figures/`.
5. Tests run from the VS Code **Testing** panel (pytest, `tests/`) or with `make test`.

### In Google Colab

1. Upload the dataset folder (`Aquaveil_MMM_Dataset_India_15_Dec_2026`, including `features/`) to **My Drive**.
2. Open [01_eda.ipynb in Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/01_eda.ipynb) or [02_feature_engineering.ipynb in Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/02_feature_engineering.ipynb) or [03_mmm.ipynb in Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/03_mmm.ipynb). The model notebook installs PyMC-Marketing and fits the model in Colab (a few minutes).
3. **Runtime → Run all** and allow access to Google Drive. If the folder is somewhere else in Drive, change `DRIVE_FOLDER` in the first code cell.

## Data attribution

Anderson, A. (2024). *Multi-Region Marketing Mix Modelling (MMM) Dataset for Several eCommerce Brands*, version 3. Figshare. <https://doi.org/10.6084/m9.figshare.25314841>. Licensed under CC BY 4.0.
