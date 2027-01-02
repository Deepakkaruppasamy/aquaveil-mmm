"""Phase 6, MLOps: the registry, the monitoring, the pipeline and the Docker files."""
import copy
import importlib.util
import json
import re
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "mlops"))
import monitor  # noqa: E402
import registry  # noqa: E402
import run_pipeline  # noqa: E402


def test_the_model_files_are_the_live_version():
    for name in (registry.FULL, registry.SMALL):
        assert registry.verify(registry.MODELS / name)["version"] == registry.read()["live"]
    assert registry.live()["data"]["sha256"] == registry.sha256(registry.FEATURES, text=True)
    assert [m["status"] for m in registry.read()["models"]].count("live") == 1


def test_the_registry_agrees_with_the_evaluation():
    acc = pd.read_csv(registry.DOCS / "accuracy.csv", index_col="data")
    assert registry.live()["metrics"]["test_mape"] == pytest.approx(acc.loc["holdout: last 12 weeks", "MAPE_%"], abs=0.01)
    roi = pd.read_csv(registry.DOCS / "channel_roi.csv").query("data == 'real'")["roi"].tolist()
    assert [v[0] for v in registry.live()["roi"].values()] == pytest.approx(roi, abs=0.01)


def test_the_model_card_is_about_the_live_model():
    card = (registry.DOCS / "model_card.md").read_text(encoding="utf-8")
    assert f"| **Version** | {registry.live()['version']}, live" in card
    status = json.loads((ROOT / "docs" / "mlops" / "monitoring.json").read_text(encoding="utf-8"))["status"]
    assert f"| **Monitoring** | {status}" in card
    groups = pd.read_csv(registry.DOCS / "accuracy_by_group.csv")
    for g in groups.itertuples(index=False):
        assert f"| {g.weeks} | {g[2]:.1f}% |" in card, g.group


def test_the_season_test_is_in_the_model_card_and_the_dashboard():
    t = pd.read_csv(registry.DOCS / "season_test.csv").set_index("version")
    assert (t["media_share_%"] + t["non_media_share_%"]).round(6).eq(100).all() and t["max_rhat"].max() <= 1.01
    live = pd.read_csv(ROOT / "docs/model/weekly_contributions.csv")                          # the live model itself
    ads = live.filter(regex="^(google|meta|tv|outdoor|sampling)").to_numpy().sum() / live["model"].sum() * 100
    assert t.loc["current", "media_share_%"] == pytest.approx(ads, abs=1.5)
    card = (registry.DOCS / "model_card.md").read_text(encoding="utf-8")
    order = ["current", "sales_only", "original"]
    assert "| **Sales from non-media** | " + " | ".join(f"**{t.loc[v, 'non_media_share_%']:.0f}%**" for v in order) + " |" in card
    shown = json.loads((ROOT / "dashboard" / "data" / "insights.json").read_text(encoding="utf-8"))["season_test"]
    assert [(s["version"], s["media_pct"]) for s in shown] == [(v, t.loc[v, "media_share_%"]) for v in order]


def test_the_results_of_version_1_agree_with_the_registry():
    old = json.loads((registry.DOCS / "version_1_results.json").read_text(encoding="utf-8"))
    entry = next(m for m in registry.read()["models"] if m["version"] == old["version"])
    assert (old["date"], old["test_mape"], old["meta_roi"]) == (entry["date"], entry["metrics"]["test_mape"], entry["metrics"]["meta_roi"])


def test_another_model_file_is_refused(tmp_path):
    other = tmp_path / registry.SMALL
    other.write_bytes(b"not the model")
    with pytest.raises(registry.WrongModel):
        registry.verify(other)
    with pytest.raises(registry.WrongModel):
        registry.verify(registry.MODELS / registry.SMALL, tmp_path / "no_registry.json")


def test_windows_line_ends_do_not_change_the_fingerprint(tmp_path):
    a, b = tmp_path / "a.csv", tmp_path / "b.csv"
    a.write_bytes(b"x,y\n1,2\n")
    b.write_bytes(b"x,y\r\n1,2\r\n")
    assert registry.sha256(a, text=True) == registry.sha256(b, text=True)


def test_the_api_does_not_serve_a_wrong_model(monkeypatch):
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api import main

    def wrong(_):
        raise registry.WrongModel("wrong file.")

    monkeypatch.setattr(main.registry, "verify", wrong)
    main.planner.cache_clear()
    try:
        client = TestClient(main.app)
        assert client.get("/health").status_code == 503            # Docker then says "unhealthy"
        assert client.post("/plan", json={}).status_code == 503
    finally:
        main.planner.cache_clear()


def test_monitoring_endpoint():
    pytest.importorskip("fastapi")
    from fastapi.testclient import TestClient

    from api.main import app
    client = TestClient(app)
    before = client.get("/monitoring").json()
    assert before["report"]["model_version"] == before["live"] == client.get("/health").json()["model_version"]
    client.get("/channels")
    assert client.get("/monitoring").json()["service"]["requests"] >= before["service"]["requests"] + 1


@pytest.fixture
def weeks():
    return pd.read_csv(monitor.FEATURES), pd.read_csv(monitor.DOCS / "holdout_forecast.csv"), registry.live()


def test_the_saved_monitoring_report_is_up_to_date(weeks):
    saved = json.loads((monitor.OUT / "monitoring.json").read_text(encoding="utf-8"))
    now = json.loads(json.dumps(monitor.report(*weeks)))
    assert saved["status"] == now["status"] and saved["checks"] == now["checks"]


def test_a_market_change_asks_for_a_new_training(weeks):
    features, forecast, model = weeks
    forecast = forecast.assign(actual_cr=forecast["actual_cr"] * 1.4)                      # sales jump by 40%
    r = monitor.report(features, forecast, model)
    assert r["status"] == monitor.RETRAIN and "forecast error" in r["summary"]


def test_one_quarter_of_new_weeks_asks_for_a_new_training(weeks):
    features, forecast, model = weeks
    model = copy.deepcopy(model)
    model["data"]["training_weeks"] -= 1
    assert monitor.report(features, forecast, model)["status"] == monitor.RETRAIN


def test_drift_sees_a_change_and_stays_quiet_without_one():
    rng = np.random.default_rng(1)
    usual = pd.DataFrame({c: rng.normal(100, 10, 170) for c in monitor.INPUTS})
    same, more = usual.tail(12), usual.tail(12).assign(spend_google_pmax=300.0)
    assert all(r["status"] == monitor.OK for r in monitor.drift(usual, same))
    assert [r["input"] for r in monitor.drift(usual, more) if r["status"] != monitor.OK] == ["PMax (campaign) spend"]


def test_a_new_model_must_be_close_to_the_live_one():
    old = registry.live()
    assert run_pipeline.compare(old, old)["ready"]
    worse, jump = copy.deepcopy(old), copy.deepcopy(old)
    worse["metrics"]["test_mape"] = 9.5
    jump["roi"]["google_shopping"][0] = 40.0
    assert not run_pipeline.compare(worse, old)["ready"] and not run_pipeline.compare(jump, old)["ready"]


def test_promote_needs_a_checked_candidate(tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "CANDIDATE", tmp_path)
    with pytest.raises(SystemExit):
        registry.promote()
    (tmp_path / "comparison.json").write_text('{"ready": false}')
    with pytest.raises(SystemExit):
        registry.promote()


def test_every_pipeline_step_exists():
    for _, script, _ in [*run_pipeline.TRAIN, *run_pipeline.AFTER]:
        assert (ROOT / script).exists(), script


def test_docker_files_and_checks_on_github():
    yaml = pytest.importorskip("yaml")
    compose = yaml.safe_load((ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    assert set(compose["services"]) == {"app", "pipeline", "monitor", "tests", "mlflow"}
    assert "profiles" not in compose["services"]["app"]                                     # "docker compose up" starts only the app
    for file in (ROOT / ".github" / "workflows").glob("*.yml"):
        text = file.read_text(encoding="utf-8")
        assert yaml.safe_load(text)["jobs"]
        for script in re.findall(r"python ((?:src|scripts)/\S+\.py)", text):
            assert (ROOT / script).exists(), script


def test_mlflow_gets_every_model():
    spec = importlib.util.spec_from_file_location("track", ROOT / "src" / "mlops" / "track.py")
    track = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(track)
    runs = track.runs()
    assert {"Linear regression", "Ridge regression"} <= {r["name"] for r in runs}
    assert sum(r["tags"]["kind"] == "main model" for r in runs) == len(registry.read()["models"])
    assert all(f.exists() for r in runs for f in r["files"])
    assert min(runs, key=lambda r: r["metrics"]["meta_roi_gap_to_lift_test"])["tags"]["kind"] == "main model"


def test_promote_makes_the_new_model_the_only_live_one(tmp_path, monkeypatch):
    new, files = tmp_path / "candidate", {registry.FULL: b"full", registry.SMALL: b"small"}
    (new / "docs").mkdir(parents=True)
    (tmp_path / "docs").mkdir()
    entry = copy.deepcopy(registry.live())
    entry = {k: entry[k] for k in ("data", "settings", "packages", "metrics", "roi")} | {"files": {}}
    entry["settings"]["seed"] = 1
    for name, content in files.items():
        (new / name).write_bytes(content)
        entry["files"][name] = {"sha256": registry.sha256(new / name), "bytes": len(content)}
    (new / "entry.json").write_text(json.dumps(entry))
    (new / "comparison.json").write_text('{"ready": true}')
    (new / "docs" / "accuracy.csv").write_text("new")
    registry.write(registry.read(), tmp_path / "registry.json")
    for name, value in {"CANDIDATE": new, "MODELS": tmp_path, "DOCS": tmp_path / "docs"}.items():
        monkeypatch.setattr(registry, name, value)
    read, write, path = registry.read, registry.write, tmp_path / "registry.json"
    monkeypatch.setattr(registry, "read", lambda: read(path))
    monkeypatch.setattr(registry, "write", lambda r: write(r, path))
    version = registry.promote("test")
    models = read(path)["models"]
    assert read(path)["live"] == version == "4.0"
    assert {m["version"]: m["status"] for m in models} == {"4.0": "live", "3.0": "archived", "2.0": "archived", "1.0": "archived"}
    assert (tmp_path / registry.SMALL).read_bytes() == b"small" and (tmp_path / "docs" / "accuracy.csv").read_text() == "new"
