"""The whole training pipeline with one command. It stops at the first step that fails.

    python src/mlops/run_pipeline.py             check the data, train a new model, test it and compare it with the live model
    python src/mlops/run_pipeline.py --promote   the same, and make the new model the live one if every check passes
    python src/mlops/run_pipeline.py --list      show the steps

The new model is trained in models/candidate/ (not in Git). The live model does not change without --promote, because a
person should look at the comparison first: the budget depends on this model.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from datetime import datetime, timezone

from registry import CANDIDATE, ROOT, commit, describe, live, promote, same_recipe

LOGS, REPORT = ROOT / "logs" / "pipeline", ROOT / "docs" / "mlops" / "pipeline_run.json"
HERE = {"AQUAVEIL_MODEL_DIR": str(CANDIDATE), "AQUAVEIL_MODEL_DOCS": str(CANDIDATE / "docs")}
TRAIN = [("Check the data", "src/data/validate_data.py", {}), ("Build the features", "src/features/build_features.py", {}), ("Check the features", "src/features/check_features.py", {}),
         ("Train the model", "src/model/train_mmm.py", HERE), ("Test the model (10 checks)", "src/model/evaluate_mmm.py", HERE), ("Save the small response file", "src/planner/export_response.py", HERE)]
AFTER = [("Split the sales of every week", "src/model/export_contributions.py", {}), ("Compare with the baselines", "src/model/baseline_models.py", {}), ("Make the spend plan", "src/planner/run_planner.py", {}),
         ("Write the dashboard data", "src/dashboard/export_data.py", {}), ("Monitor the model", "src/mlops/monitor.py", {})]
MORE_ERROR = 2.0                                             # the new forecast error may be at most 2 points higher


def compare(new: dict, old: dict) -> dict:
    """May the new model replace the live one? The 10 model checks have passed before this."""
    a, b = old["metrics"], new["metrics"]
    rows = [{"check": "Forecast error is not clearly higher", "live": f"{a['test_mape']:.1f}%", "new": f"{b['test_mape']:.1f}%", "ok": b["test_mape"] <= min(10, a["test_mape"] + MORE_ERROR)}]
    for media, (mid, low, high) in old["roi"].items():       # a return that jumps out of the old range needs a person to look at it
        value = new["roi"][media][0]
        rows.append({"check": f"Return of {media} is inside the live model's 90% range", "live": f"{mid:.2f} ({low:.2f} to {high:.2f})", "new": f"{value:.2f}", "ok": low <= value <= high})
    return {"live_version": old["version"], "ready": all(r["ok"] for r in rows), "rows": rows}


def step(name: str, script: str, env: dict, done: list) -> None:
    folder, file = script.rsplit("/", 1)
    inside = folder == "src/data"                            # the data scripts run from their own folder
    log = LOGS / f"{len(done) + 1:02d}_{file.removesuffix('.py')}.log"
    print(f"{len(done) + 1:2}. {name} ...", end=" ", flush=True)
    t = time.time()
    with open(log, "w", encoding="utf-8") as out:
        code = subprocess.run([sys.executable, file if inside else script], cwd=ROOT / folder if inside else ROOT, stdout=out, stderr=subprocess.STDOUT,
                              env={**os.environ, "PYTHONUTF8": "1", "MPLBACKEND": "Agg", **env}).returncode
    done.append({"step": name, "script": script, "seconds": round(time.time() - t, 1), "ok": code == 0})
    print(f"{'ok' if code == 0 else 'FAILED'} ({done[-1]['seconds']:.0f} s)")
    if code:
        print("\n".join(log.read_text(encoding="utf-8").splitlines()[-25:]))
        raise SystemExit(f"The pipeline stopped at step {len(done)}. The live model has not changed. Full log: {log.relative_to(ROOT)}")


def main() -> None:
    q = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    q.add_argument("--promote", action="store_true", help="make the new model the live one if every check passes")
    q.add_argument("--note", default="", help="why the model was trained again (for the registry)")
    q.add_argument("--list", action="store_true", help="show the steps and stop")
    a = q.parse_args()
    if a.list:
        for i, s in enumerate([*TRAIN, ("Compare with the live model", "src/mlops/run_pipeline.py", {})], 1):
            print(f"{i:2}. {s[0]:34}{s[1]}")
        print("Only with --promote:")
        for s in [("Make the new model the live one", "src/mlops/registry.py", {}), *AFTER]:
            print(f"    {s[0]:34}{s[1]}")
        return
    shutil.rmtree(CANDIDATE, ignore_errors=True)
    shutil.rmtree(LOGS, ignore_errors=True)
    LOGS.mkdir(parents=True)
    (CANDIDATE / "docs").mkdir(parents=True)
    done, run = [], {"started": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"), "code_commit": commit(), "result": "failed"}
    try:
        for s in TRAIN:
            step(*s, done)
        entry = describe(CANDIDATE, CANDIDATE / "docs")
        result = compare(entry, live())
        (CANDIDATE / "entry.json").write_text(json.dumps(entry, indent=2, ensure_ascii=False), encoding="utf-8")
        (CANDIDATE / "comparison.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"\nNew model against the live model {result['live_version']}:")
        for r in result["rows"]:
            print(f"  {'ok  ' if r['ok'] else 'LOOK'} {r['check']}: {r['live']} -> {r['new']}")
        run["comparison"] = result
        if not result["ready"]:
            run["result"] = "not better, live model kept"
            print("The live model stays. Look at the lines marked LOOK first.")
        elif same_recipe(entry, live()):
            run["result"] = f"same data and settings as model {result['live_version']}, live model kept"
            print("The data, the settings and the packages have not changed, so there is no reason to replace the live model.")
        elif not a.promote:
            run["result"] = "ready, waiting for a person"
            print("Every check passed. To make it the live model: python src/mlops/registry.py promote \"why\", then run the steps in --list.")
        else:
            version = promote(a.note)
            for s in AFTER:
                step(*s, done)
            run["result"] = f"model {version} is live"
    finally:
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        run["steps"] = done
        REPORT.write_text(json.dumps(run, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print(f"\n{run['result']}. Report: {REPORT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
