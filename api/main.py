"""Phase 6 API: the Aquaveil media mix model and the spend planner as a web service (FastAPI).

Run:   make api   (uvicorn api.main:app --reload)
Open:  http://127.0.0.1:8000       (the dashboard, after "make site")
       http://127.0.0.1:8000/docs  (try every endpoint in the browser)

It uses only models/response_aquaveil_india.npz and the result tables in docs/model/, so it starts in seconds and does
not need PyMC. Money goes in and out in ₹ crore for 52 weeks unless a name says otherwise.
"""
import json
import mimetypes
import os
import sys
import time
from collections import deque
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src" / "planner"), str(ROOT / "src" / "mlops")]
from planner import BUDGET_RANGE, CR, MAX_CHANGE, Plan, PlanError, Planner, channel_groups  # noqa: E402
from response import RESPONSE_FILE  # noqa: E402
import registry  # noqa: E402

RESULTS, MLOPS = ROOT / "docs" / "model", ROOT / "docs" / "mlops"
Media = Literal["google_shopping", "google_pmax", "meta_facebook", "meta_instagram", "google_search",
                "google_display_video", "tv", "outdoor", "sampling"]
Channel = Literal["google_ads", "google_shopping", "google_pmax", "meta_facebook", "meta_instagram", "google_search",
                  "google_display_video", "tv", "outdoor", "sampling"]
NOTE = ("Sales are net sales, not profit. Google Ads = Shopping ads, Search ads and the PMax campaign together. "
        "The data of TV, Outdoor and Sampling was created for this project.")

app = FastAPI(title="Aquaveil MMM API", version="1.0.0",
              description="Contribution, ROI and response curves of each media input, and the best spend plan for a budget. " + NOTE)
app.add_middleware(CORSMiddleware, allow_origins=os.getenv("ALLOWED_ORIGINS", "*").split(","), allow_methods=["GET", "POST"],
                   allow_headers=["Content-Type"])


class PlanRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"budget_cr": 112, "max_change_pct": 50}})
    budget_cr: float | None = Field(None, gt=0, allow_inf_nan=False, description="Total budget for 52 weeks, ₹ crore (empty = current budget)")
    max_change_pct: float = Field(MAX_CHANGE * 100, ge=0, le=100, description="Largest change of each media input, %")
    include_synthetic: bool = Field(False, description="Let TV, Outdoor and Sampling change too")
    fixed: list[Media] = Field(default_factory=list, description="Media inputs that must keep their share")


class SimulateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", json_schema_extra={"example": {"spend_cr": {"google_shopping": 35, "meta_instagram": 12}}})
    spend_cr: dict[Media, float] = Field(min_length=1, description="Spend for 52 weeks, ₹ crore; inputs left out keep their current spend")


@lru_cache(maxsize=1)
def planner() -> Planner:
    """The planner with the live model. A model file that is not the one in the registry is refused (WrongModel)."""
    entry, p = registry.verify(RESPONSE_FILE), Planner()
    p.version = entry["version"]
    return p


STARTED, SERVICE, TIMES = datetime.now(timezone.utc), {"requests": 0, "errors": 0}, deque(maxlen=1000)


@app.middleware("http")
async def count(request: Request, call_next):
    """Count the calls of the API (not the files of the dashboard) and how long they take. Kept in memory only."""
    start, ok = time.perf_counter(), False
    try:
        response = await call_next(request)
        ok = response.status_code < 500
        return response
    finally:
        if getattr(request.scope.get("endpoint"), "__module__", "") == __name__ and request.url.path != "/health":
            SERVICE["requests"] += 1
            SERVICE["errors"] += not ok
            TIMES.append((time.perf_counter() - start) * 1000)


def rows(d: pd.DataFrame, digits: int = 3) -> list[dict]:
    return d.round(digits).to_dict("records")


def rounded(x, digits: int = 3):
    return {k: rounded(v, digits) for k, v in x.items()} if isinstance(x, dict) else round(x, digits)


def answer(plan: Plan) -> dict:
    totals = rounded(plan.totals())
    # 100 equally likely results of the gain, from bad to good (the bubbles of the dashboard, after "make site")
    totals["gain_100_cr"] = np.percentile(plan.gain / CR, np.arange(0.5, 100)).round(1).tolist()
    table = lambda p: rows(p.table().rename(columns={"change_%": "change_pct"}))
    return {"totals": totals, "channels": table(plan.by_channel()), "media": table(plan), "notes": plan.notes + [NOTE]}


@app.exception_handler(PlanError)
def plan_error(_: Request, error: PlanError) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(error)})


@app.exception_handler(registry.WrongModel)
def wrong_model(_: Request, error: registry.WrongModel) -> JSONResponse:
    return JSONResponse(status_code=503, content={"detail": f"{error} The API does not use it."})


@app.get("/health", tags=["service"])
def health() -> dict:
    """Is the service running, and which model does it use?"""
    p = planner()
    return {"status": "ok", "model_version": p.version, "media_inputs": len(p.r.media), "draws": len(p.r.alpha),
            "trained_until": f"{p.r.weeks[p.r.n_train - 1] + pd.Timedelta(days=6):%Y-%m-%d}"}


@app.get("/monitoring", tags=["service"])
def monitoring() -> dict:
    """Is the model still good? The last monitoring report, all model versions, the last training run, and the use of this API."""
    planner()                                                                       # 503 when the model file is wrong
    load = lambda path: json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
    models = [{k: m[k] for k in ("version", "status", "date", "note", "metrics")} for m in registry.read()["models"]]
    return {"report": load(MLOPS / "monitoring.json"), "models": models, "live": registry.live()["version"], "pipeline": load(MLOPS / "pipeline_run.json"),
            "service": {"running_since": f"{STARTED:%Y-%m-%dT%H:%M:%SZ}", **SERVICE,
                        "slowest_5_pct_ms": round(float(np.percentile(TIMES, 95)), 1) if TIMES else None}}


@app.get("/model", tags=["model"])
def model() -> dict:
    """Accuracy of the model, and its forecast for the 12 test weeks."""
    acc = pd.read_csv(RESULTS / "accuracy.csv").set_index("data")
    back = pd.read_csv(RESULTS / "backtest_summary.csv").set_index("forecast")
    column = next(c for c in acc.columns if c.upper().startswith("MAPE"))
    return {"accuracy": {k: rounded(v) for k, v in acc.to_dict("index").items()},
            "test_mape_pct": round(float(acc.loc[acc.index.str.startswith("holdout"), column].iloc[0]), 1),
            "backtest": {k: rounded(v) for k, v in back.to_dict("index").items()},
            "test_forecast": rows(pd.read_csv(RESULTS / "holdout_forecast.csv").rename(columns={"error_%": "error_pct"}))}


@app.get("/channels", tags=["model"])
def channels() -> dict:
    """Spend, sales added and ROI in the training weeks, with 90% ranges: for each channel (Google Ads is one channel) and
    for each media input of the model."""
    return {"channels": rows(planner().channels(grouped=True)), "media": rows(planner().channels()), "note": NOTE}


@app.get("/response-curves/{media}", tags=["model"])
def response_curve(media: Channel) -> dict:
    """Weekly sales at each weekly spend (₹ lakh), with the 90% range. seen_in_training = the model learnt from this level."""
    d = planner().response_curve(media)
    d[["weekly_spend", "weekly_sales", "low_90", "high_90"]] /= 1e5
    p = planner()
    name, i = next((l, i) for m, l, i in channel_groups(p.r.media, p.r.labels) + [(m, l, [k]) for k, (m, l) in enumerate(zip(p.r.media, p.r.labels))] if m == media)
    return {"media": media, "label": name, "synthetic": bool(p.r.synthetic[i].all()), "unit": "₹ lakh a week",
            "current_weekly_spend": round(float(p.last_year[i].sum()) / 52 / 1e5, 2), "curve": rows(d, 2)}


@app.get("/behaviour", tags=["model"])
def behaviour() -> dict:
    """Carry-over and saturation of each media input: how much of an ad's effect comes in each week, and how close to its
    limit each input is in an average week of the last 52 weeks. With 90% ranges."""
    p = planner()
    r, weights = p.r, p.r.weights()                                                 # (draws, media, 8 weeks)
    e = np.exp(-r.lam * (p.last_year / 52 / r.channel_scale))
    full = (1 - e) / (1 + e)                                                         # share of the largest effect, (draws, media)
    band = lambda x, name: {name: x.mean(0), f"{name}_low_90": np.percentile(x, 5, axis=0), f"{name}_high_90": np.percentile(x, 95, axis=0)}

    def table(groups) -> list[dict]:
        """A channel with several inputs: the carry-over weighted by their sales, the fullness by their largest effect."""
        limit = [r.beta[:, i].sum(1) for _, _, i in groups]
        level = np.stack([(full * r.beta)[:, i].sum(1) / m for (_, _, i), m in zip(groups, limit)], 1)
        weeks = np.stack([np.einsum("dm,dml->dl", (full * r.beta)[:, i], weights[:, i]) / (full * r.beta)[:, i].sum(1)[:, None] for _, _, i in groups], 1)
        out = rows(pd.DataFrame({"media": [m for m, _, _ in groups], "label": [l for _, l, _ in groups], "synthetic": [bool(r.synthetic[i].all()) for _, _, i in groups],
                                 **band((1 - weeks[:, :, 0]) * 100, "after_first_week_pct"), **band(level * 100, "full_pct")}), 1)
        for k, row in enumerate(out):
            row["effect_by_week_pct"] = (weeks[:, k].mean(0) * 100).round(1).tolist()
        return out

    return {"channels": table(channel_groups(r.media, r.labels)), "media": table([(m, l, [i]) for i, (m, l) in enumerate(zip(r.media, r.labels))]), "note": NOTE}


@app.get("/history", tags=["model"])
def history() -> dict:
    """Weekly net sales and spend of each media input, ₹ crore (182 weeks)."""
    r = planner().r
    d = pd.DataFrame(r.spend / CR, columns=r.media)
    d.insert(0, "week_start_date", r.weeks.strftime("%Y-%m-%d"))
    d.insert(1, "net_sales", r.sales / CR)
    return {"weeks": rows(d, 4)}


@app.get("/current-plan", tags=["planner"])
def current_plan() -> dict:
    """The current plan: the spend of the last 52 weeks, and the budgets the planner accepts."""
    p = planner()
    return {"budget_cr": round(p.budget / CR, 2), "smallest_budget_cr": round(p.budget * BUDGET_RANGE[0] / CR, 2),
            "largest_budget_cr": round(p.budget * BUDGET_RANGE[1] / CR, 2),
            "spend_cr": {m: round(float(s) / CR, 3) for m, s in zip(p.r.media, p.last_year)}}


@app.post("/plan", tags=["planner"])
def plan(q: PlanRequest) -> dict:
    """The best plan for a budget, compared with the current plan at the same budget."""
    return answer(planner().recommend(None if q.budget_cr is None else q.budget_cr * CR, q.max_change_pct / 100, q.include_synthetic, q.fixed))


@app.post("/plan/weekly", tags=["planner"])
def plan_weekly(q: PlanRequest) -> dict:
    """The best plan week by week, in rupees."""
    p = planner()
    best = p.recommend(None if q.budget_cr is None else q.budget_cr * CR, q.max_change_pct / 100, q.include_synthetic, q.fixed)
    return {"weeks": p.weekly_plan(best).to_dict("records")}


@app.post("/simulate", tags=["planner"])
def simulate(q: SimulateRequest) -> dict:
    """What if we spend these amounts? Compared with the current plan at the same total budget."""
    return answer(planner().simulate({k: v * CR for k, v in q.spend_cr.items()}))


@lru_cache(maxsize=32)
def _budget_curve(max_change_pct: float, include_synthetic: bool) -> tuple:
    return tuple(rows(planner().budget_curve(max_change=max_change_pct / 100, include_synthetic=include_synthetic), 2))


@app.get("/budget-curve", tags=["planner"])
def budget_curve(max_change_pct: float = MAX_CHANGE * 100, include_synthetic: bool = False) -> dict:
    """Sales from ads for total budgets from 50% to 150% of the current one."""
    if not 0 <= max_change_pct <= 100:
        raise HTTPException(422, "max_change_pct must be between 0 and 100")
    return {"points": list(_budget_curve(max_change_pct, include_synthetic)), "note": NOTE}


# The dashboard: "npm run build" writes the Next.js site to dashboard/out, and it is served at the same address.
# It stays last, so the endpoints above win.
SITE = Path(os.getenv("DASHBOARD_DIR", ROOT / "dashboard" / "out"))
NOT_BUILT = """<!doctype html><html lang="en"><title>Aquaveil API</title><body style="font:18px/1.6 sans-serif;max-width:40em;margin:3em auto;padding:0 1em">
<h1>The API is running. The dashboard is not built yet.</h1><p>Build it once in the project folder (Node.js 20.9 or newer), then start the API again:</p>
<pre style="background:#eff8fa;padding:1em">cd dashboard\nnpm ci\nnpm run build</pre><p>The API itself: <a href="/docs">/docs</a></p></body></html>"""


class Dashboard(StaticFiles):
    def file_response(self, full_path, *args, **kwargs):
        response = super().file_response(full_path, *args, **kwargs)
        fixed = f"{os.sep}_next{os.sep}static{os.sep}" in str(full_path)      # these names change with their content
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable" if fixed else "no-cache"
        return response


mimetypes.add_type("text/javascript", ".js")   # some Windows computers call .js files plain text, and then browsers refuse them
if (SITE / "index.html").exists():
    app.mount("/", Dashboard(directory=SITE, html=True), name="dashboard")
else:
    @app.get("/", include_in_schema=False)
    def not_built() -> HTMLResponse:
        return HTMLResponse(NOT_BUILT, status_code=503)
