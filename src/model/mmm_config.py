"""Phase 5 model settings: inputs and priors for the Bayesian MMM (PyMC-Marketing).

Inputs are the 28 features with role "model" or "use-case control" in
docs/features/feature_dictionary.csv. Priors come from the EDA (docs/eda/eda_findings.md).
"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = "aquaveil_india"
FEATURES = ROOT / "data" / "processed" / DATASET / "features" / "features.csv"
LIFT = ROOT / "data" / "processed" / "lift_evidence.csv"
# The pipeline (src/mlops/run_pipeline.py) trains a new model in a folder of its own, so it cannot overwrite the live one.
MODEL_DIR = Path(os.getenv("AQUAVEIL_MODEL_DIR", ROOT / "models"))
DOCS = Path(os.getenv("AQUAVEIL_MODEL_DOCS", ROOT / "docs" / "model"))

SEED = 20261217
SAMPLER = {"chains": 4, "draws": 1000, "tune": 1500, "target_accept": 0.99, "cores": 2, "random_seed": SEED}
L_MAX = 8   # carry-over is cut after 8 weeks (EDA: effects fade within 2-3 weeks)

# Media inputs (raw weekly spend in rupees; the MMM scales them itself). google_pmax is a campaign type that runs
# across many channels, not a channel; it is an input of its own because it has its own spend.
ONLINE = ["google_shopping", "google_pmax", "meta_facebook", "meta_instagram", "google_search", "google_display_video"]
OFFLINE = ["tv", "outdoor", "sampling"]          # synthetic
CHANNELS = ONLINE + OFFLINE
META = ["meta_facebook", "meta_instagram"]     # the lift test measured Meta (Facebook + Instagram)
LABEL = {"google_shopping": "Shopping", "google_pmax": "PMax (campaign)", "meta_facebook": "Facebook", "meta_instagram": "Instagram",
         "google_search": "Search", "google_display_video": "Display + Video (YouTube)",
         "tv": "TV*", "outdoor": "Outdoor*", "sampling": "Sampling*"}

# Controls (already prepared in Phase 4)
CALENDAR = ["trend", "season_sin_1", "season_cos_1", "season_sin_2", "season_cos_2", "season_sin_3", "season_cos_3"]
EVENTS = ["pre_diwali_week", "diwali_week", "festive_buildup", "small_festival_week"]
PROMOS = ["promo_percent_off", "promo_bundle", "promo_seasonal_sale", "promo_free_shipping"]
PRICE = ["z_discount_rate"]
USE_CASE_CONTROLS = ["z_distribution_pct", "z_stockout_days", "z_competitor_ad_spend"]   # synthetic
CONTROLS = CALENDAR + EVENTS + PROMOS + PRICE + USE_CASE_CONTROLS

# Adstock decay prior (Beta a, b) per channel; mean = a / (a + b). EDA insight 3 (lagged correlation):
# Shopping, PMax and Search act in the same week, Facebook ~1 more week, Instagram ~2 more weeks.
ADSTOCK_BETA = {
    "google_shopping": (1.5, 8.0),        # mean 0.16
    "google_pmax": (1.5, 8.0),            # mean 0.16
    "google_search": (1.5, 8.0),          # mean 0.16
    "meta_facebook": (4.0, 6.0),          # mean 0.40
    "meta_instagram": (5.0, 5.0),         # mean 0.50
    "google_display_video": (2.0, 4.0),   # mean 0.33, wide (small channel)
    "tv": (2.0, 4.0), "outdoor": (2.0, 4.0), "sampling": (2.0, 4.0),   # wide (synthetic)
}

# Channel effect prior, set in ROI terms: each channel is expected to return about ROI_PRIOR rupees of net sales
# per rupee spent unless the data says otherwise (HalfNormal, so very high ROI needs strong evidence).
# Synthetic channels are shrunk further so they cannot take credit without evidence.
ROI_PRIOR = 3.0
SYNTHETIC_SHRINK = 0.5

# Control coefficient prior sigma (target scaled to 0-1 by the MMM)
CONTROL_SIGMA = {**{c: 1.0 for c in CALENDAR + EVENTS + PROMOS + PRICE}, **{c: 0.05 for c in USE_CASE_CONTROLS}}

# Model options (chosen in Phase 5, see docs/model/model_selection.md)
CALIBRATE = True                 # calibrate Facebook and Instagram with the Meta lift test
TIME_VARYING_INTERCEPT = False   # let the baseline change smoothly over time

# Flexible trend (model refinement): the straight-line trend missed slow changes in the sales level (quarterly errors
# of -13% to +16%). Changepoints let the trend's slope change at a few dates inside the training weeks
# (hinge features max(0, t - knot)); each slope change has a Normal(0, CP_SIGMA) prior, so the trend bends only
# where the data needs it. Knots are spread evenly over the first CP_RANGE of the training weeks (never in the
# last weeks, so the forecast does not follow a short-lived jump). Chosen on validation windows: make select-model.
TREND_CHANGEPOINTS = 4
CP_SIGMA = 0.3
CP_RANGE = 0.9

# Level correction (forecast only): shift a forecast by the model's typical (median) miss over the last
# LEVEL_CORRECTION_WEEKS training weeks, so a recent change in the sales level is carried forward (like a
# naive forecast does). It changes only the forecast, not the channel contributions or ROI. 0 = off.
# Chosen on 5 validation windows: make select-model (step 4).
LEVEL_CORRECTION_WEEKS = 4
# Leave festive weeks (Diwali season and small festivals) out of the level correction: the model fits
# them less well. On the Indian-season data this made no clear difference (8.0% against 8.1%), so all weeks are used.
LEVEL_SKIP_FESTIVE = False
LEVEL_STAT = "median"   # median of the misses: one odd week cannot move the correction much
