# Dashboard (Phase 6)

A website with the results of the media mix model and the budget planner. It is built with **Next.js** (React and TypeScript). `npm run build` turns it into plain files, and the Python API serves them, so one address has both the website and the API.

## Run it

You need Python and [Node.js](https://nodejs.org) (the LTS version, 20.9 or newer). Run these lines from the repository folder:

```bash
pip install -r api/requirements.txt
cd dashboard
npm ci
npm run build
cd ..
python -m uvicorn api.main:app
```

Open http://127.0.0.1:8000. The build is needed only once, and again after a change in this folder. With [Docker](../README.md#running-with-docker), Node.js and Python are not needed.

### While you change the website

Keep the API running in one terminal, and start Next.js in a second one:

```bash
cd dashboard
npm run dev
```

Open http://localhost:3000. Every saved change shows at once. `npm run typecheck` finds type mistakes.

## Pages

| Page | Address | What it shows | Where the numbers come from |
|---|---|---|---|
| Home | `/` | The case study as one story. The bottles stay on the screen while you scroll, and their meaning changes: ad spend, effect of the ads, return, recommended split | API, `data/insights.json` |
| Summary | `/summary` | The six questions of the marketing head, each with its answer | API |
| What each channel adds | `/contribution` | What made the sales of any week (base, season, sale weeks, festivals, price, shops, competitors, ads), sales with and without ads | API, `data/insights.json` |
| Return on ₹1 | `/returns` | ROI with 90% ranges, and the lift test | API (`/channels`) |
| Carry-over and saturation | `/response` | How long an ad works, how full each channel is, response curves with a spend slider | API (`/behaviour`, `/response-curves`) |
| Plan next year | `/planner` | **The best split for any total from ₹57 to ₹170 crore**, 100 possible results, the weekly plan (CSV download) | API (`/plan`, `/plan/weekly`, `/budget-curve`) |
| Try your own split | `/try` | Type an amount for each media input: the expected sales, compared with the current split, and the recommended split of the same total | API (`/simulate`, `/plan`) |
| Can we trust it? | `/proof` | The four goals, accuracy, simple guesses, tests of the plan, all checks, limits | API, `data/insights.json` |
| Model health | `/monitor` | Is the model still good? Forecast error, drift, model versions, the last training run | API (`/monitoring`) |
| Sales data (EDA) | `/sales` | Nine EDA insights, with the same topics and chart types as `docs/eda/`. Shopping, Search and PMax are joined to Google Ads | `data/insights.json` |
| Architecture | `/architecture` | The parts of the project as boxes on water pipes, with a tour that follows the data | `data/architecture.json` |
| How it was built | `/project` | The seven objectives, the method, real and synthetic data, data checks | `data/insights.json` |

## Files

| File | What it does |
|---|---|
| `app/page.tsx` | The home page |
| `app/(site)/` | One folder for each other page. The folder name is the address. `layout.tsx` puts the menu around them |
| `app/globals.css`, `app/fonts/` | The design |
| `components/` | React components: the frame with the menu, charts, 3D scenes, tables, the week explorer |
| `lib/api.ts`, `lib/types.ts` | The calls to the API, and the shape of every answer |
| `lib/insights.ts`, `lib/media.ts`, `lib/numbers.ts` | The saved numbers, the names and colours of the media inputs, how numbers are written |
| `lib/drawing/` | The drawing code in JavaScript: charts (SVG), bottles and towers (three.js), bubbles |
| `next.config.ts` | Build settings, and the way to the API while you develop |
| `data/architecture.json` | The parts and pipes of the architecture. It also makes `docs/architecture/` with `python src/architecture/draw_architecture.py` (`make architecture`) |
| `data/insights.json` | Written by `python src/dashboard/export_data.py` (`make dashboard-data`). Run it again after a change in the data, the EDA or the model, and then `npm run build` |

`node_modules/`, `.next/` and `out/` are made on your computer and are not in Git.

If the API is hosted at another address, set it before the build: `NEXT_PUBLIC_API_URL=https://... npm run build`.

## Design rules

- Lemon green = you can press or drag it.
- * = data created for this project (TV, Outdoor, Sampling).
- Google Ads is one channel: Shopping ads, Search ads and the PMax campaign together. The model keeps them apart, because each has its own spend; the tables and the page Return on ₹1 show the three parts.
- Every estimate is shown with its 90% range.
- Every chart has its numbers in a table. Movement stops for people who turned it off on their computer, and without 3D graphics plain bars are shown.

## Licences

Next.js, React and three.js: MIT. Fonts Baloo 2 and Mukta: SIL Open Font License (`app/fonts/`).
