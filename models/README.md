# models/

Fitted models are saved here. They are **not in Git**:

- They are generated files: anyone can rebuild them from the data and code (same settings and random seed, same result).
- The fitted Bayesian MMM, `mmm_aquaveil_india.nc`, is about **150 MB**, above GitHub's 100 MB file limit.

## Build the model

From the repository folder, after the data and features are built (see the main [README](../README.md#running-the-python-scripts-no-notebook)):

```bash
python src/model/train_mmm.py     # or: make train   (about 1 minute on 2 CPU cores)
```

This writes `models/mmm_aquaveil_india.nc`: a PyMC-Marketing `MMM` with its full posterior (4 chains × 1,000 draws), the training data and the in-sample predictions, in NetCDF format.

## Use the model

```python
from pymc_marketing.mmm import MMM
mmm = MMM.load("models/mmm_aquaveil_india.nc")
```

`src/model/evaluate_mmm.py`, `backtest_mmm.py` and `notebooks/03_mmm.ipynb` load it this way. In Google Colab the notebook fits the model itself, so this file is not needed there.

## Results without the file

Everything the model found is in [`docs/model/`](../docs/model/) (in Git): the [model card](../docs/model/model_card.md), the [evaluation](../docs/model/model_evaluation.md), channel ROI (`channel_roi.csv`), adstock and saturation parameters (`channel_parameters.csv`), control effects (`control_coefficients.csv`), convergence (`convergence_summary.csv`) and the charts in `figures/`.
