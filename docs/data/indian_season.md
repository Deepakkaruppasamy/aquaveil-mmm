# Indian sales season (28 December 2026, updated 2 January 2027)

**What the mentor asked:** sales should follow an Indian pattern and an Indian season. On 31 December: the peak should be in Diwali week, and festive weeks should have offers. On 2 January: no festival week should be below a normal week, and ads should rise before small festivals too.

**The problem:** the 15 Conjura brands sell mostly in Western countries. Their sales were highest in Black Friday week (2.7–4.4 times a usual week), and Diwali was close to a usual week.

**What we changed:** `src/data/indian_season.py` (part of `make dataset`) changes only the season. The original weekly values stay in `data/processed/aquaveil_india/season_adjustment.csv`, one row per week, so every change can be checked.

| Step | What it does |
|---|---|
| 1. Move | The 7 weeks around Black Friday move to the festive season. Black Friday week becomes **Diwali week**, and the week after it becomes the week before Diwali week. The usual weeks that were there slide to November–December |
| 2. Shrink | These weeks, and the three weeks from Christmas to the New Year sales, move closer to the usual level. Diwali week becomes 1.5 times a usual week on average |
| 3. Raise | No festival week is below a normal week (the median of the weeks **without** a festival among the 13 weeks around it). Targets: Holi 10%, Id-ul-Fitr, Raksha Bandhan, Onam and Ganesh Chaturthi 8%, Pongal 7%, Dussehra 6%, Christmas, Independence Day, Janmashtami and Republic Day 5%, all other public holidays 4%, with a random size around these values. A week that is already higher stays as it is. Online ads rise by the **same factor** as sales |
| 4. Scale | Sales and online ads are multiplied by one common factor, so online ad spend stays ₹80 crore a year |
| 5. Offers | Festive weeks get an offer: Diwali week 12% off, the week before 10%, Holi 10.5%, Id-ul-Fitr and Raksha Bandhan 10%, Onam, Ganesh Chaturthi and Pongal 9.5%. A real discount that is higher stays. Net sales do not change: more units are sold at a lower price |

**The week of a festival.** People shop before a festival, so each festival counts for the week with most of the 7 days up to it. A festival on Monday, Tuesday or Wednesday counts for the week before.

Sales, online ad spend, channel mix and impressions move **together**, so the link between ads and sales in each week moves with it. Total sales change by −1.9%. Diwali 2020 is before our first week, so the Black Friday peak of 2020 is only flattened.

| Season | Diwali | Diwali week in the data | Week before* | Diwali week* | Week after* |
|---|---|---|---|---|---|
| 2021 | 4 November | 1–7 November | +11% | +29% | 0% |
| 2022 | 24 October | 17–23 October | +17% | +51% | +10% |
| 2023 | 12 November | 6–12 November | +20% | +48% | 0% |

(* compared with the 13 weeks around it, which include other festive weeks, so a little below the set value of 1.5)

## Why the peak is in Diwali week

| Source | What it says |
|---|---|
| [Criteo 2022](https://criteo.com/blog/diwali-2022-online-sales-shine-bright) (online sales, India) | Highest in the last week before Diwali, then a clear fall |
| [Criteo 2023](https://criteo.com/blog/diwali-2023-deals-drive-even-bigger-festive-season-growth) (online sales, India) | Still rising two days before Diwali |
| [Redseer 2026](https://trak.in/stories/indians-placed-4-4-crore-quick-commerce-orders-worth-rs-2500-crore-during-diwali/) (quick commerce) | Cleaning products about six times a normal day in the festive days |
| [GoKwik 2026](https://www.exchange4media.com/festive-season-news/how-indias-changing-festive-shopping-habits-are-giving-brands-new-stories-to-tell-160661.html) (online brands) | Highest one week before Diwali: the other way round |

Most sources agree with Diwali week, not all. Version 2.0 of the model had the peak one week earlier.

## The festival weeks (2 January 2027)

**Why:** after the first change, 8 of 22 festivals were still below a normal week, for example Onam (−6%) and Ganesh Chaturthi (−8%). The source brands do not sell more in these weeks, because their buyers are mostly in Western countries.

**What changed:** 47 of 182 weeks were raised, by 12% in the middle case and by 34% at most (16 August 2021, which has Raksha Bandhan, Onam and Muharram). Now every festival is at or above a normal week on average.

**What sources say:** brands report higher sales at Raksha Bandhan and Ganesh Chaturthi ([Entrepreneur India 2022](https://india.entrepreneur.com/news-and-trends/season-brings-festive-fervor-back-for-fmcg-firms/435914)), and one company reports 5–7% more sales in the festive season ([BW Businessworld](https://businessworld.in/article/embracing-the-festive-surge-fmcg-brands-innovate-for-consumer-needs-536912)). We found no weekly figure for home care. For holidays such as Muharram, Good Friday and Buddha Purnima we found **no** source for higher sales. They are raised only so that no festival is below normal.

**Why ads rise by the same factor as sales:** we also tried a larger rise of online ads (12–15%) in these weeks. The model then gave 39.5% of sales to ads instead of 35%, only because we had raised both in the same weeks. That would be a false result, so it is not used.

## What is real and what is an assumption

| Part | Status |
|---|---|
| Week-to-week ups and downs, growth, channel mix | Real (Conjura) |
| Festival dates | Real (Government of India holiday lists; other festivals from public calendars) |
| That the peak is in Diwali week | Mentor decision, supported by most sources above |
| **Size of the Diwali peak, of the festival weeks and of the offers** | **Assumption** |

The festivals follow a **simulated** Indian FMCG sample dataset (Brightleaf Foods). None of its sales or ad numbers are used. IPL and the summer season were left out, because they fit a snack brand and not home care. In the sample the best Diwali weeks are 1.25–1.4 times a usual week in all outlets. We use 1.5, because our sales come from online shops, which rise more in the festive season: Redseer estimates about 3.5 times normal for all online products in the first 11 days of the 2025 festive sale. For home care, [Bizom](https://bizom.com/blog/festive-cheer-reflected-in-indias-consumer-habits-and-market-growth/) reports steady festive growth without a big jump. We found no public weekly figure for Indian home care.

**So the festive lift and the offers are not findings of this project.** They are assumptions of the dataset. A festival and its offer fall in the same week, so the model cannot separate the two exactly.

## Does the size of the peak matter?

Tested on 28 December with version 2.0 (peak one week earlier); not repeated for version 3.0 (`DIWALI_PEAK=1.3 make dataset`, then `make features train evaluate-model`):

| Diwali peak | MAPE, last 12 weeks | Sales from ads | Shopping ROI (90% range) | Meta ROI (lift test 1.86) |
|---|---|---|---|---|
| 1.3 times | 6.0% | 30% | 7.0 (2.9–11.7) | 2.76 |
| **1.5 times (version 2.0)** | **6.2%** | **33%** | **8.0 (4.1–12.4)** | **2.59** |
| 2.0 times | 5.7% | 36% | 9.6 (5.6–14.0) | 2.27 |

The forecast error hardly changes. **The Shopping ROI does**, so a part of it comes from our choice.

## What changed in the results

| | Version 1.0, Western season (23 Dec) | Version 2.0, peak before Diwali week (28 Dec) | **Version 3.0, peak in Diwali week, offers, no festival below normal (2 Jan)** |
|---|---|---|---|
| MAPE, last 12 weeks | 9.0% | 6.2% | **7.2%** |
| MAPE, 5 earlier periods | 10.1% | 8.0% | **7.8%** |
| Meta ROI (lift test 1.86, 90%: −1.28 to 4.99) | 1.98 | 2.59 | **2.84** |
| Sales from ads | 17% | 33% (90%: 21–47%) | **35% (90%: 23–49%)** |
| Shopping ROI | 3.0 (0.3–6.9) | 8.0 (4.1–12.4) | **8.4 (4.7–12.9)** |
| Gain of the recommended plan | +₹14 crore (−20 to +55) | +₹59 crore (+18 to +100) | **+₹62 crore (+22 to +101)** |

- **TV, Outdoor and Sampling** also run before the festivals in version 3.0, with the largest campaign in Diwali week and the same yearly budget ([rule 7](synthetic_data_assumptions.md)).
- **Moving the peak by one week changes little.** The ads share, the ROIs and the plan stay almost the same. The error on the last 12 weeks is higher, because Holi and Id-ul-Fitr 2024 are in them and were raised.
- **Why the MAPE fell from version 1.0:** the very high November weeks are gone, so the model can follow the growth of sales with a trend that bends at 4 dates.
- **Why the ROI of Shopping rose:** without the big peaks there is less noise, so the model trusts the weekly link between Shopping spend and sales more. That link can also mean that brands spend more on Shopping when demand is already high. An ROI of 8 is high, so it needs a lift test before anyone acts on it.

**Without the season change, ads bring 16% of sales and not 35%.** The full comparison, with media and non-media side by side: [`docs/model/season_test.md`](../model/season_test.md) (`make season-test`).

`INDIAN_SEASON=off make dataset` gives the earlier data.
