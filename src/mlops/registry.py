"""The model registry: models/registry.json says which model is live, and what is known about every version.

    python src/mlops/registry.py list       every version with its results
    python src/mlops/registry.py check      are the model files on this computer the live version? (exit code 1 if not)
    python src/mlops/registry.py promote    make the new model of the pipeline (models/candidate) the live one

The API checks the small response file against the registry when it starts, and does not serve a file that differs.
Only the standard library is used at the top, because the API image contains this file and no PyMC.
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MODELS, DOCS = ROOT / "models", ROOT / "docs" / "model"
REGISTRY, CANDIDATE = MODELS / "registry.json", MODELS / "candidate"
FULL, SMALL = "mmm_aquaveil_india.nc", "response_aquaveil_india.npz"
FEATURES = ROOT / "data" / "processed" / "aquaveil_india" / "features" / "features.csv"
PACKAGES = ["pymc-marketing", "pymc", "arviz", "numpy", "pandas"]


class WrongModel(RuntimeError):
    """The model file is not the one that the registry describes."""


def sha256(path: Path, text: bool = False) -> str:
    """The fingerprint of a file. text=True ignores Windows line ends, which Git may write into a CSV file."""
    data = Path(path).read_bytes()
    return hashlib.sha256(data.replace(b"\r\n", b"\n") if text else data).hexdigest()


def read(path: Path = REGISTRY) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def live(registry: dict | None = None) -> dict:
    registry = registry or read()
    return next(m for m in registry["models"] if m["version"] == registry["live"])


def verify(path: Path, registry: Path = REGISTRY) -> dict:
    """The entry of the live model, if this file belongs to it. Otherwise WrongModel."""
    if not Path(registry).exists():
        raise WrongModel(f"{Path(registry).name} is missing, so the model file cannot be checked.")
    entry, name = live(read(registry)), Path(path).name
    if entry["files"].get(name, {}).get("sha256") != sha256(path):
        raise WrongModel(f"{name} is not the file of model version {entry['version']}.")
    return entry


def commit() -> str:
    """The Git commit of the code, for the record ("unknown" without Git)."""
    try:
        return subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return os.getenv("AQUAVEIL_COMMIT", "unknown")


def describe(models: Path, docs: Path) -> dict:
    """What a trained model was made from, and how good it is. Read from its files and its evaluation."""
    from importlib.metadata import version

    import numpy as np
    import pandas as pd

    sys.path[:0] = [str(ROOT / "src" / "model"), str(ROOT / "src" / "planner")]
    import mmm_config as c
    from response import ResponseModel

    r, acc = ResponseModel.load(models / SMALL), pd.read_csv(docs / "accuracy.csv", index_col="data")
    train = r.contributions(r.spend[: r.n_train]).sum(axis=1)                         # (draws, media)
    spend, meta = r.spend[: r.n_train].sum(axis=0), [r.media.index(m) for m in c.META]
    last = r.weeks[r.n_train - 1] + pd.Timedelta(days=6)
    rhat = pd.read_csv(docs / "convergence_summary.csv", index_col=0)["r_hat"].max()
    hold = acc.loc["holdout: last 12 weeks"]
    return {
        "data": {"file": FEATURES.relative_to(ROOT).as_posix(), "sha256": sha256(FEATURES, text=True), "weeks": len(r.weeks),
                 "training_weeks": r.n_train, "trained_until": f"{last:%Y-%m-%d}"},
        "settings": {"seed": c.SEED, **{k: v for k, v in c.SAMPLER.items() if k in ("chains", "draws", "tune", "target_accept")},
                     "carry_over_weeks": c.L_MAX, "roi_prior": c.ROI_PRIOR, "trend_changes": c.TREND_CHANGEPOINTS, "trend_sigma": c.CP_SIGMA,
                     "level_correction_weeks": c.LEVEL_CORRECTION_WEEKS, "lift_test": c.CALIBRATE, "inputs": len(c.CHANNELS + c.CONTROLS)},
        "packages": {p: version(p) for p in PACKAGES},
        "metrics": {"test_mape": round(float(hold["MAPE_%"]), 2), "test_coverage_90": round(float(hold["coverage_90_%"]), 1), "rhat": round(float(rhat), 3),
                    "meta_roi": round(float((train[:, meta].sum(axis=1) / spend[meta].sum()).mean()), 2)},
        "roi": {m: [round(float(v), 2) for v in (roi.mean(), np.percentile(roi, 5), np.percentile(roi, 95))]
                for m, roi in ((m, train[:, i] / spend[i]) for i, m in enumerate(r.media)) if not r.synthetic[r.media.index(m)]},
        "files": {f: {"sha256": sha256(models / f), "bytes": (models / f).stat().st_size} for f in (FULL, SMALL)},
    }


def write(registry: dict, path: Path = REGISTRY) -> None:
    Path(path).write_text(json.dumps(registry, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")


def same_recipe(a: dict, b: dict) -> bool:
    """Trained on the same data, with the same settings and packages? Then a new model brings nothing new."""
    return a["data"]["sha256"] == b["data"]["sha256"] and all(a[k] == b[k] for k in ("settings", "packages"))


def promote(note: str = "") -> str:
    """Copy the candidate over the live model and write a new version. The old files stay in the Git history."""
    result = json.loads((CANDIDATE / "comparison.json").read_text(encoding="utf-8")) if (CANDIDATE / "comparison.json").exists() else None
    if not result:
        sys.exit("There is no checked candidate. Run: python src/mlops/run_pipeline.py")
    if not result["ready"]:
        sys.exit("The candidate failed a check, so it cannot become the live model. See models/candidate/comparison.json")
    entry = json.loads((CANDIDATE / "entry.json").read_text(encoding="utf-8"))
    if entry["files"][SMALL]["sha256"] != sha256(CANDIDATE / SMALL) or entry["files"][FULL]["sha256"] != sha256(CANDIDATE / FULL):
        sys.exit("The candidate's files changed after they were checked. Run the pipeline again.")
    registry = read()
    old = live(registry)
    if same_recipe(entry, old):
        sys.exit(f"The candidate has the same data and settings as the live model {old['version']}. Nothing to promote.")
    version = f"{max(int(m['version'].split('.')[0]) for m in registry['models']) + 1}.0"
    for f in (FULL, SMALL):
        shutil.copy2(CANDIDATE / f, MODELS / f)
    for f in (CANDIDATE / "docs").iterdir():
        shutil.copy2(f, DOCS / f.name)
    old["status"] = "archived"
    registry["models"].insert(0, {"version": version, "status": "live", "date": f"{date.today()}", "note": note or "Retrained by the pipeline", "code_commit": commit(), **entry})
    registry["live"] = version
    write(registry)
    print(f"model {version} is live now (before: {old['version']})")
    return version


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else "list"
    if what == "promote":
        promote(" ".join(sys.argv[2:]))
    elif what == "check":
        try:
            for f in (FULL, SMALL):
                print(f"ok: {f} is model version {verify(MODELS / f)['version']}")
        except WrongModel as error:
            sys.exit(f"FAIL: {error}")
        if live()["data"]["sha256"] != sha256(FEATURES, text=True):
            sys.exit("FAIL: the features changed after the live model was trained. Run: python src/mlops/run_pipeline.py")
        print("ok: the features are the ones that the model learnt from")
    elif what == "list":
        print(f"{'version':9}{'status':10}{'date':12}{'test MAPE':>10}{'Meta ROI':>10}  note")
        for m in read()["models"]:
            print(f"{m['version']:9}{m['status']:10}{m['date']:12}{m['metrics']['test_mape']:>9.1f}%{m['metrics']['meta_roi']:>10.2f}  {m['note']}")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
