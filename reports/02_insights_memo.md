# Insights memo: SH company sales review 2019–2022

**To:** Leadership · **From:** Data analytics · **Date:** 2026-12-18
**Data:** Oracle SH sample schema (a fictional sports-equipment company): 918,843 sales, $98.2M, 2019–2022.
**How the numbers were produced:**
- **Analysis:** Sage Pilot (AI) and Python/DuckDB.
- **Verification:** every figure below is re-computed independently from the raw CSVs by `src/check_results.py`
  (73/73 analysis numbers match; 15 of 16 checkable Sage answers correct, 1 wrong and excluded).
- **Sources:** each figure's source is given in brackets: `m2_results.json` key, chart, or Sage answer.

## Executive summary

2022 was a record year: **$28.14M, +18.4%**. The growth came almost entirely from the **Internet channel
(+$4.83M, +257%)** while Direct Sales, still 48% of revenue, **shrank 6.1%**. Fewer customers bought (−30%), but each
bought much more, so the business now depends on a smaller, heavier-buying base. Margin is stable at **20.6%**.
Soccer is the most profitable category and Tennis is both the weakest and shrinking. Promotions are small (3.4% of
sales) and show no like-for-like ticket lift.

![KPI dashboard](figures/dashboard.png)

## Five insights

### 1. Internet drove 2022's growth; Direct Sales is in a slow decline
- **2022 vs 2021:** Internet +$4.83M (+256.5%), Partners +$0.41M (+5.4%), Direct Sales −$0.87M (−6.1%).
  Total +$4.37M. [`bridge_channel`]
- **Channel shares:** Internet rose from 7.9% of revenue in 2021 to **23.8%** in 2022. Direct Sales fell from 64.6% (2019)
  to **47.6%** (2022) and has declined every year since 2019 ($15.57M → $13.39M). [`internet_share_by_year`]
- **Breadth:** Internet growth came from every category (+$0.46M to +$1.49M each), so the cause is the channel, not one
  product. Direct Sales lost most in Tennis (−$0.71M) and Cricket (−$0.41M). [`bridge_channel_category`]
- **Sage Pilot** produced the channel shares (58.93% / 26.83% / 13.96% / 0.28%), confirmed independently.

![Channel bridge](figures/growth_bridge_channel.png)

### 2. Soccer leads on growth and margin; Tennis lags on both
- **Category growth, 2022 vs 2021:** Soccer/Football **+46.3% (+$2.00M)**, Golf +31.1%, Baseball +21.6%, Cricket +3.5%,
  **Tennis −9.5% (−$0.50M)**. [`bridge_category`]
- **Margin on costed sales:** Soccer **25.3%** (highest), Golf 21.3%, Baseball 20.8%, Cricket 18.8%, **Tennis 14.9%**
  (lowest). Baseball is the largest category ($31.2M, 31.7% of revenue). [`category`]
- **Sage Pilot** produced the category profit and margin table (costed-rows definition), confirmed independently.

![Category revenue and margin](figures/category_revenue_margin.png)

### 3. Fewer buyers, bigger baskets: growth is concentrated
- **Buyers fell** from 4,598 (2021) to **3,229 (2022)**, −30%. Only 2,738 of 2021's buyers bought again in 2022 (59.5%).
  Revenue per buyer rose **69%** ($5,169 → $8,714). [`buyers_by_year`, `active_2022`]
- **Concentration:** the top 20% of buyers generate **51.7%** of all revenue. "Champions" (recent, frequent, high spend;
  28% of buyers) generate 52.3%. [`pareto_points`, `segments`]
- **At-risk high value:** 1,327 buyers who spent heavily (29.9% of all revenue, average $22,115 each) last bought a
  median of **709 days** before the last sale date. [`segments`]

![Customer concentration](figures/customer_concentration.png)

### 4. Promotions are marginal and show no ticket lift
- **Size:** 3.4% of sales rows and 3.8% of revenue carry a promotion. [`promotion`]
- **Ticket:** the raw average ticket is higher with a promotion ($119.37 vs $106.44). Comparing the same product in the
  same channel, it is **0.5% lower** (169 product-channel pairs). The raw gap is product mix, not promotion effect.
  [`promotion_like_for_like`]
- **Not measurable here:** whether promotions bring *extra* sales; the data has no control group.

### 5. What customers say: price and service are the main complaints
- **Coverage:** Sage Pilot labelled the 44 distinct comments written by 4,295 customers, and agreed with all 12 hand
  labels. [`reports/03_retrieval_evaluation.md` §6]
- **Sentiment:** **47%** of commenting customers are negative. Negative themes, as a share of all commenters: price
  14.4%, service 12.1%, privacy / junk mail 9.5%, affinity card 9.2%.
- **Affinity card:** the most discussed topic (34% of comments), with mixed views. Its effect on spending **cannot be
  measured**: card status is known for only 940 of 7,059 buyers, mostly small buyers. [`affinity`]

## Recommendations

| # | Recommendation | Evidence | Expected value / how to measure |
|---|---|---|---|
| 1 | **Find out what changed in Internet in 2022 and scale it**: campaigns, site changes, assortment | Insight 1 | Internet at its H2-2022 run-rate is worth +$0.75M in 2023 (`forecast.json`); track monthly Internet revenue |
| 2 | **Win back at-risk high-value buyers** with a targeted offer | Insight 3 | 1,327 buyers; recovering 10% at their average spend ≈ $2.9M lifetime value; test vs control |
| 3 | **Fix Tennis**: review its pricing and costs, or reduce its share of Direct Sales effort | Insight 2 | Tennis margin 14.9% vs 20.6% overall; target +3 pts |
| 4 | **Stop broad promotions; run controlled tests** before new spend | Insight 4 | No like-for-like ticket lift; measure incremental volume with holdout groups |
| 5 | **Close data gaps**: cost rows for all sales (2,804 missing: all 2,074 Tele Sales and 730 Internet sales), affinity-card status for all buyers, and an opt-out of junk mail | Insight 5, DQ-04 | Enables channel margin for every channel and a real affinity-card evaluation |

## Outlook

The base-case 2023 forecast is **$28.1M (flat), with a range of $24.7M–$31.6M**. The Internet run-rate scenario gives
$28.9M. Sage Pilot's own forecast ($34.1M) extrapolates the one-off Internet jump and is not used. See
`reports/04_evaluation.md` §4.

## Caveats

- **Data:** the company is fictional sample data.
- **Margins:** cover costed sales only. 2,804 sales ($0.37M) have no cost row, including all Tele Sales, which only
  operated in 2019.
- **Causality:** relationships here are descriptive, not causal.
