"""Phase 6: the dashboard is served by the API, and its data file is up to date."""
import json
import re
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


def test_the_site_is_served_next_to_the_api(client):
    home = client.get("/")
    assert home.status_code == 200 and "js/main.js" in home.text
    assert client.get("/js/main.js").headers["content-type"].startswith("text/javascript")   # browsers refuse other types
    assert client.get("/health").json()["status"] == "ok"
    assert client.get("/no-such-page").status_code == 404


def test_every_file_a_page_needs_is_there():
    for f in SITE.glob("js/**/*.js"):
        for name in re.findall(r'(?:from|import)\s+"(\.[^"]+)"', f.read_text(encoding="utf-8")):
            assert (f.parent / name).resolve().exists(), f"{f.name} needs {name}"
    for name in re.findall(r"url\((\.\./[^)]+)\)", (SITE / "css" / "style.css").read_text(encoding="utf-8")):
        assert (SITE / "css" / name).resolve().exists(), name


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
