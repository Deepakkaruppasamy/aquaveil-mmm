# Synthetic data: what is generated and how

The Conjura dataset has no offline media, distribution, competitor, list price, promotion type or sales-by-outlet data, and India has no free official monthly retail sales index or petrol price series before December 2021. To fill these parts of the ER diagram, `src/data/generate_synthetic.py` generates **synthetic data that behaves like real data**: a stable level plus random disturbances. Every generated attribute has source code **S** in the ER diagram (**J/S** for petrol, which is official from December 2021).

## Rules

1. **The synthetic data step does not change sales.** `net_sales`, `orders`, `units`, `gross_sales` and all online media come from Conjura. Since 28 December their **season** is adjusted to India in a separate step ([indian_season.md](indian_season.md)); the original weekly values are kept.
2. **Synthetic drivers cannot copy real sales, except TV, Outdoor and Sampling (rule 7).** For all others the timing is random; nothing follows the real sales trend, the retail season, festivals or real high-demand weeks. Any part of the distribution series that lines up with the trend or the yearly season by chance is removed, and any synthetic series whose |correlation| with net sales, trend, festival weeks or the season terms reaches 0.25 is drawn again. `validate_data.py` fails at 0.3 (largest now: 0.24, generated retail sales vs trend). Each zone gets its own series. The outlet split is not a model driver (it only divides real sales) and follows the real rise of quick-commerce, so it is not part of this check; its own checks are that the shares add up to 1 and the outlet sales to the real total.
   *Why:* a first version followed the retail season and a growth trend; synthetic distribution then correlated 0.74 with real sales, and synthetic TV 0.29. The model would have credited made-up data with real sales.
3. **Kept separate.** Generated files are in `data/synthetic/`; real tables in `data/interim/`. `data/processed/tables/` combines both. Offline rows in `fact_media` are recognised through `dim_channel.media_type = Offline`.
4. **Repeatable.** Fixed random seed `20261212`: every run gives the same numbers.
5. **Anchored to real scales.** Spend levels come from the real average weekly online spend (₹1.53 crore); prices from the real prices; petrol from official PPAC figures. All money is in rupees.
6. **Results reported both ways:** with real data only, and with synthetic data added. The model is expected to find little or no effect for synthetic drivers; any effect it reports for them is not a measured result.

7. **Exception: TV, Outdoor and Sampling follow the festivals (choice made on 31 December 2026, made stronger for the small festivals on 2 January 2027).** Brands advertise more before festivals. The sizes were chosen from the plan alone (the small festivals about two thirds of Diwali, Diwali the largest), not from a model result. BARC India shows TV ad peaks at Pongal, Holi, Id-ul-Fitr, Ganesh Chaturthi, Onam, Janmashtami, Dussehra, Diwali and Christmas ([report](https://barcindia.co.in/newsletter/advertising-during-festivals.pdf)). The real size is smaller than ours: in 2021 TV ad time in the week of Ganesh Chaturthi was 4% above the four weeks before ([source](https://businessinsider.in/advertising/media/news/festive-season-brings-cheer-as-ad-volumes-on-tv-climb-to-highest-levels-in-2021/amp_articleshow/87182092.cms)):
   - **Campaigns:** each channel has a campaign before every festival. It grows to its largest week, the shopping week of the festival. The table shows the spend against a usual campaign week; the last number is the festival week.

   | Channel | Diwali | Holi | Small festivals | Dussehra, Christmas, Independence Day, Janmashtami, Republic Day |
   |---|---|---|---|---|
   | TV | 1.0, 1.2, 1.6, 2.0, 2.7, **3.3** | 1.8, **2.3** | 1.5, **2.0** | **1.0** |
   | Outdoor | 1.2, 1.6, 2.3, **3.0** | 1.7, **2.1** | 1.4, **1.9** | **1.0** |
   | Sampling | 2.1, **2.8** | **1.9** | **1.6** | — |

   - **Other weeks:** the random campaigns stay, at 0.3 of the size, so the channel also runs without a festival. None in the four weeks after Diwali week.
   - **Noise:** each campaign has its own size (sd 7%) and each week has noise (sd about 8%).
   - **Same budget:** the spend of each channel in each plan year is the same as before (last year: TV ₹8.0 crore, Outdoor ₹2.6 crore, Sampling ₹0.5 crore). The money only moves between weeks.
   - **Ad rates:** TV rates are 20% higher in the Diwali campaign (₹240 instead of ₹200 per 1,000 impressions).
   - **What it means:** the three channels now rise in the same weeks as the sales, because we planned it so. Their results describe our plan and the model's starting assumptions. **No result for TV, Outdoor or Sampling may be presented as a finding.**
   - **Earlier versions:** only TV had a festive campaign (23 to 31 December), and it was off air in Diwali week 2023. `OFFLINE_PLAN=random make synthetic` gives campaigns at random times. The data check "TV, Outdoor and Sampling are not tied to the festivals" shows a warning.

## How each series is built

Each weekly series combines a **stable level**, **week-to-week memory** (AR(1) noise: this week resembles last week), random **disturbances** and occasional **shocks**.

| Data | Attributes | Pattern | Anchor / assumption |
|---|---|---|---|
| TV | spend, impressions | Campaigns before every festival, largest in Diwali week, and small random bursts of 4–6 weeks (rule 7) | About ₹8–10 crore a year; assumed ₹200 per 1,000 impressions (±5%) |
| Outdoor | spend, impressions | The same, with small random campaigns of 4–5 weeks (rule 7) | About ₹2–3 crore a year; assumed ₹50 per 1,000 impressions |
| Sampling | spend, impressions (= samples handed out) | The same, with small random pushes of 2–3 weeks (rule 7) | About ₹0.3–0.5 crore a year; assumed ₹15 per sample |
| Distribution | numeric_distribution_pct, weighted_distribution_pct | Stable around 75%, small wobble, rare listing gains or losses | Weighted = numeric + about 7 points, at most 98% |
| Distribution | stockout_days | Mostly 0 (random, about 0.15 days a week) plus two supply shocks of 2–3 weeks | 0–7 days per week |
| Competitor | competitor_name | Three fictional rivals: Competitor A, B, C | No real brands are named |
| Competitor | competitor_ad_spend | A always on; B and C in random bursts (about 70% and 40% of weeks) | 120%, 70% and 40% of our average online spend |
| Competitor | competitor_price | Near our median price before discount (105%, 95%, 85%); about two small price changes a year; 10–25% lower in promotion weeks | Our real price before discount |
| Competitor | competitor_promotion | 15% of weeks, at random | – |
| Price | list_price | Shelf price held for a quarter, rounded up to a rupee price ending in 9 | The quarter's highest real price before discount, so never below what customers paid |
| Price | promo_type | `none` on normal weeks; on real deep-discount weeks (discount rate above median + 1.5 × MAD): `seasonal_sale` in Nov–Dec, otherwise `percent_off`, `bundle` or `free_shipping` | A label for the real `discount_rate`, not a separate driver |
| Outlet sales | sales_share, net_sales (FACT_OUTLET_SALES) | Supermarket: about 12% rising to 13%, with week-to-week memory; quick-commerce: about 1% in late 2020 growing to about 5–6% by 2024, with noise; kirana: the rest (about 87% falling to 81%). Each week's real net sales × share; the three rows add up to the real total | NielsenIQ: traditional trade about 80% and e-commerce about 8% of Indian FMCG sales (2023); quick-commerce 2–7% of sales for large FMCG firms in FY25. Own random stream, so the other synthetic tables are unchanged |
| Macro (India) | retail_sales_index | Stable level (2021 average = 100) with month-to-month memory and noise, plus the second COVID wave (−6%, −10%, −4% in April–June 2021); no trend or season | No official monthly retail sales index in India |
| Macro (India) | fuel_price, Sep 2020 – Nov 2021 | Rises from the official FY 2020-21 average (₹80.84 per litre) so that, with the official prices from December 2021, the FY 2021-22 average equals the official ₹98.05 (PPAC); small monthly noise | Official prices exist only as yearly averages for these months |

Cost and share figures are working assumptions for a plausible Indian example, not measured values. The petrol path is anchored to official figures; its rise is not redrawn, because it follows the real price trend.
