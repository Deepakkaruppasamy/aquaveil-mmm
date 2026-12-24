# Dashboard (Phase 6)

A website with the results of the media mix model and the budget planner. It is plain HTML, CSS and JavaScript, so nothing has to be built. The API serves it.

## Run it

From the repository folder:

```bash
pip install -r api/requirements.txt
python -m uvicorn api.main:app
```

Open http://127.0.0.1:8000. It works offline: the fonts and the 3D library are in this folder.

## Pages

| Page | What it shows | Where the numbers come from |
|---|---|---|
| Home | The project in one page. The bottles hold the ad budget, and the plan is poured from one to another | API |
| Overview | The answer, the four project goals, where the sales come from | API, `data/insights.json` |
| Sales data | The 10 EDA insights, with the same topics and chart types as `docs/eda/` | `data/insights.json` |
| Channel results | ROI with 90% ranges, response curves, accuracy, comparison with simple guesses and with the lift test | API |
| Plan a budget | **The best split for any total from ₹57 to ₹168 crore**, compared with the current split, its uncertainty, the weekly plan (CSV download) | API (`/plan`, `/plan/weekly`, `/budget-curve`) |
| How it works | The method, real and synthetic data, all data and model checks, limits | `data/insights.json` |

## Files

| File | What it does |
|---|---|
| `index.html`, `css/style.css` | The page and the design |
| `js/main.js` | Chooses the page from the address, menu, API status |
| `js/pages/` | One file for each page |
| `js/charts.js` | The flat charts (SVG) |
| `js/bottles.js`, `js/towers.js` | The 3D bottles and the 3D tower charts (three.js) |
| `js/lib.js`, `js/bubbles.js` | Numbers, API calls, small movements |
| `js/config.js` | Address of the API, if the dashboard is hosted somewhere else |
| `data/insights.json` | Written by `python src/dashboard/export_data.py` (`make dashboard-data`). Run it again after a change in the data, the EDA or the model |

## Design rules

- Lemon green = you can press or drag it.
- Stripes and * = synthetic data (TV, Outdoor, Sampling).
- PMax is a campaign type, not a channel. It is grey, and it is left out of the channel charts of the EDA.
- Every estimate is shown with its 90% range.
- Every chart has its numbers in a table. Movement stops for people who turned it off on their computer, and without 3D graphics plain bars are shown.

## Licences

three.js: MIT (`vendor/three-LICENSE.txt`). Fonts Baloo 2 and Mukta: SIL Open Font License (`fonts/`).
