"""Build the Power BI source tables for the Oracle SH review from the validated DuckDB database.

    python Power_BI/build_powerbi_data.py        (after python src/load_and_validate.py)

Writes Power_BI/data/*.csv (import each file in Power BI Desktop: Get data > Text/CSV):
  fact_sales.csv     918,843 sales rows aggregated to month x product x channel x country x promotion flag
  fact_customer.csv  one row per buyer: spend, purchases, recency, RFM segment
  dim_product.csv, dim_channel.csv, dim_country.csv
Control totals are asserted: 918,843 rows and $98,205,831.21 (the model must reproduce them in Power BI).
Margins use costed rows only (2,804 sales have no cost row, DQ-04): the model carries costed_amount and cost separately.
"""
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "Power_BI" / "data"
OUT.mkdir(parents=True, exist_ok=True)
con = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True)

con.execute("""CREATE TEMP VIEW base AS
    SELECT s.time_id, s.cust_id, s.prod_id, s.channel_id, cu.country_id, s.promo_id <> 999 AS promoted,
           s.amount_sold AS amount, c.unit_cost::DECIMAL(12, 2) * s.quantity_sold AS cost
    FROM sales s JOIN customers cu USING (cust_id)
    LEFT JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")

con.execute(f"""COPY (
    SELECT date_trunc('month', time_id)::DATE AS month_start, prod_id, channel_id, country_id,
           CASE WHEN promoted THEN 'Promotion' ELSE 'No promotion' END AS promotion,
           COUNT(*) AS sales_rows, ROUND(SUM(amount), 2) AS amount,
           ROUND(SUM(amount) FILTER (cost IS NOT NULL), 2) AS costed_amount, ROUND(SUM(cost), 2) AS cost
    FROM base GROUP BY ALL ORDER BY 1, 2, 3, 4, 5) TO '{OUT / "fact_sales.csv"}' (HEADER, DELIMITER ',')""")

con.execute(f"""COPY (
    WITH c AS (SELECT cust_id, COUNT(*) AS purchases, ROUND(SUM(amount), 2) AS spend, MAX(time_id) AS last_purchase
               FROM base GROUP BY cust_id),
    r AS (SELECT c.*, date_diff('day', last_purchase, (SELECT MAX(time_id) FROM base)) AS recency_days FROM c),
    q AS (SELECT r.*, 5 - NTILE(4) OVER (ORDER BY recency_days, cust_id) AS r_score,
                 NTILE(4) OVER (ORDER BY purchases, cust_id) AS f_score, NTILE(4) OVER (ORDER BY spend, cust_id) AS m_score FROM r)
    SELECT cust_id, purchases, spend, recency_days, r_score, f_score, m_score, CASE
        WHEN r_score >= 3 AND f_score >= 3 AND m_score >= 3 THEN 'Champions'
        WHEN r_score <= 2 AND m_score >= 3 THEN 'At-risk high value'
        WHEN r_score >= 3 THEN 'Recent, lower value' ELSE 'Lapsed, lower value' END AS segment
    FROM q ORDER BY cust_id) TO '{OUT / "fact_customer.csv"}' (HEADER, DELIMITER ',')""")

con.execute(f"""COPY (SELECT prod_id, prod_name AS product, prod_category AS category, prod_subcategory AS subcategory
                       FROM products ORDER BY prod_id) TO '{OUT / "dim_product.csv"}' (HEADER, DELIMITER ',')""")
con.execute(f"""COPY (SELECT channel_id, channel_desc AS channel, channel_class FROM channels ORDER BY channel_id)
                TO '{OUT / "dim_channel.csv"}' (HEADER, DELIMITER ',')""")
con.execute(f"""COPY (SELECT country_id, country_name AS country, country_subregion AS subregion, country_region AS region
                       FROM countries ORDER BY country_id) TO '{OUT / "dim_country.csv"}' (HEADER, DELIMITER ',')""")

# ---- control totals, read back from the files Power BI will import
t = con.execute(f"""SELECT SUM(sales_rows), ROUND(SUM(amount), 2), ROUND(SUM(cost), 2), ROUND(SUM(costed_amount), 2), COUNT(*)
                    FROM read_csv_auto('{OUT / "fact_sales.csv"}')""").fetchone()
buyers = con.execute(f"SELECT COUNT(*), ROUND(SUM(spend), 2) FROM read_csv_auto('{OUT / 'fact_customer.csv'}')").fetchone()
yr = con.execute(f"""SELECT year(month_start), ROUND(SUM(amount), 2) FROM read_csv_auto('{OUT / 'fact_sales.csv'}')
                     GROUP BY 1 ORDER BY 1""").fetchall()
print(f"fact_sales: {t[4]:,} rows -> {t[0]:,} sales, ${t[1]:,.2f}; costed ${t[3]:,.2f}, cost ${t[2]:,.2f}")
print(f"fact_customer: {buyers[0]:,} buyers, ${buyers[1]:,.2f}")
print("revenue by year:", {y: f"{a:,.2f}" for y, a in yr})
assert t[0] == 918_843 and abs(t[1] - 98_205_831.21) < 0.01, "control totals do not reconcile"
assert buyers[0] == 7_059 and abs(buyers[1] - 98_205_831.21) < 0.01
assert abs(t[3] - t[2] - 20_121_994.87) < 0.01, "profit on costed rows does not match the verified 20,121,994.87"
assert dict(yr)[2022] == 28_136_461.98
print("control totals OK")
