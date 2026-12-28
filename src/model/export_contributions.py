"""Phase 5/6: what made the sales of each training week, from the fitted model -> docs/model/weekly_contributions.csv

Run:   python src/model/export_contributions.py   (make contributions)

Every number is the average of the 4,000 draws, in ₹ crore. The parts of a week add up to the model's sales.
Real parts: base, season, sale weeks, festivals, the discount and the online ads. Synthetic: the promotion type inside
`price_promotions`, `distribution`, `competitors`, and TV, Outdoor and Sampling.
"""
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

ROOT = Path(__file__).resolve().parents[2]
MODEL = ROOT / "models" / "mmm_aquaveil_india.nc"
OUT = ROOT / "docs" / "model" / "weekly_contributions.csv"
CR = 1e7
GROUPS = {                                       # the business drivers of the project brief
    "season": ["season_"], "sale_weeks": ["pre_diwali_week", "diwali_week", "festive_buildup"], "festivals": ["small_festival_week"],
    "price_promotions": ["promo_", "z_discount_rate"], "distribution": ["z_distribution_pct", "z_stockout_days"],
    "competitors": ["z_competitor_ad_spend"],
}


def main() -> None:
    post = xr.open_dataset(MODEL, group="posterior", engine="h5netcdf")
    const = xr.open_dataset(MODEL, group="constant_data", engine="h5netcdf")
    scale = float(np.asarray(const["target_scale"]).ravel()[0]) / CR
    mean = lambda v: post[v].mean(("chain", "draw")) * scale
    controls, media = mean("control_contribution").to_pandas(), mean("channel_contribution").to_pandas()
    growth = [c for c in controls.columns if c.startswith("trend")]        # the trend line and its change points
    out = pd.DataFrame({"week_start_date": pd.to_datetime(post["date"].values).strftime("%Y-%m-%d")})
    out["actual"] = np.asarray(const["target_data"]).ravel() * (1 if float(np.max(const["target_data"])) < 1e4 else 1 / CR)
    out["model"] = mean("mu").values
    out["base"] = float(mean("intercept_contribution")) + controls[growth].sum(axis=1).values   # normal sales and growth
    used = set(growth)
    for name, starts in GROUPS.items():
        cols = [c for c in controls.columns if any(c.startswith(s) for s in starts)]
        used |= set(cols)
        out[name] = controls[cols].sum(axis=1).values
    assert used == set(controls.columns), "a control has no group"
    out[list(media.columns)] = media.values
    parts = out.drop(columns=["week_start_date", "actual", "model"]).sum(axis=1)
    assert np.allclose(parts, out["model"], atol=1e-6), "the parts do not add up"
    out.round(4).to_csv(OUT, index=False)
    ads = out[list(media.columns)].to_numpy().sum()
    print(f"Wrote {OUT.relative_to(ROOT)}: {len(out)} weeks, ads {ads:.0f} of {out['model'].sum():.0f} crore ({ads / out['model'].sum():.1%})")


if __name__ == "__main__":
    main()
