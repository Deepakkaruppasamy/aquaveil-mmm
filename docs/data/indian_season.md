# Indian sales season (28 December 2026)

**What the mentor asked:** sales should follow an Indian pattern and an Indian season.

**The problem:** the 15 Conjura brands sell mostly in Western countries. Their sales were highest in Black Friday week (2.7–4.4 times a usual week), and Diwali was close to a usual week.

**What we changed:** `src/data/indian_season.py` (part of `make dataset`) changes only the season. The original weekly values stay in `data/processed/aquaveil_india/season_adjustment.csv`, one row per week, so every change can be checked.

| Step | What it does |
|---|---|
| 1. Move | The 7 weeks around Black Friday move before Diwali. Black Friday week becomes the week before Diwali week. The usual weeks that were there slide to November–December |
| 2. Shrink | These weeks, and the three weeks from Christmas to the New Year sales, move closer to the usual level. The week before Diwali becomes 1.5 times a usual week on average |
| 3. Add | Small festivals raise sales: Holi 6%, Id-ul-Fitr and Raksha Bandhan 5%, Onam, Ganesh Chaturthi and Pongal 3%, with a random size around these values |
| 4. Scale | Sales and online ads are multiplied by one common factor (1.079), so online ad spend stays ₹80 crore a year |

Sales, online ad spend, channel mix, impressions and discounts move **together**, so the link between ads and sales in each week moves with it. Total sales change by −1.3%. Diwali 2020 is before our first week, so the Black Friday peak of 2020 is only flattened.

| Season | Diwali | Peak week in the data | Peak against a usual week* |
|---|---|---|---|
| 2021 | 4 November | 25–31 October | 1.3 times |
| 2022 | 24 October | 10–16 October | 1.4 times |
| 2023 | 12 November | 30 October – 5 November | 1.5 times |

(* compared with the 13 weeks around it, which include other festive weeks, so a little below the set value of 1.5)

## What is real and what is an assumption

| Part | Status |
|---|---|
| Week-to-week ups and downs, growth, channel mix | Real (Conjura) |
| Festival dates | Real (Government of India holiday lists; other festivals from public calendars) |
| That the peak is before Diwali | Decision for the Indian use case |
| **Size of the Diwali peak and of the small festivals** | **Assumption** |

The festivals and their sizes follow a **simulated** Indian FMCG sample dataset (Brightleaf Foods). None of its sales or ad numbers are used. IPL and the summer season were left out, because they fit a snack brand and not home care. In the sample the best Diwali weeks are 1.25–1.4 times a usual week in all outlets. We use 1.5, because our sales come from online shops, which rise more in the festive season: Redseer estimates about 3.5 times normal for all online products in the first 11 days of the 2025 festive sale. For home care, [Bizom](https://bizom.com/blog/festive-cheer-reflected-in-indias-consumer-habits-and-market-growth/) reports steady festive growth without a big jump. We found no public weekly figure for Indian home care.

**So the festive lift is not a finding of this project.** It is an assumption of the dataset.

## Does the size of the peak matter?

The dataset and the model were built again with other sizes (`DIWALI_PEAK=1.3 make dataset`, then `make features train evaluate-model`):

| Diwali peak | MAPE, last 12 weeks | Sales from ads | Shopping ROI (90% range) | Meta ROI (lift test 1.86) |
|---|---|---|---|---|
| 1.3 times | 6.0% | 30% | 7.0 (2.9–11.7) | 2.76 |
| **1.5 times (used)** | **6.2%** | **33%** | **8.0 (4.1–12.4)** | **2.59** |
| 2.0 times | 5.7% | 36% | 9.6 (5.6–14.0) | 2.27 |

The forecast error hardly changes. **The Shopping ROI does**, so a part of it comes from our choice.

## What changed in the results

| | Western season (23 Dec) | Indian season |
|---|---|---|
| MAPE, last 12 weeks | 9.0% | **6.2%** |
| MAPE, 5 earlier periods | 10.1% | **8.0%** |
| Meta ROI (lift test 1.86, 90%: −1.28 to 4.99) | 1.98 | 2.59 |
| Sales from ads | 17% | 33% (90%: 21–47%) |
| Shopping ROI | 3.0 (0.3–6.9) | 8.0 (4.1–12.4) |
| Gain of the recommended plan | +₹14 crore (−20 to +55) | +₹59 crore (+18 to +100) |

- **Why the MAPE fell:** the very high November weeks are gone, so the model can follow the growth of sales with a trend that bends at 4 dates (chosen on earlier weeks, `docs/model/model_selection.md`). With the old settings the MAPE on the new data was 12.1%.
- **Why the ROI of Shopping rose:** without the big peaks there is less noise, so the model trusts the weekly link between Shopping spend and sales more. That link can also mean that brands spend more on Shopping when demand is already high. An ROI of 8 is high, so it needs a lift test before anyone acts on it.

**Without the season change, ads bring 16% of sales and not 33%.** The full comparison, with media and non-media side by side: [`docs/model/season_test.md`](../model/season_test.md) (`make season-test`).

`INDIAN_SEASON=off make dataset` gives the earlier data.
