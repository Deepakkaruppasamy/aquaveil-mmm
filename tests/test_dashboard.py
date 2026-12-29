"""Phase 6: the dashboard is served by the API, and its data file is up to date."""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "dashboard"
sys.path[:0] = [str(ROOT), str(ROOT / "src" / "dashboard")]


@pytest.fixture(scope="module")
def client():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from api.main import app
    return TestClient(app)


PAGES = [f.parent.name for f in (SITE / "app" / "(site)").glob("*/page.tsx")]
built = pytest.mark.skipif(not (SITE / "out" / "index.html").exists(), reason="the dashboard is not built (npm run build)")


@built
def test_the_site_is_served_next_to_the_api(client):
    assert client.get("/").status_code == 200
    for page in PAGES:
        assert client.get(f"/{page}/").headers["content-type"].startswith("text/html"), page
    script = next((SITE / "out" / "_next" / "static").rglob("*.js")).relative_to(SITE / "out").as_posix()
    answer = client.get(f"/{script}")
    assert answer.headers["content-type"].startswith("text/javascript") and "immutable" in answer.headers["cache-control"]
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/no-such-page").status_code == 404


def test_the_api_works_before_the_dashboard_is_built():
    pytest.importorskip("fastapi")
    code = "from fastapi.testclient import TestClient; from api.main import app; c = TestClient(app); h = c.get('/'); assert h.status_code == 503 and 'npm run build' in h.text; assert c.get('/health').status_code == 200"
    subprocess.run([sys.executable, "-c", code], cwd=ROOT, env={**os.environ, "DASHBOARD_DIR": "not-built"}, check=True)


def test_every_page_is_in_the_menu():
    menu = re.findall(r'id: "([a-z]+)"', (SITE / "lib" / "pages.ts").read_text(encoding="utf-8"))
    assert sorted(menu) == sorted(PAGES)
    api = {route.split("/")[1] for route in re.findall(r'@app\.(?:get|post)\("([^"]+)"', (ROOT / "api" / "main.py").read_text(encoding="utf-8"))}
    assert not api & set(PAGES)                                                                  # a page never hides an endpoint
    config = (SITE / "next.config.ts").read_text(encoding="utf-8")
    assert all(f'"{name}' in config for name in api if name)                                     # npm run dev finds every endpoint


def test_data_file_is_up_to_date(monkeypatch):
    import export_data
    monkeypatch.setattr(export_data, "OUT", ROOT / "dashboard" / "data" / "_test.json")
    try:
        export_data.main()
        assert json.loads(export_data.OUT.read_text(encoding="utf-8")) == json.loads((SITE / "data" / "insights.json").read_text(encoding="utf-8"))
    finally:
        export_data.OUT.unlink(missing_ok=True)


def test_all_checks_are_in_the_data_file():
    d = json.loads((SITE / "data" / "insights.json").read_text(encoding="utf-8"))
    assert len(d["model_checks"]) == 10 and all(c["result"] == "Pass" for c in d["model_checks"])
    assert sum(r["checks"] for r in d["quality"]["dimensions"]) == d["quality"]["checks"]


def test_the_parts_of_a_week_add_up_to_the_model():
    w = json.loads((SITE / "data" / "insights.json").read_text(encoding="utf-8"))["week_parts"]
    parts = [k for k in w if k not in ("week_start_date", "actual", "model")]
    assert len(parts) == 7 + 9 and len(w["model"]) == 170
    assert all(abs(sum(w[p][i] for p in parts) - total) < 0.1 for i, total in enumerate(w["model"]))


def test_architecture_parts_pipes_and_links():
    a = json.loads((SITE / "data" / "architecture.json").read_text(encoding="utf-8"))
    ids = [p["id"] for p in a["parts"]]
    assert len(ids) == len(set(ids)) and all(start in ids and end in ids for start, end, *_ in a["pipes"])
    assert len({tuple(p["at"]) for p in a["parts"]}) == len(ids)                                # no two boxes in one place
    for p in a["parts"]:
        for name, url in p["links"]:
            assert url[1:] in PAGES if url.startswith("/") else (ROOT / url).exists(), f"{p['name']}: {name}"


def test_own_split_against_the_recommended_split(client):
    now = client.get("/current-plan").json()["spend_cr"]
    own = client.post("/simulate", json={"spend_cr": {**now, "google_shopping": 20, "meta_facebook": 30.4}}).json()["totals"]
    best = client.post("/plan", json={"budget_cr": own["budget_cr"]}).json()["totals"]
    assert abs(own["budget_cr"] - best["budget_cr"]) < 0.01
    assert best["plan_sales_cr"]["mean"] > own["plan_sales_cr"]["mean"]
    assert abs(own["current_sales_cr"]["mean"] - best["current_sales_cr"]["mean"]) < 0.01          # judged against the same split
