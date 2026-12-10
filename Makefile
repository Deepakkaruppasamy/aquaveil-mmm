PY ?= python3
DATA ?= data/raw/conjura_mmm_data.csv
BRAND ?= f7e5ba

.PHONY: data schema er er-simple validate validate-er

data:      ## Download the Conjura dataset into data/raw/
	bash scripts/download_data.sh

schema:    ## Regenerate schema.sql, data dictionary and diagram sources
	$(PY) src/schema/schema_spec.py

er:        ## Render the ER diagram (needs Graphviz)
	dot -Kneato -Tpng -Gdpi=160 docs/schema/er_diagram.dot -o docs/schema/er_diagram.png
	dot -Kneato -Tsvg docs/schema/er_diagram.dot -o docs/schema/er_diagram.svg

er-simple: ## Render the simple ER diagram (PNG, SVG, draw.io)
	$(PY) src/schema/er_simple.py
	$(PY) src/schema/er_drawio.py

validate-er: ## Check keys and lines of the simple ER diagram
	$(PY) src/schema/validate_simple_er.py

validate:  ## Load one brand into the schema and check keys and totals
	$(PY) src/schema/validate_schema.py $(DATA) $(BRAND)
