# API (Phase 6)

A FastAPI service with the results of the media mix model and the spend planner. It uses only `models/response_aquaveil_india.npz` and the tables in `docs/model/`, so it does not need PyMC or the full model file (82 MB).

## Run it

From the repository folder:

```bash
pip install -r api/requirements.txt
python -m uvicorn api.main:app --reload     # or: make api
```

The dashboard has to be built once first (`cd dashboard`, `npm ci`, `npm run build`, see [`dashboard/README.md`](../dashboard/README.md)). The API works without it.

Open http://127.0.0.1:8000 for the dashboard, or http://127.0.0.1:8000/docs to try every endpoint in the browser.

Or with Docker, without Python on the computer: see [Running with Docker](../README.md#running-with-docker).

## Endpoints

| Endpoint | What it gives |
|---|---|
| `GET /health` | Is the service running, and which model version it uses. Status 503 if the model file is not the one in `models/registry.json` |
| `GET /monitoring` | Is the model still good: forecast error, drift, model versions, the last training run, and the use of this API |
| `GET /model` | Accuracy, backtest and the forecast for the 12 test weeks |
| `GET /channels` | Spend, sales added and ROI of each media input, with 90% ranges |
| `GET /response-curves/{media}` | Weekly sales at each weekly spend |
| `GET /behaviour` | Carry-over (how much of an ad's effect comes in each week) and saturation (how close to its limit) of each media input |
| `GET /history` | Weekly sales and spend, 182 weeks |
| `GET /current-plan` | Spend of the last 52 weeks and the budgets the planner accepts |
| `POST /plan` | **The best plan for a budget**, compared with the current plan at the same budget |
| `POST /plan/weekly` | The best plan week by week |
| `POST /simulate` | What if: the result of your own spend plan |
| `GET /budget-curve` | Sales from ads for budgets from 50% to 150% of the current one |

Example:

```bash
curl -X POST http://127.0.0.1:8000/plan -H "Content-Type: application/json" -d '{"budget_cr": 100, "max_change_pct": 25}'
```

The answers of `/channels`, `/behaviour`, `/plan` and `/simulate` have two lists: `channels` (Google Ads is one channel) and `media` (the 9 inputs of the model). `/response-curves/google_ads` gives the curve of Google Ads.

`media` is one of: `google_shopping`, `google_pmax`, `meta_facebook`, `meta_instagram`, `google_search`, `google_display_video`, `tv`, `outdoor`, `sampling`.

## Good to know

- Money is in ₹ crore for 52 weeks (`/response-curves` in ₹ lakh a week, `/plan/weekly` in rupees). Sales are net sales, not profit.
- A request that cannot be planned gets status 422 with the reason, for example a budget outside 50–150% of the current one.
- The data of TV, Outdoor and Sampling was created for this project. They keep their share unless `include_synthetic` is true.
- `ALLOWED_ORIGINS` (environment variable, comma separated) limits which websites may call the API; the default allows all. There is no login, so do not add private data.
