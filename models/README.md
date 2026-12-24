# models/

| File | What it is |
|---|---|
| `mmm_aquaveil_india.nc` | The fitted Bayesian MMM (PyMC-Marketing `MMM`), about 150 MB, stored with **Git LFS** |
| `response_aquaveil_india.npz` | The media effects of the same model (all 4,000 draws) with the weekly spend and sales, 387 KB, in normal Git. The planner and the API use only this file. Made by `make export-model`, which checks it against the full model |

The first file is larger than GitHub's 100 MB limit for normal files, so it is kept with [Git LFS](https://git-lfs.com) (Large File Storage): Git stores a small pointer, and GitHub keeps the file itself. On GitHub it shows in this folder as "Stored with Git LFS" and can be downloaded from there.

## Get the file

- **Clone:** with Git LFS installed (it comes with Git for Windows), `git clone` downloads the model automatically.
- **Already cloned, or the file is only a small text pointer:** run `git lfs install`, then `git lfs pull`.
- **Skip the download** (to save time or bandwidth): `GIT_LFS_SKIP_SMUDGE=1 git clone ...`, then rebuild it as below.

## What is in it

The model with its full posterior (4 chains × 1,000 draws after 1,500 tuning steps), the training data (170 weeks) and the in-sample predictions, in NetCDF format. Settings: `src/model/mmm_config.py`; results: [`docs/model/`](../docs/model/).

## Use it

```python
from pymc_marketing.mmm import MMM
mmm = MMM.load("models/mmm_aquaveil_india.nc")
```

`src/model/evaluate_mmm.py`, `backtest_mmm.py`, `recovery_test.py` and `notebooks/03_mmm.ipynb` load it this way. In Google Colab the notebook fits the model itself.

## Rebuild it

From the repository folder, after the data and features are built:

```bash
python src/model/train_mmm.py     # or: make train   (about 1 minute on 2 CPU cores)
```

The settings and random seed are fixed, so the model is the same; tiny differences in the last decimals can appear on a different computer or library version.

## Update it

After changing the model, train it again and commit the new file as usual (`git add models/mmm_aquaveil_india.nc`), and run `make export-model` and `make plan`. Each new version adds about 150 MB to the repository's Git LFS storage (GitHub Free includes 10 GiB of storage and 10 GiB of downloads a month), so commit a new model only when it changes.
