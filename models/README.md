# models/

| File | What it is |
|---|---|
| `mmm_aquaveil_india.nc` | The fitted Bayesian MMM (PyMC-Marketing `MMM`), about 82 MB |
| `response_aquaveil_india.npz` | The media effects of the same model (all 4,000 draws) with the weekly spend and sales, 387 KB, in normal Git. The planner and the API use only this file. Made by `make export-model`, which checks it against the full model |
| `registry.json` | The model versions: which one is live, its data, settings, results and the fingerprint of its files. The API refuses a file that differs |
| `baseline_linear_regression.joblib` | Main baseline: linear regression on the same 28 inputs, 3 KB. Only for comparison, the planner does not use it |
| `baseline_ridge_regression.joblib` | Second baseline: ridge regression on the same 28 inputs, 3 KB. Only for comparison |

All files are normal Git files, so `git clone` and `git pull` download them. The full model is 166 MB without compression, above GitHub's 100 MB limit. `train_mmm.py` saves it with lossless compression (zlib, inside the NetCDF file): every value stays the same, and `MMM.load` opens it as usual.

## What is in it

The model with its full posterior (4 chains × 1,000 draws after 1,500 tuning steps), the training data (170 weeks) and the in-sample predictions, in NetCDF format. Settings: `src/model/mmm_config.py`; results: [`docs/model/`](../docs/model/).

## Use it

```python
from pymc_marketing.mmm import MMM
mmm = MMM.load("models/mmm_aquaveil_india.nc")
```

`src/model/evaluate_mmm.py`, `backtest_mmm.py`, `recovery_test.py` and `notebooks/03_mmm.ipynb` load it this way. In Google Colab the notebook fits the model itself.

The baselines are scikit-learn pipelines. They need the 28 inputs in the order of `INPUTS` in `src/model/baseline_models.py`:

```python
import joblib
baseline = joblib.load("models/baseline_linear_regression.joblib")
```

`make baselines` trains them again in a few seconds. Results: [`docs/model/baseline_models.md`](../docs/model/baseline_models.md).

## Rebuild it

From the repository folder, after the data and features are built:

```bash
python src/model/train_mmm.py     # or: make train   (about 1 minute on 2 CPU cores)
```

The settings and random seed are fixed, so the model is the same; tiny differences in the last decimals can appear on a different computer or library version.

## Update it

Use the pipeline: `python src/mlops/run_pipeline.py --promote` trains and tests a new model, compares it with the live one, and updates the files, the registry and the plan. Then commit everything. `make train` alone changes the model but not the registry, so the tests fail until the pipeline has run. More: [`docs/mlops/mlops.md`](../docs/mlops/mlops.md). Each new version adds about 82 MB to the repository for good, so commit a new model only when it changes.
