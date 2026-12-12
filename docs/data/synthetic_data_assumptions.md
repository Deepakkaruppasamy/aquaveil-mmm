# Synthetic data: what is generated and how

The Conjura dataset has no offline media, distribution, competitor, list price or promotion type data. To fill these parts of the ER diagram, `src/data/generate_synthetic.py` generates **synthetic data that behaves like real data**: patterns plus random disturbances. Every generated attribute has source code **S** in the ER diagram.

## Rules

1. **Real sales are never changed.** `net_sales`, `orders`, `units`, `gross_sales` and all online media stay exactly as Conjura recorded them. The model will therefore find weak or no effects for synthetic drivers; any effect it reports for them is not a measured result.
2. **Kept separate.** Generated files are in `data/synthetic/`; real tables in `data/interim/`. `data/processed/tables/` combines both. Offline rows in `fact_media` are recognised through `dim_channel.media_type = Offline`.
3. **Repeatable.** Fixed random seed `20261212`: every run gives the same numbers.
4. **Anchored to real data.** Scales come from the brand's real online spend, prices and discounts, so the values are plausible.
5. **Results reported both ways:** with real data only, and with synthetic data added.

## How each series is built

Each weekly series combines a **trend**, a yearly **retail season** (1.0 normally, 1.6 in November–December, 1.2 in May), **week-to-week memory** (AR(1) noise: this week resembles last week), random **disturbances**, and occasional **shocks**.

| Data | Attributes | Pattern | Anchor / assumption |
|---|---|---|---|
| TV | spend, impressions | Bursts of 4–6 weeks on, 6–10 weeks off; always on in Nov–Dec | When on: 60% of the brand's average weekly online spend × season; assumed cost USD 30 per 1,000 impressions (±5%) |
| Outdoor | spend, impressions | Monthly campaigns in March, June, September, November | 15% of average online spend; assumed USD 6 per 1,000 impressions |
| Sampling | spend, impressions (= samples handed out) | May and mid-November to end of November | 8% of average online spend; assumed USD 1.80 per sample |
| Distribution | numeric_distribution_pct, weighted_distribution_pct | Slow growth that levels off (about 55% → 85%), small week-to-week wobble | Weighted = numeric + about 7 points, at most 98% |
| Distribution | stockout_days | Mostly 0; more likely in the real top-10% demand weeks; two supply shocks of 2–3 weeks | 0–7 days per week |
| Competitor | competitor_name | Three fictional rivals: Competitor A, B, C | No real brands are named |
| Competitor | competitor_ad_spend | A always on, B and C in bursts; higher in Nov–Dec | 120%, 70% and 40% of our average online spend |
| Competitor | competitor_price | Near our median price before discount (105%, 95%, 85%); about two small price changes a year; 10–25% lower in promotion weeks | Our real price before discount |
| Competitor | competitor_promotion | 12% of weeks normally, 47% in Nov–Dec | – |
| Price | list_price | Shelf price held for a quarter, rounded up to .99 | The quarter's highest real price before discount, so never below what customers paid |
| Price | promo_type | `none` on normal weeks; on real deep-discount weeks (discount rate above median + 1.5 × MAD): `seasonal_sale` in Nov–Dec, otherwise `percent_off`, `bundle` or `free_shipping` | Real `discount_rate` |

Cost and share figures are working assumptions for a plausible example, not measured values.
