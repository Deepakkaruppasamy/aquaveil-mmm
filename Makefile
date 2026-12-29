PY ?= python3
DATA ?= data/raw/conjura_mmm_data.csv
# Brand loaded by `make validate` into the earlier detailed schema (docs/schema/earlier)
BRAND ?= f7e5ba
# Dataset for the data targets: aquaveil_india (15 Conjura brands, zone India, INR)
DATA_BRAND ?= aquaveil_india
export DATA_BRAND

.PHONY: data schema er er-simple validate validate-er dictionary tables external synthetic dataset lift check-data \
        features evaluate-features check-features test train evaluate-model select-model backtest recovery sensitivity contributions baselines macro-test season-test \
        export-model plan stress-test dashboard-data architecture site site-dev api docker pipeline monitor registry mlflow smoke

data:      ## Download the Conjura dataset into data/raw/
	bash scripts/download_data.sh

schema:    ## Regenerate the earlier detailed schema (docs/schema/earlier)
	$(PY) src/schema/schema_spec.py

er:        ## Render the ER diagram (needs Graphviz)
	dot -Kneato -Tpng -Gdpi=160 docs/schema/earlier/er_diagram.dot -o docs/schema/earlier/er_diagram.png
	dot -Kneato -Tsvg docs/schema/earlier/er_diagram.dot -o docs/schema/earlier/er_diagram.svg

er-simple: ## Render the simple ER diagram (PNG, SVG, draw.io)
	$(PY) src/schema/er_simple.py
	$(PY) src/schema/er_drawio.py

validate-er: ## Check keys and lines of the simple ER diagram
	$(PY) src/schema/validate_simple_er.py

dictionary: ## Data dictionary and SQL for the final ER (needs make dataset)
	$(PY) src/schema/data_dictionary.py

validate:  ## Load one brand into the schema and check keys and totals
	$(PY) src/schema/validate_schema.py $(DATA) $(BRAND)

tables:     ## Build the real ER tables from Conjura (data/interim)
	cd src/data && $(PY) build_tables.py

synthetic:  ## Generate synthetic data for the missing attributes (data/synthetic)
	cd src/data && $(PY) generate_synthetic.py

external:   ## Build festival and macro tables from the public files in data/raw/external
	cd src/data && $(PY) build_external.py

dataset: tables external synthetic  ## Build all ER tables and the weekly modelling dataset (data/processed)
	cd src/data && $(PY) build_dataset.py

lift:       ## Measure the Meta lift evidence from brand f7e5ba (data/processed/lift_evidence.csv)
	cd src/data && $(PY) build_lift_evidence.py

check-data: ## Run 135 data-quality checks (11 dimensions); fails on any error; write docs/data/data_quality_report_$(DATA_BRAND).md
	cd src/data && $(PY) validate_data.py

eda:        ## Phase 4 EDA without a notebook: 10 charts (docs/eda/figures) and tables (docs/eda/tables)
	$(PY) src/eda/run_eda.py

features:   ## Phase 4: build model-ready features (data/processed/<dataset>/features, docs/features/feature_dictionary.csv)
	$(PY) src/features/build_features.py

evaluate-features: ## Forecast test of each feature group -> docs/features/feature_selection_mape.csv
	$(PY) src/features/evaluate_features.py

check-features: ## Check the features (leakage, scaling, encoding, VIF) -> docs/features/feature_checks.md
	$(PY) src/features/check_features.py

test:       ## Unit tests (pytest)
	$(PY) -m pytest -q tests

train:      ## Phase 5: fit the Bayesian MMM on the training weeks -> models/mmm_<dataset>.nc (about 82 MB, in Git)
	$(PY) src/model/train_mmm.py

evaluate-model: ## Check the model against the success criteria -> docs/model/model_evaluation.md
	$(PY) src/model/evaluate_mmm.py

select-model: ## Choose trend, ROI prior (3 windows) and level correction (5 windows) on validation data (~35 min) -> docs/model/model_selection.csv
	$(PY) src/model/select_model.py

backtest:   ## Rolling backtest of the final model setup: 5 windows of 12 weeks vs naive forecasts (~5 min)
	$(PY) src/model/backtest_mmm.py

baselines:  ## Phase 5: linear and ridge regression on the same weeks as the MMM -> docs/model/baseline_models.md
	$(PY) src/model/baseline_models.py

macro-test: ## Test: the final model with and without the 7 macro factors (~20 min) -> docs/model/macro_test.md
	$(PY) src/model/macro_test.py

season-test: ## Test: the results with and without the assumed Indian season (~15 min) -> docs/model/season_test.md
	$(PY) src/model/season_test.py

recovery:   ## Parameter recovery test: can the model find known ROIs in fake sales? (~3 min)
	$(PY) src/model/recovery_test.py

sensitivity: ## Prior sensitivity: refit with one assumption changed at a time (~5 min)
	$(PY) src/model/sensitivity.py

contributions: ## What made the sales of each week (base, season, sale weeks, price, ads ...) -> docs/model/weekly_contributions.csv
	$(PY) src/model/export_contributions.py

export-model: ## Phase 6: save the media effects of the fitted model to models/response_<dataset>.npz (used by the planner and API)
	$(PY) src/planner/export_response.py

plan:       ## Phase 6: best spend plan vs the current plan -> docs/planner/planner_report.md
	$(PY) src/planner/run_planner.py

stress-test: ## Phase 6: is the plan still good if the model is a little wrong? (~10 min) -> docs/planner/stress_*.csv
	$(PY) src/planner/stress_test.py

dashboard-data: ## Phase 6: write the EDA numbers and checks for the dashboard -> dashboard/data/insights.json
	$(PY) src/dashboard/export_data.py

architecture: ## Phase 6: draw the architecture diagram -> docs/architecture
	$(PY) src/architecture/draw_architecture.py

docker:     ## Phase 6: build the app in Docker and start it on http://localhost:8000 (Docker Desktop must be running)
	docker compose up --build

pipeline:   ## MLOps: check the data, train a new model, test it and compare it with the live one (~2 min)
	$(PY) src/mlops/run_pipeline.py

monitor:    ## MLOps: is the live model still good? -> docs/mlops/monitoring.md
	$(PY) src/mlops/monitor.py

registry:   ## MLOps: list the model versions and check the model files
	$(PY) src/mlops/registry.py list
	$(PY) src/mlops/registry.py check

mlflow:     ## MLOps: put all models into MLflow and open it on http://127.0.0.1:5000
	$(PY) src/mlops/track.py
	mlflow ui --backend-store-uri sqlite:///mlflow.db

smoke:      ## Phase 6: ask the most important addresses of the running app
	$(PY) scripts/smoke_test.py

site:       ## Phase 6: build the Next.js dashboard (needs Node.js) -> dashboard/out
	cd dashboard && npm ci && npm run build

site-dev:   ## Phase 6: change the dashboard and see it at once on http://localhost:3000 (keep 'make api' running)
	cd dashboard && npm run dev

api:        ## Phase 6: start the dashboard (http://127.0.0.1:8000) and the API (http://127.0.0.1:8000/docs)
	$(PY) -m uvicorn api.main:app --reload
