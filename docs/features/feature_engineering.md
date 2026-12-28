# Feature engineering (Phase 4)

Turns the weekly modelling dataset (`aquaveil_india`, 182 weeks × 40 columns) into **model-ready features for the Bayesian MMM** (Phase 5). Every decision comes from the [EDA findings](../eda/eda_findings.md) and is tested with the screening forecast.

Notebook: [`notebooks/02_feature_engineering.ipynb`](../../notebooks/02_feature_engineering.ipynb) shows the features, the selection test, carry-over and saturation, and VIF. It runs in VS Code (after `make features` and `make evaluate-features`) or in [Google Colab](https://colab.research.google.com/github/Deepakkaruppasamy/aquaveil-mmm/blob/main/notebooks/02_feature_engineering.ipynb) from the dataset folder in Google Drive ([setup](../../README.md#running-the-notebooks)).

```
make features            # build features  -> data/processed/aquaveil_india/features/
make evaluate-features   # test each feature group -> feature_selection_mape.csv
make check-features      # 23 checks (leakage, scaling, encoding, VIF) -> feature_checks.md
make test                # 25 unit tests (pytest), 9 of them for the features
```

| File | What it holds |
|---|---|
| `src/features/build_features.py` | Builds, encodes, splits and scales the features; writes the feature dictionary |
| `src/features/transforms.py` | Adstock (carry-over) and saturation functions; decay prior ranges per channel |
| `src/features/evaluate_features.py` | Screening forecast of each feature group |
| `src/features/check_features.py` | Feature checks |
| `tests/test_features.py` | Unit tests |
| `notebooks/02_feature_engineering.ipynb` | Feature notebook (VS Code or Google Colab) |
| [`figures/`](figures/) | Charts from the notebook |
| [`feature_dictionary.csv`](feature_dictionary.csv) | All 51 columns: group, role, scaling, description |
| [`feature_selection_mape.csv`](feature_selection_mape.csv) | MAPE of each step |
| [`feature_checks.md`](feature_checks.md) | Check results and VIF |

## 1. Steps

| Step | What is done | Why (EDA) |
|---|---|---|
| 1. Target | `net_sales`; scaled `y_scaled` = sales ÷ training mean (₹23.5 crore) | Positive, percent-like scale; contributions convert back to ₹ |
| 2. Media | 9 media inputs: 8 channels and **PMax** (Google Performance Max), a **campaign type** that runs across many channels; `x_` = spend ÷ training maximum | Zero stays zero (needed for adstock and saturation). PMax is not a channel, so it is not joined with Shopping; it has its own spend, so it is an input of its own (insight 5) |
| 3. Calendar | `trend` 0–1; three yearly season waves (sine and cosine) | Sales grow 13–18% a year (insight 6); third wave gave the best validation MAPE |
| 4. Events (from dates) | `pre_diwali_week` (the peak), `diwali_week` (most of the 7 shopping days up to Diwali), `festive_buildup` (the two weeks before), `small_festival_week` (Holi, Id-ul-Fitr, Raksha Bandhan, Onam, Ganesh Chaturthi, Pongal); `christmas_week` kept for reference | The Indian season ([note](../data/indian_season.md), insights 2 and 8); dates, not week numbers, because Diwali moves every year |
| 5. Promotions | `promo_type` one-hot: percent_off, bundle, seasonal_sale, free_shipping (baseline none) | Marks the deep-discount weeks (insight 9; offer names are synthetic labels) |
| 6. Controls | Discount rate (price driver); distribution %, stock-out days, competitor spend; COVID for reference; `z_` = z-score with training mean and SD | Price must be controlled; distribution and competitors are required by the use case (synthetic) |
| 7. Brand activity | Share of days active per week for the two brands that join or leave; reference only | 3ddd8315 joins Mar 2021 (worsened validation); 200b4005 stops Mar 2024, 0.9% of sales, constant in training (insight 10) |
| 8. Dropped | CPI, unemployment, consumer confidence, interest rate, retail sales, petrol, average unit value, outlet split, general festival flag, impressions | Trend-like macro factors (VIF up to 74, [readiness check](../eda/eda_findings.md#dataset-readiness-check-for-feature-engineering)); computed from the week's own sales (leakage); mixed festival effects. Tested again in the final model: [macro test](../model/macro_test.md) |
| 9. Split | First **170 weeks train** (23 Nov 2020 – 19 Feb 2024), last **12 weeks holdout** (26 Feb – 13 May 2024) | Time order kept; the holdout is the MAPE ≤ 10% test |
| 10. Scaling | Fitted on the **training weeks only**, applied to all weeks; saved in `scalers.json` | No information from the holdout leaks into training |

Adstock and saturation are **not** fixed here: the Bayesian model learns them. `transforms.py` gives the functions and the decay prior ranges from the carry-over EDA (insight 3): Shopping, PMax and Search 0–0.3, Facebook 0.2–0.6, Instagram 0.3–0.7, small and synthetic channels 0–0.8.

## 2. Feature selection (screening forecast)

Log sales, ridge regression, adstock and saturation; settings chosen on two earlier 12-week windows (validation), then the holdout forecast once. Features are **chosen on the validation MAPE**; the holdout MAPE is reported but not used to choose, so the MAPE test stays fair. This quick test uses the **sum** of Shopping and PMax: most brands moved their money from one to the other, and a ridge regression without priors cannot separate them (step 8).

| Step | Validation MAPE | Holdout MAPE | Pre-Diwali week error | Decision |
|---|---|---|---|---|
| 1 base: trend, season, discount, online media | 7.9% | 6.6% | 25.6% | — |
| 2 + pre-Diwali and Diwali week | 6.1% | 6.9% | 8.0% | **Keep** |
| 3 + festive build-up | 5.3% | 7.1% | 7.8% | **Keep** |
| 4 + third yearly season wave | 5.3% | 6.6% | 7.9% | **Keep** |
| 5a + small festival weeks | 5.0% | 6.8% | 8.0% | **Keep** |
| 5b + Christmas week | 5.5% | 6.7% | 7.9% | Drop (reference) |
| 5c + brand 3ddd8315 joining | 7.7% | 8.1% | 8.2% | Drop (reference) |
| 5d + promotion type (one-hot) | 4.6% | 8.0% | 7.3% | **Keep** |
| 5e + COVID stringency | 10.0% | 8.0% | 7.6% | Drop (reference) |
| 5f + distribution, stock-outs, competitors | 5.3% | 7.0% | 7.6% | Use-case control |
| 5g + offline media (TV, outdoor, sampling) | 5.8% | 7.8% | 7.0% | Use-case control |
| 6 selected set: 4 + small festivals + promotion type | 4.5% | 8.2% | 7.3% | Best forecast |
| 7 use-case set: 6 + distribution, stock-outs, competitors, offline media | 5.0% | 9.4% | 6.2% | **Input to Phase 5** (with Shopping and PMax as two inputs) |
| 8 use-case set with Shopping and PMax as two inputs | 11.1% | 12.5% | 7.6% | Weak spot of the quick test; the Bayesian model, which has priors, is checked in Phase 5 |

The Diwali flags matter most: the error on the peak week falls from 25.6% to 8%. COVID stringency and the joining brand make the validation worse, as before. Both final sets meet MAPE ≤ 10% on the validation and holdout weeks. The **use-case set** goes to the Bayesian model because the use case asks the model to account for distribution, competitor activity and all six channels; their effects get weak priors so they cannot take credit without evidence.

These numbers are for the Indian-season data (28 Dec). On the Western-season data the same test gave 7.9% (set 6) and 9.2% (set 7) on validation.

## 3. Inputs for the Bayesian model (28)

| Group | Inputs | Role |
|---|---|---|
| Media (9) | `x_google_shopping`, `x_google_pmax` (campaign type), `x_meta_facebook`, `x_meta_instagram`, `x_google_search`, `x_google_display_video` (model); `x_tv`, `x_outdoor`, `x_sampling` (use-case, synthetic) | Adstock + saturation; positive effect |
| Calendar (7) | `trend`, `season_sin/cos_1–3` | Baseline |
| Events (4) | `pre_diwali_week`, `diwali_week`, `festive_buildup`, `small_festival_week` | Baseline |
| Promotions (4) | `promo_percent_off`, `promo_bundle`, `promo_seasonal_sale`, `promo_free_shipping` | Controls |
| Price and controls (4) | `z_discount_rate` (model); `z_distribution_pct`, `z_stockout_days`, `z_competitor_ad_spend` (use-case) | Controls, weak priors for the synthetic ones |

Largest VIF among the media inputs: 10.5 (PMax), just above the limit of 10; the trend has 15.6. PMax spend grew over time, and without the large November peaks there is less to tell the two apart. The feature checks report this as a warning. The Bayesian model carries it as a wide range for PMax.

## 4. Checks

`make check-features`: **23 checks: 20 passed, 3 warnings, 0 failed** (warnings: VIF of PMax and of the trend; quick test with two inputs) — structure, encoding, event dates, scaling from training weeks only, leakage (changing the holdout does not change the scalers; no input computed from the week's own sales; no input constant in training; largest |r| with the target 0.78), VIF and the MAPE target. Details: [feature_checks.md](feature_checks.md). `make test`: 25 unit tests, 9 of them for the features (Diwali dates, adstock, saturation, scaling).

## 5. Limits

- 7.9–9.2% is a **screening** MAPE with ridge regression; the real test is the Bayesian model in Phase 5.
- Offline channels, distribution, stock-outs, competitors and promotion type are synthetic; their effects are assumptions.
- One shared adstock and saturation setting is used in the screening test; the Bayesian model learns them per channel.
- The holdout has no sale weeks, so the MAPE test checks normal weeks; peak-week accuracy is reported separately (Pre-Diwali week error 7%).
