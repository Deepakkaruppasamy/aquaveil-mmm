# Architecture

How the data becomes a spend plan. Written by `python src/architecture/draw_architecture.py` (`make architecture`) from
`dashboard/data/architecture.json`, which also makes the Architecture page of the dashboard.

![Architecture diagram](architecture_diagram.png)

## The parts

| Part | What it does | Details |
|---|---|---|
| **Real data\** | Weekly sales, discounts and online ad spend of 15 brands, changed into rupees, with Indian holidays and economy data. | Conjura MMM dataset (CC BY 4.0); Government of India, OECD, RBI and other public sources. [Sourcing note](../../docs/data_sourcing_note.md) |
| **Created data\*** | No public data has these fields, so they were created for this project. They are marked with * and are not used as findings. | TV, Outdoor and Sampling; Distribution, stock-outs, competitors, promotion type, sales by outlet. [How it was made](../../docs/data_sourcing_note.md) |
| **Dataset** | All sources are joined by week into 12 tables. Data checks run on every build. | Python scripts, CSV files; ER diagram, data dictionary, quality report. [ER diagram](../../docs/schema/er_diagram_simple.png), [Quality report](../../docs/data/data_quality_report_aquaveil_india.md) |
| **EDA** | The insights show what the model must include, for example the Diwali season, carry-over and saturation. | Python script and notebook. [EDA findings](../../docs/eda/eda_findings.md) |
| **Features** | The tables become 28 model inputs: 9 for ad spend and 19 for growth, season, the Diwali weeks, small festivals, promotions, price, shops and competitors. | First 170 weeks for learning; Last 12 weeks for testing. [Feature engineering](../../docs/features/feature_engineering.md) |
| **Lift test** | A real test, with ads switched on in one country only, keeps the results of Facebook and Instagram close to what was measured. | Measured return: 1.86; Model: 2.84 |
| **Bayesian model** | The media mix model learns how much each media input adds, with carry-over and saturation. It gives 4,000 possible answers, not one. | Python, PyMC-Marketing; Ten checks: convergence, forecast, lift test and more. [Model card](../../docs/model/model_card.md), [Evaluation](../../docs/model/model_evaluation.md) |
| **Saved model** | The model is saved, so nothing has to be trained again. The small response file holds what the planner needs, so the API runs without PyMC. | mmm_aquaveil_india.nc (82 MB); response_aquaveil_india.npz (0.4 MB). [About the files](../../models/README.md) |
| **Planner** | It gives each next rupee to the media input that should sell the most, and compares the result with the current split at the same total. | Python, NumPy; No input changes by more than 50%. [Planner report](../../docs/planner/planner_report.md) |
| **API** | Other programs ask it for results and plans. It checks every input and refuses budgets that the model does not know. | FastAPI, Uvicorn; An answer takes less than a second. [Endpoints](../../api/README.md) |
| **Dashboard** | It asks the API and draws the answers: contribution, return, response curves and the plan. | Next.js, React, TypeScript, three.js; The API serves it at the same address. [How it is made](../../dashboard/README.md) |
| **Marketing head** | Sets a total budget, reads the recommended split and its range, and decides. A new lift test can then check the change. | Downloads the weekly plan as a CSV file |
| **MLOps** | One command checks the data, trains a new model, tests it and compares it with the live one. The monitoring shows when the model gets old, and a person decides if a new one replaces it. | Model registry with a fingerprint of every file; MLflow for the experiments; GitHub runs all tests after every push. [How it works](../../docs/mlops/mlops.md) |
| **Docker and hosting** | Docker packs the API and the dashboard into one container that runs the same on every computer. A second image has the tools for training. Vercel builds the app container again after every merge to the main branch and gives it a web address. | Docker Compose: done, tested on GitHub after every push; Live web address: aquaveil-mmm.vercel.app. [Run it with Docker](../../README.md), [Hosting settings](../../vercel.json) |

## What happens when someone plans a budget

1. The dashboard sends the total budget to the API (`POST /plan`).
2. The API checks that the budget is between 50% and 150% of the current one.
3. The planner finds the split that should sell the most, using the saved response file.
4. It calculates the gain once for each of the 4,000 possible answers of the model.
5. The API sends back the split, the gain and its 90% range.

Nothing is trained while the site is used. The model is trained once, and again only when new data comes.
