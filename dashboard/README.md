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
| Home | The case study as one story. The bottles stay on the screen while you scroll, and their meaning changes: ad spend, claimed sales, real effect, return, recommended split | API, `data/insights.json` |
| Summary | The six questions of the marketing head, each with its answer | API |
| What each channel adds | What made the sales of any week (base, season, sale weeks, festivals, price, shops, competitors, ads), sales with and without ads | API, `docs/model/weekly_contributions.csv` |
| Return on ₹1 | ROI with 90% ranges, and the lift test | API (`/channels`) |
| Carry-over and saturation | How long an ad works, how full each channel is, response curves with a spend slider | API (`/behaviour`, `/response-curves`) |
| Plan next year | **The best split for any total from ₹57 to ₹168 crore**, 100 possible results, the weekly plan (CSV download) | API (`/plan`, `/plan/weekly`, `/budget-curve`) |
| Try your own split | Type an amount for each media input: the expected sales, compared with the current split, and the recommended split of the same total | API (`/simulate`, `/plan`) |
| Can we trust it? | The four goals, accuracy, simple guesses, tests of the plan, all checks, limits | API, `data/insights.json` |
| Sales data (EDA) | The 10 EDA insights, with the same topics and chart types as `docs/eda/` | `data/insights.json` |
| Architecture | The parts of the project as boxes on water pipes, with a tour that follows the data | `data/architecture.json` |
| How it was built | The seven objectives, the method, real and synthetic data, data checks | `data/insights.json` |

## Files

| File | What it does |
|---|---|
| `index.html`, `css/style.css` | The page and the design |
| `js/main.js` | Chooses the page from the address, menu, API status |
| `js/pages/` | One file for each page |
| `js/charts.js` | The flat charts (SVG) |
| `js/bottles.js`, `js/towers.js` | The 3D bottles and the 3D tower charts (three.js) |
| `js/parts.js` | The 100 bubbles, the week explorer and the carry-over drops |
| `js/lib.js`, `js/bubbles.js` | Numbers, API calls, small movements |
| `js/config.js` | Address of the API, if the dashboard is hosted somewhere else |
| `data/architecture.json` | The parts and pipes of the architecture. It also makes `docs/architecture/` with `python src/architecture/draw_architecture.py` (`make architecture`) |
| `data/insights.json` | Written by `python src/dashboard/export_data.py` (`make dashboard-data`). Run it again after a change in the data, the EDA or the model |

## Design rules

- Lemon green = you can press or drag it.
- Stripes and * = synthetic data (TV, Outdoor, Sampling).
- PMax is a campaign type, not a channel. It is grey, and it is left out of the channel charts of the EDA.
- Every estimate is shown with its 90% range.
- Every chart has its numbers in a table. Movement stops for people who turned it off on their computer, and without 3D graphics plain bars are shown.

## Licences

three.js: MIT (`vendor/three-LICENSE.txt`). Fonts Baloo 2 and Mukta: SIL Open Font License (`fonts/`).
