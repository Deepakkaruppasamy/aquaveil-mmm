"""Experiment tracking with MLflow: every model with its settings, its results and its reports, next to each other.

    python src/mlops/track.py               log the models that are not in MLflow yet
    python src/mlops/track.py --candidate   also log the new model of the pipeline (models/candidate)
    mlflow ui --backend-store-uri sqlite:///mlflow.db      then open http://127.0.0.1:5000

The results go to mlflow.db and mlartifacts/ in the project folder. They are not in Git: this script makes them again
from the files that are. The 82 MB model stays in models/, and MLflow keeps its fingerprint.
"""
from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pandas as pd

sys.path[:0] = [str(Path(__file__).resolve().parent)]
from registry import CANDIDATE, DOCS, FULL, MODELS, ROOT, SMALL, live, read  # noqa: E402

EXPERIMENT = "aquaveil-media-mix"
HOME = Path(os.getenv("AQUAVEIL_MLFLOW_DIR", ROOT))                          # Docker keeps it in a volume of its own
MAIN = "Bayesian MMM"


def runs(candidate: bool = False) -> list[dict]:
    """One entry for each model: key (never logged twice), name, params, metrics, files, tags."""
    out = []
    table = pd.read_csv(DOCS / "baseline_comparison.csv").merge(pd.read_csv(DOCS / "baseline_checks.csv"), on="model").set_index("model")
    metrics = lambda r: {"test_mape": r["test_12_weeks_MAPE_%"], "backtest_mape": r["backtest_5_windows_MAPE_%"], "training_mape": r["training_MAPE_%"], "meta_roi": r["meta_roi"], "ads_share_pct": r["ads_share_of_sales_%"]}
    now, lift = live(), float(pd.read_csv(ROOT / "data" / "processed" / "lift_evidence.csv").iloc[0]["iroas"])
    data = now["data"]["sha256"][:12]
    for name, file in (("Linear regression", "baseline_linear_regression.joblib"), ("Ridge regression", "baseline_ridge_regression.joblib")):
        out.append({"key": f"{name} {data}", "name": name, "tags": {"kind": "baseline", "data": data}, "params": {"inputs": 28, "training_weeks": now["data"]["training_weeks"]},
                    "metrics": metrics(table.loc[name]), "files": [MODELS / file, DOCS / "baseline_models.md"]})
    for m in reversed(read()["models"]):
        is_live = m["version"] == now["version"]
        out.append({"key": f"{MAIN} {m['version']}", "name": f"{MAIN} {m['version']}", "tags": {"kind": "main model", "version": m["version"], "status": m["status"], "note": m["note"], "full_model_sha256": m["files"][FULL]["sha256"], "data": m.get("data", {}).get("sha256", "")[:12]},
                    "params": {**m.get("settings", {}), **{f"package {k}": v for k, v in m.get("packages", {}).items()}},
                    "metrics": {**m["metrics"], **(metrics(table.loc[MAIN]) if is_live else {})},
                    "files": [MODELS / SMALL, DOCS / "model_evaluation.md", DOCS / "channel_roi.csv", DOCS / "holdout_forecast.csv"] if is_live else []})
    if candidate and (CANDIDATE / "entry.json").exists():
        e = json.loads((CANDIDATE / "entry.json").read_text(encoding="utf-8"))
        out.append({"key": f"candidate {e['files'][SMALL]['sha256'][:12]}", "name": f"{MAIN} candidate", "tags": {"kind": "candidate", "data": e["data"]["sha256"][:12]}, "params": e["settings"], "metrics": e["metrics"],
                    "files": [CANDIDATE / SMALL, CANDIDATE / "comparison.json", CANDIDATE / "docs" / "model_evaluation.md"]})
    for r in out:
        r["metrics"]["meta_roi_gap_to_lift_test"] = abs(r["metrics"]["meta_roi"] - lift)
    return out


def main() -> None:
    os.environ.setdefault("MLFLOW_DISABLE_TELEMETRY", "true")
    import mlflow

    if not os.getenv("MLFLOW_TRACKING_URI"):
        mlflow.set_tracking_uri(f"sqlite:///{(HOME / 'mlflow.db').as_posix()}")
    if mlflow.get_experiment_by_name(EXPERIMENT) is None:
        mlflow.create_experiment(EXPERIMENT, artifact_location=(HOME / "mlartifacts").as_uri())
    mlflow.set_experiment(EXPERIMENT)
    mlflow.set_experiment_tag("mlflow.experimentKind", "custom_model_development")            # open the page for models, not the one for chatbots
    known = set(mlflow.search_runs(experiment_names=[EXPERIMENT]).get("tags.key", []))
    for r in runs("--candidate" in sys.argv):
        if r["key"] in known:
            print(f"already there: {r['name']}")
            continue
        with mlflow.start_run(run_name=r["name"]):
            mlflow.set_tags({"key": r["key"], **r["tags"]})
            mlflow.log_params(r["params"])
            mlflow.log_metrics({k: float(v) for k, v in r["metrics"].items() if pd.notna(v)})
            for f in r["files"]:
                mlflow.log_artifact(str(f))
        print(f"logged: {r['name']}")


if __name__ == "__main__":
    main()
