# MLOps (Phase 6)

MLOps means keeping a model reliable after it is built: train it the same way every time, know which version is in use, and see when it gets old.

## What the project has

| Part | In simple words | Where |
|---|---|---|
| **Pipeline** | One command checks the data, trains a new model, tests it and compares it with the live one | `src/mlops/run_pipeline.py` |
| **Model registry** | A list of all model versions, with data, settings, package versions, results and a fingerprint (SHA-256) of each file | `models/registry.json`, `src/mlops/registry.py` |
| **Experiment tracking** | All models next to each other in MLflow: linear regression, ridge regression, Bayesian MMM 1.0, 2.0 and 3.0 | `src/mlops/track.py` |
| **Monitoring** | Is the forecast still good? Did the inputs change (drift)? Is it time to train again? | `src/mlops/monitor.py`, [monitoring.md](monitoring.md) |
| **Docker** | The same app and the same tools on every computer | `Dockerfile`, `Dockerfile.pipeline`, `docker-compose.yml` |
| **Hosting** | The live app at https://aquaveil-mmm.vercel.app. A merge to `main` updates it | `vercel.json`, `Dockerfile` |
| **Automatic checks (CI)** | After every push, GitHub builds the app, starts it, and runs all tests | `.github/workflows/ci.yml` |
| **Dashboard page** | The state of the model for everyone | Model health (`/monitor`) |

## How a new model goes live

1. New weeks are added to the dataset, or a setting changes.
2. `python src/mlops/run_pipeline.py` runs six steps and stops at the first problem: check the data, build the features, check the features, train, test (10 checks), save the small file. It takes about 2 minutes.
3. It compares the new model with the live one. The forecast error may be at most 2 points higher (and never above 10%), and the return of each real media input must stay inside the 90% range of the live model.
4. **A person decides.** The new model waits in `models/candidate/`. With `--promote` it becomes the live one, and the plan, the dashboard data and the monitoring are made again.
5. Commit and push. GitHub runs all checks, and the new image has the new model.

If the data, the settings and the packages are the same as before, the live model stays.

**Go back to an older model:** every version is in Git. `git revert` of the commit that made the new model live brings back the old files, the old registry and the old plan together.

## Monitoring: the limits

| Check | Limit | If it is over the limit |
|---|---|---|
| Forecast error (MAPE), all new weeks | 10% | Retrain |
| New weeks since the training | 13 (one quarter) | Retrain |
| Forecast error, last 4 weeks | 10% | Watch |
| Always too high or too low (bias) | 7.5% | Watch |
| Weeks inside the 90% range | at least 75% | Watch |
| Inputs: outside the range of the training weeks, or KS test with p below 0.01 | | Watch |

**Result now: Watch.** The forecast is good (7.2%). But in the 12 new weeks Shopping spend was about 40% lower and PMax about twice as high as in the year before. In 10 of the 12 weeks, Shopping was lower than in any training week, so the model knows little about such weeks. A lift test for Shopping is the best next step.

## Commands

| What | With Docker | With Python |
|---|---|---|
| Website and API | `docker compose up --build` | `python -m uvicorn api.main:app` |
| Train and compare | `docker compose run --rm pipeline` | `python src/mlops/run_pipeline.py` |
| Train, compare and make it live | `docker compose run --rm pipeline python src/mlops/run_pipeline.py --promote` | `python src/mlops/run_pipeline.py --promote` |
| Monitoring | `docker compose run --rm monitor` | `python src/mlops/monitor.py` |
| Model versions | | `python src/mlops/registry.py list` |
| MLflow | `docker compose up mlflow` | `python src/mlops/track.py`, then `mlflow ui --backend-store-uri sqlite:///mlflow.db` |
| All tests | `docker compose run --rm tests` | `python -m pytest -q tests` |
| Check the running app | | `python scripts/smoke_test.py` |

MLflow opens at http://localhost:5000/#/experiments/1/runs. Tick all four models and press **Compare**.

## The two Docker images

| Image | Holds | Used for |
|---|---|---|
| `aquaveil` | The API, the built website, the planner, the small model file (0.4 MB) and the registry. No PyMC, no data | The live app |
| `aquaveil-tools` | Python with PyMC-Marketing and MLflow. The project folder is connected from outside | Training, monitoring, MLflow, tests |

They are separate because the live app should be small and start fast, and training needs many big packages. The build of the app stops if the model file is not the one in the registry.

## On GitHub

- **checks** runs by itself after every push (tab *Actions*).
- **retrain** is started by hand (*Actions* > *retrain* > *Run workflow*). It trains on GitHub's computers. The new model can be downloaded, and the live model does not change.

## What it does not do

- **No new data comes in by itself.** The public dataset ends on 19 May 2024, so the 12 test weeks play the part of the new weeks. In a company, a weekly job would load new sales and run the monitoring.
- **No automatic replacement of the model.** This is on purpose: a wrong model would move real money.
- **The forecast error does not show whether the ROI is right.** Only a lift test can.
- **The API counts its calls in memory only**, so the numbers start again after a restart.
