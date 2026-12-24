"""Phase 6: the small response file, the planner and the API."""
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "src" / "planner")]
from planner import CR, PlanError, Planner  # noqa: E402


@pytest.fixture(scope="module")
def p():
    return Planner()


@pytest.fixture(scope="module")
def client():
    pytest.importorskip("fastapi")
    pytest.importorskip("httpx")
    from fastapi.testclient import TestClient

    from api.main import app
    return TestClient(app)


def test_same_roi_as_the_model_report(p):
    report = pd.read_csv(ROOT / "docs" / "model" / "channel_roi.csv")
    ours = p.channels()
    assert list(ours["label"]) == list(report["channel"])
    for a, b in (("roi", "roi"), ("roi_low_90", "roi_low_90"), ("roi_high_90", "roi_high_90"), ("sales_cr", "contribution_cr")):
        np.testing.assert_allclose(ours[a], report[b], atol=0.002)


def test_spend_and_sales_match_the_dataset(p):
    f = pd.read_csv(ROOT / "data" / "processed" / "aquaveil_india" / "features" / "features.csv")
    np.testing.assert_allclose(p.r.spend, f[[f"spend_{m}" for m in p.r.media]])
    np.testing.assert_allclose(p.r.sales, f["net_sales"])


def test_plan_keeps_the_budget_and_the_limits(p):
    for scale in (0.5, 0.8, 1.0, 1.5):
        plan = p.recommend(scale * p.budget, max_change=0.3)
        assert plan.plan_spend.sum() == pytest.approx(scale * p.budget, rel=1e-9)
        assert plan.current_spend.sum() == pytest.approx(scale * p.budget, rel=1e-9)
        change = plan.plan_spend / plan.current_spend - 1
        assert (np.abs(change) <= 0.3 + 1e-9).all()
        np.testing.assert_allclose(change[p.r.synthetic], 0, atol=1e-9)          # TV, Outdoor, Sampling keep their share


def test_no_other_allowed_plan_is_better(p):
    best = p.recommend().plan_sales.sum(1).mean()
    rng, online = np.random.default_rng(1), np.flatnonzero(~p.r.synthetic)
    tried = 0
    while tried < 60:
        m = np.ones(len(p.r.media))
        m[online] = rng.uniform(0.5, 1.5, len(online))
        i = rng.choice(online)                                                    # this input takes what is left
        m[i] += (p.budget - m @ p.last_year) / p.last_year[i]
        if 0.5 <= m[i] <= 1.5:
            tried += 1
            assert p.r.plan_sales(p.pattern * m).sum(1).mean() <= best * 1.0001


def test_safer_plan_is_better_when_things_go_wrong(p):
    best, safe = p.recommend(), p.recommend(goal="safe")
    worse_half = lambda plan: np.sort(plan.gain)[: len(plan.gain) // 2].mean()
    assert worse_half(safe) > max(0, worse_half(best))
    assert safe.gain.mean() < best.gain.mean()
    assert safe.plan_spend.sum() == pytest.approx(p.budget, rel=1e-9)
    assert (np.abs(safe.plan_spend / safe.current_spend - 1) <= 0.5 + 1e-9).all()


def test_no_change_allowed_gives_the_current_plan(p):
    plan = p.recommend(max_change=0)
    np.testing.assert_allclose(plan.gain, 0, atol=1)
    assert plan.totals()["chance_plan_is_better"] == 0


def test_simulating_the_recommended_plan_gives_the_same_result(p):
    best = p.recommend()
    again = p.simulate(dict(zip(p.r.media, best.plan_spend)))
    assert again.gain.mean() == pytest.approx(best.gain.mean(), rel=1e-6)


def test_weekly_plan_adds_up(p):
    best = p.recommend()
    w = p.weekly_plan(best)
    assert len(w) == 52 and w["week_start_date"].iloc[0] == "2024-05-20"
    np.testing.assert_allclose(w[p.r.media].sum(), best.plan_spend, atol=52)


def test_bad_requests_are_refused(p):
    with pytest.raises(PlanError):
        p.recommend(10 * p.budget)
    with pytest.raises(PlanError):
        p.recommend(fixed=["radio"])
    with pytest.raises(PlanError):
        p.simulate({"tv": -1})
    with pytest.raises(PlanError):
        p.recommend(float("nan"))


def test_api_answers(client, p):
    assert client.get("/health").json()["status"] == "ok"
    assert len(client.get("/channels").json()["media"]) == 9
    assert client.get("/model").json()["test_mape_pct"] <= 10
    assert len(client.get("/history").json()["weeks"]) == 182
    assert len(client.get("/response-curves/google_pmax").json()["curve"]) == 41
    assert len(client.get("/budget-curve").json()["points"]) == 11
    now = client.get("/current-plan").json()
    assert now["budget_cr"] == pytest.approx(p.budget / CR, abs=0.01)


def test_api_plan_and_simulate(client, p):
    a = client.post("/plan", json={}).json()
    assert a["totals"]["gain_cr"]["mean"] == pytest.approx(p.recommend().gain.mean() / CR, abs=0.001)
    assert a["totals"]["gain_cr"]["low_90"] < a["totals"]["gain_cr"]["mean"] < a["totals"]["gain_cr"]["high_90"]
    assert len(client.post("/plan/weekly", json={"budget_cr": 100}).json()["weeks"]) == 52
    safe = client.post("/plan", json={"goal": "safe"}).json()
    assert safe["totals"]["chance_plan_is_better"] > a["totals"]["chance_plan_is_better"]
    b = client.post("/simulate", json={"spend_cr": {"meta_instagram": 12}})
    assert b.status_code == 200 and len(b.json()["media"]) == 9


def test_api_refuses_bad_input(client):
    for path, body in (("/plan", {"budget_cr": 5000}), ("/plan", {"budget_cr": -1}), ("/plan", {"fixed": ["radio"]}),
                       ("/plan", {"max_change_pct": 200}), ("/plan", {"goal": "luck"}), ("/plan", {"budgt": 100}), ("/simulate", {"spend_cr": {}}),
                       ("/simulate", {"spend_cr": {"tv": -2}})):
        r = client.post(path, json=body)
        assert r.status_code == 422 and r.json()["detail"], (path, body)
    assert client.get("/response-curves/radio").status_code == 422
    assert client.get("/budget-curve?max_change_pct=300").status_code == 422
