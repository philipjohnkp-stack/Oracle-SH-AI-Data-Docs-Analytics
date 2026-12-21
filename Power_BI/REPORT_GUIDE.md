# Oracle SH review: Power BI report build guide

Source: `Power_BI/data/*.csv`, built from the validated DuckDB database by `Power_BI/build_powerbi_data.py`
(`python Power_BI/build_powerbi_data.py` re-creates the files and asserts the control totals).
Build in **Power BI Desktop** (Windows), or publish the CSVs to a Power BI / Fabric workspace and build the model there.
The `.pbix` is **not built yet**; every number below is what the finished report must show.

## 1. Tables (Get data > Text/CSV, then Close & Apply)

| Table | Rows | Grain |
|---|---:|---|
| `fact_sales` | 77,277 | month × product × channel × country × promotion flag (918,843 sales rows aggregated) |
| `fact_customer` | 7,059 | one row per buyer: purchases, spend, recency, RFM scores and segment |
| `dim_product` | 72 | product, category, subcategory |
| `dim_channel` | 5 | channel (Direct Sales, Partners, Internet, Tele Sales) |
| `dim_country` | 35 | country, subregion, region |

Types: `month_start` Date; `amount`, `costed_amount`, `cost`, `spend` Decimal number; `sales_rows`, `purchases`, `recency_days` Whole number.
`costed_amount` and `cost` are filled **only for sales that have a cost row** (2,804 sales have none, DQ-04), so margin is
computed on costed revenue only.

## 2. Date table and relationships

```DAX
Date = ADDCOLUMNS ( CALENDAR ( DATE ( 2019, 1, 1 ), DATE ( 2022, 12, 31 ) ),
    "Year", YEAR ( [Date] ), "Month No", MONTH ( [Date] ), "Month", FORMAT ( [Date], "MMM" ),
    "Year Month", FORMAT ( [Date], "YYYY-MM" ) )
```
Mark `Date[Date]` as the date table; sort `Month` by `Month No`. All relationships one-to-many, single direction:

| One side | Many side |
|---|---|
| `Date[Date]` | `fact_sales[month_start]` |
| `dim_product[PROD_ID]` | `fact_sales[PROD_ID]` |
| `dim_channel[CHANNEL_ID]` | `fact_sales[CHANNEL_ID]` |
| `dim_country[COUNTRY_ID]` | `fact_sales[COUNTRY_ID]` |

`fact_customer` stays standalone (it is at buyer grain, not month grain): use it only with its own slicer on `segment`.

## 3. Measures (DIVIDE everywhere, never `/`)

```DAX
Revenue = SUM ( fact_sales[amount] )
Sales Rows = SUM ( fact_sales[sales_rows] )
Avg Ticket = DIVIDE ( [Revenue], [Sales Rows] )
Costed Revenue = SUM ( fact_sales[costed_amount] )
Profit = [Costed Revenue] - SUM ( fact_sales[cost] )
Margin % = DIVIDE ( [Profit], [Costed Revenue] )
Revenue LY = CALCULATE ( [Revenue], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
Revenue YoY % = DIVIDE ( [Revenue] - [Revenue LY], [Revenue LY] )
Revenue Share % = DIVIDE ( [Revenue], CALCULATE ( [Revenue], ALL ( dim_channel ) ) )
Promoted Share of Rows % =
    DIVIDE ( CALCULATE ( [Sales Rows], fact_sales[promotion] = "Promotion" ), [Sales Rows] )
Buyers = COUNTROWS ( fact_customer )
Revenue per Buyer = DIVIDE ( SUM ( fact_customer[spend] ), [Buyers] )
Segment Revenue Share % = DIVIDE ( SUM ( fact_customer[spend] ), CALCULATE ( SUM ( fact_customer[spend] ), ALL ( fact_customer[segment] ) ) )
```
`Revenue YoY %` needs the marked date table. Do **not** compare the average ticket of promoted and non-promoted rows to
claim a promotion effect: the raw gap ($119.37 vs $106.44) is product mix; like-for-like it is -0.5%.

## 4. Report pages (titles state the finding; slicers: Year, Channel, Region on every page)

### Page 1: "Internet drove a record 2022: $28.1M, +18.4%"
- Cards: Revenue, Revenue YoY %, Profit, Margin %, Avg Ticket, Buyers
- Column chart: Revenue by `Date[Year]`; stacked by `dim_channel[channel]`; Revenue Share % in the tooltip
- Line chart: Revenue by `Date[Year Month]` (stop the Year slicer filtering it, so all 48 months show)

### Page 2: "Soccer leads on margin; Tennis lags"
- Bar: Revenue by `dim_product[category]`; second bar: Margin % by category (Analytics > constant line at the 20.6% overall)
- Table: top 10 `dim_product[product]` by Revenue (Top N filter), with Margin %
- Matrix: `dim_channel[channel]` × `dim_product[category]`, values Revenue YoY %, red-to-green scale

### Page 3: "Fewer buyers, heavier spend: 1,327 at-risk buyers hold 30% of revenue"
- Table or donut: `fact_customer[segment]`, Buyers, Segment Revenue Share %
- Histogram of `fact_customer[spend]` (bins of $5,000)
- Card: Promoted Share of Rows %, with a text note that there is no like-for-like ticket lift
- Slicer: `fact_customer[segment]`

## 5. Checks: the finished report must show these (Year slicer cleared unless stated)

| Card / visual | Expected | Source |
|---|---|---|
| Revenue | $98,205,831.21 | control total |
| Sales Rows | 918,843 | control total |
| Profit / Margin % | $20,121,994.87 / 20.57% | `reports/02_results_check.md` |
| Revenue 2019 / 2020 / 2021 / 2022 | 24,083,914.95 / 22,219,947.66 / 23,765,506.62 / 28,136,461.98 | same |
| Revenue YoY %, 2022 | +18.4% | same |
| Internet share of revenue, 2022 | 23.8% | `reports/data/m2_results.json` |
| Buyers | 7,059 | same |
| Champions: buyers / revenue share | 1,986 / 52.3% | same |
| At-risk high value: buyers / revenue share | 1,327 / 29.9% | same |
| Promoted share of rows | 3.4% | same |

If any card differs, check the relationships and that no slicer is filtering the card, then compare with the CSV totals
printed by `build_powerbi_data.py`.
