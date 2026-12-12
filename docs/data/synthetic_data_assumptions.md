# Synthetic data: what is generated and how

The Conjura dataset has no offline media, distribution, competitor, list price or promotion type data. To fill these parts of the ER diagram, `src/data/generate_synthetic.py` generates **synthetic data that behaves like real data**: a stable level plus random disturbances. Every generated attribute has source code **S** in the ER diagram.

## Rules

1. **Real sales are never changed.** `net_sales`, `orders`, `units`, `gross_sales` and all online media stay exactly as Conjura recorded them.
2. **Synthetic drivers cannot copy real sales.** Campaign timing is random; nothing follows the real sales trend, the retail season, festivals or real high-demand weeks. Any part of the distribution series that lines up with the trend or the yearly season by chance is removed, and any synthetic series whose |correlation| with net sales, trend, festival weeks or the season terms reaches 0.25 is drawn again (this matters for short histories: with 100 weeks a few sampling pushes can line up with the season by chance). `validate_data.py` fails at 0.3 (largest now: 0.18 for df208255, 0.25 for f7e5ba). Each zone gets its own series.
   *Why:* a first version followed the retail season and a growth trend; synthetic distribution then correlated 0.74 with real sales, and synthetic TV 0.29. The model would have credited made-up data with real sales.
3. **Kept separate.** Generated files are in `data/synthetic/`; real tables in `data/interim/`. `data/processed/tables/` combines both. Offline rows in `fact_media` are recognised through `dim_channel.media_type = Offline`.
4. **Repeatable.** Fixed random seed `20261212`: every run gives the same numbers.
5. **Anchored to real scales.** Spend levels come from the brand's real average weekly online spend; prices from its real prices.
6. **Results reported both ways:** with real data only, and with synthetic data added. The model is expected to find little or no effect for synthetic drivers; any effect it reports for them is not a measured result.

## How each series is built

Each weekly series combines a **stable level**, **week-to-week memory** (AR(1) noise: this week resembles last week), random **disturbances** and occasional **shocks**.

| Data | Attributes | Pattern | Anchor / assumption |
|---|---|---|---|
| TV | spend, impressions | Bursts of 4–6 weeks on, 6–10 weeks off, at random times | When on: 25% of the brand's average weekly online spend; assumed USD 30 per 1,000 impressions (±5%) |
| Outdoor | spend, impressions | Campaigns of 4–5 weeks, 8–12 weeks apart, at random times | 10% of average online spend; assumed USD 6 per 1,000 impressions |
| Sampling | spend, impressions (= samples handed out) | Pushes of 2–3 weeks, 20–30 weeks apart | 5% of average online spend; assumed USD 1.80 per sample |
| Distribution | numeric_distribution_pct, weighted_distribution_pct | Stable around 75%, small wobble, rare listing gains or losses | Weighted = numeric + about 7 points, at most 98% |
| Distribution | stockout_days | Mostly 0 (random, about 0.15 days a week) plus two supply shocks of 2–3 weeks | 0–7 days per week |
| Competitor | competitor_name | Three fictional rivals: Competitor A, B, C | No real brands are named |
| Competitor | competitor_ad_spend | A always on; B and C in random bursts (about 70% and 40% of weeks) | 120%, 70% and 40% of our average online spend |
| Competitor | competitor_price | Near our median price before discount (105%, 95%, 85%); about two small price changes a year; 10–25% lower in promotion weeks | Our real price before discount |
| Competitor | competitor_promotion | 15% of weeks, at random | – |
| Price | list_price | Shelf price held for a quarter, rounded up to .99 | The quarter's highest real price before discount, so never below what customers paid |
| Price | promo_type | `none` on normal weeks; on real deep-discount weeks (discount rate above median + 1.5 × MAD): `seasonal_sale` in Nov–Dec, otherwise `percent_off`, `bundle` or `free_shipping` | A label for the real `discount_rate`, not a separate driver |

Cost and share figures are working assumptions for a plausible example, not measured values.
