"""Build analysis-ready extracts of Oracle's SH data for Sage Pilot, each re-read and reconciled after it is written.

    python src/build_sage_extracts.py [--data DIR] [--out DIR]

Parquet (Sage Pilot's local Desktop loader opens .parquet directly):
  sh_sales_enriched.parquet   one row per sale with product, price, channel, customer, country, promotion, cost, profit
  sh_sales_cube.parquet       month x channel x category x product x country x promotion totals
  sh_customers.parquet        one row per buyer: recency, frequency, spend, demographics, affinity card
CSV (web upload: .csv/.xlsx/.xls, at most 50 MB each):
  sh_sales_cube.csv, sh_customers.csv, sh_comments.csv, sh_sales_<year>.csv (one year of sale-level detail each)
MANIFEST.txt documents every file, the column dictionary, the annual-revenue check and the data-quality notes.

Every file must reconcile to the source control totals (row count and total AMOUNT_SOLD), computed from the
source tables at run time. Annual revenue is compared with the expected benchmarks and reported; a mismatch
stops the build for investigation — numbers are never adjusted to match.
"""
import argparse
import sys
from datetime import datetime
from pathlib import Path

import duckdb

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
WEB_LIMIT = 50 * 1024 * 1024
BENCHMARK_SALES_M = {2019: 24.08, 2020: 22.22, 2021: 23.77, 2022: 28.14}   # expected annual sales, $ million

ap = argparse.ArgumentParser()
ap.add_argument("--data", type=Path, default=ROOT / "data" / "oracle_sh")
ap.add_argument("--out", type=Path, default=ROOT / "outputs" / "sage_pilot")
args = ap.parse_args()
args.out.mkdir(parents=True, exist_ok=True)

con = duckdb.connect()
for t in ["sales", "costs", "customers", "products", "channels", "countries", "supplementary_demographics"]:
    con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{(args.data / f'{t}.csv').as_posix()}')")
con.execute("CREATE OR REPLACE TABLE sales AS "      # DQ-01: trailing spaces make AMOUNT_SOLD text
            "SELECT * REPLACE (CAST(TRIM(amount_sold) AS DECIMAL(10, 2)) AS amount_sold) FROM sales")


def one(sql):
    return con.execute(sql).fetchall()[0][0]


SOURCE_ROWS = one("SELECT COUNT(*) FROM sales")
SOURCE_AMOUNT = round(float(one("SELECT SUM(amount_sold) FROM sales")), 2)

# DQ-12: six products share the name "Team shirt" (one per cricket team); the description is unique,
# so the product label adds it whenever a name is not unique.
con.execute("""CREATE TABLE product_labels AS
    SELECT prod_id,
           CASE WHEN COUNT(*) OVER (PARTITION BY prod_name) > 1 THEN prod_name || ' - ' || prod_desc
                ELSE prod_name END AS product
    FROM products""")

con.execute("""CREATE TABLE enriched AS
    SELECT s.time_id AS sale_date, year(s.time_id) AS year, month(s.time_id) AS month,
           strftime(s.time_id, '%Y-%m') AS year_month,
           pl.product, p.prod_subcategory AS subcategory, p.prod_category AS category,
           ch.channel_desc AS channel, s.cust_id AS customer_id,
           co.country_name AS country, co.country_region AS region,
           CASE WHEN s.promo_id = 999 THEN 'No promotion' ELSE 'Promotion' END AS promotion,   -- DQ-03
           s.amount_sold::DOUBLE AS amount_sold,
           c.unit_cost * s.quantity_sold AS cost,                                              -- NULL: DQ-04
           s.amount_sold::DOUBLE - c.unit_cost * s.quantity_sold AS profit,
           s.prod_id AS product_id, p.prod_desc AS product_description,
           c.unit_price AS unit_price,                    -- recorded price for product/day/channel/promotion (DQ-11)
           p.prod_list_price AS list_price
    FROM sales s
    JOIN products p USING (prod_id)
    JOIN product_labels pl USING (prod_id)
    JOIN channels ch USING (channel_id)
    JOIN customers cu USING (cust_id)
    JOIN countries co ON co.country_id = cu.country_id
    LEFT JOIN costs c USING (prod_id, time_id, promo_id, channel_id)
    ORDER BY sale_date, product_id, customer_id""")

con.execute("""CREATE TABLE cube AS
    SELECT year_month, year, channel, category, product, country, region, promotion,
           COUNT(*) AS sales_rows, ROUND(SUM(amount_sold), 2) AS amount_sold,
           COUNT(cost) AS costed_rows, ROUND(SUM(cost), 2) AS cost, ROUND(SUM(profit), 2) AS profit,
           ROUND(AVG(amount_sold), 2) AS avg_sale_price, ANY_VALUE(list_price) AS list_price
    FROM enriched
    GROUP BY year_month, year, channel, category, product, country, region, promotion
    ORDER BY year_month, channel, category, product, country, promotion""")

con.execute("""CREATE TABLE buyers AS
    WITH s AS (SELECT customer_id, MIN(sale_date) AS first_purchase, MAX(sale_date) AS last_purchase,
                      COUNT(*) AS purchases, ROUND(SUM(amount_sold), 2) AS spend
               FROM enriched GROUP BY customer_id),
         last_day AS (SELECT MAX(sale_date) AS d FROM enriched)
    SELECT s.customer_id, s.first_purchase, s.last_purchase,
           date_diff('day', s.last_purchase, (SELECT d FROM last_day)) AS days_since_last_purchase,
           s.purchases, s.spend, cu.cust_gender AS gender, cu.cust_year_of_birth AS year_of_birth,
           COALESCE(cu.cust_marital_status, 'unknown') AS marital_status,                  -- DQ-05
           COALESCE(cu.cust_income_level, 'unknown') AS income_level, co.country_name AS country,
           co.country_region AS region, d.affinity_card, d.education, d.occupation,
           d.household_size                                                                -- DQ-09: a category
    FROM s JOIN customers cu ON cu.cust_id = s.customer_id
    JOIN countries co ON co.country_id = cu.country_id
    LEFT JOIN supplementary_demographics d ON d.cust_id = s.customer_id
    ORDER BY s.spend DESC, s.customer_id""")

con.execute("""CREATE TABLE comments AS
    SELECT comments AS comment, COUNT(*) AS customers, SUM(affinity_card) AS affinity_card_holders
    FROM supplementary_demographics WHERE comments IS NOT NULL
    GROUP BY comments ORDER BY customers DESC, comment""")                                # DQ-10

years = [r[0] for r in con.execute("SELECT DISTINCT year FROM enriched ORDER BY year").fetchall()]
outputs = [("sh_sales_enriched.parquet", "enriched", "SELECT * FROM enriched", "Local Desktop loader: full sale-level dataset"),
           ("sh_sales_cube.parquet", "cube", "SELECT * FROM cube", "Local Desktop loader: fast aggregate questions"),
           ("sh_customers.parquet", "buyers", "SELECT * FROM buyers", "Local Desktop loader: customer analysis"),
           ("sh_sales_cube.csv", "cube", "SELECT * FROM cube", "Web upload: most business questions"),
           ("sh_customers.csv", "buyers", "SELECT * FROM buyers", "Web upload: customer analysis"),
           ("sh_comments.csv", "comments", "SELECT * FROM comments", "Web upload: comment sentiment/themes")]
outputs += [(f"sh_sales_{y}.csv", "enriched", f"SELECT * FROM enriched WHERE year = {y}", f"Web upload: {y} sale-level detail")
            for y in years]

# ------------------------------------------------------------------ write, then re-read every file and reconcile
problems, rows_out = [], []
for name, table, sql, use in outputs:
    path = args.out / name
    fmt = "(FORMAT PARQUET, COMPRESSION ZSTD)" if name.endswith(".parquet") else "(HEADER, DELIMITER ',')"
    con.execute(f"COPY ({sql}) TO '{path.as_posix()}' {fmt}")
    reader = f"read_parquet('{path.as_posix()}')" if name.endswith(".parquet") else f"read_csv_auto('{path.as_posix()}')"
    n = one(f"SELECT COUNT(*) FROM {reader}")
    size = path.stat().st_size
    if table in ("enriched", "cube", "buyers"):
        measure = {"enriched": "SUM(amount_sold)", "cube": "SUM(amount_sold)", "buyers": "SUM(spend)"}[table]
        amount = round(float(one(f"SELECT {measure} FROM {reader}")), 2)
        sale_rows = one(f"SELECT SUM(sales_rows) FROM {reader}") if table == "cube" else \
            one(f"SELECT SUM(purchases) FROM {reader}") if table == "buyers" else n
        scope = SOURCE_ROWS, SOURCE_AMOUNT
        if name.startswith("sh_sales_") and name[9:13].isdigit():
            y = int(name[9:13])
            scope = (one(f"SELECT COUNT(*) FROM sales WHERE year(time_id) = {y}"),
                     round(float(one(f"SELECT SUM(amount_sold) FROM sales WHERE year(time_id) = {y}")), 2))
        if (sale_rows, amount) != scope:
            problems.append(f"{name}: {sale_rows:,} sales / ${amount:,.2f} vs source {scope[0]:,} / ${scope[1]:,.2f}")
    if name.endswith(".csv") and size > WEB_LIMIT:
        problems.append(f"{name}: {size / 1e6:.1f} MB is over the 50 MB web upload limit")
    rows_out.append((name, n, size, use))

if sum(one(f"SELECT COUNT(*) FROM read_csv_auto('{(args.out / f'sh_sales_{y}.csv').as_posix()}')") for y in years) != SOURCE_ROWS:
    problems.append("yearly CSVs do not add up to the source row count")

annual = con.execute("SELECT year, COUNT(*), ROUND(SUM(amount_sold) / 1e6, 2) FROM read_parquet("
                     f"'{(args.out / 'sh_sales_enriched.parquet').as_posix()}') GROUP BY year ORDER BY year").fetchall()
for y, _, m in annual:
    if y in BENCHMARK_SALES_M and m != BENCHMARK_SALES_M[y]:
        problems.append(f"{y} sales ${m}M differ from the ${BENCHMARK_SALES_M[y]}M benchmark — investigate")

# ------------------------------------------------------------------ data-quality findings, computed
dq = {
    "no_cost_rows": one("SELECT COUNT(*) FROM enriched WHERE cost IS NULL"),
    "no_cost_amount": round(float(one("SELECT SUM(amount_sold) FROM enriched WHERE cost IS NULL")), 2),
    "price_diff_rows": one("SELECT COUNT(*) FROM enriched WHERE unit_price IS NOT NULL AND amount_sold <> unit_price"),
    "price_diff_products": one("SELECT COUNT(DISTINCT product_id) FROM enriched WHERE unit_price IS NOT NULL AND amount_sold <> unit_price"),
    "price_diff_days": one("SELECT COUNT(DISTINCT sale_date) FROM enriched WHERE unit_price IS NOT NULL AND amount_sold <> unit_price"),
    "shared_names": one("SELECT COUNT(*) FROM (SELECT prod_id, COUNT(*) OVER (PARTITION BY prod_name) n FROM products) WHERE n > 1"),
    "duplicate_sales": one("SELECT COALESCE(SUM(n - 1), 0) FROM (SELECT COUNT(*) n FROM sales GROUP BY prod_id, cust_id, time_id, "
                           "channel_id, promo_id, quantity_sold, amount_sold HAVING COUNT(*) > 1)"),
    "products": one("SELECT COUNT(DISTINCT product_id) FROM enriched"),
    "buyers": one("SELECT COUNT(*) FROM buyers"),
    "first_day": one("SELECT MIN(sale_date) FROM enriched"), "last_day": one("SELECT MAX(sale_date) FROM enriched"),
}
columns = con.execute("DESCRIBE enriched").fetchall()

lines = ["ORACLE SH EXTRACTS FOR SAGE PILOT",
         f"Generated {datetime.now():%Y-%m-%d %H:%M} by src/build_sage_extracts.py from {args.data}",
         f"Source control totals: {SOURCE_ROWS:,} sales rows · ${SOURCE_AMOUNT:,.2f} AMOUNT_SOLD · "
         f"{dq['first_day']} to {dq['last_day']}",
         f"Status: {'ALL FILES RECONCILED' if not problems else 'PROBLEMS FOUND - see end of file'}", "",
         "FILES", f"{'File':<28} {'Rows':>9} {'Size':>9}  Use"]
lines += [f"{n:<28} {r:>9,} {s / 1e6:>7.1f} MB  {u}" for n, r, s, u in rows_out]
lines += ["", "Every file was re-read after writing: sale-level files and the cube add back to the source row count",
          "and total AMOUNT_SOLD; the customer file's spend adds back to the total; each yearly CSV matches its year.",
          "", "ANNUAL SALES (computed from sh_sales_enriched.parquet) vs BENCHMARK",
          f"{'Year':<6} {'Rows':>9} {'Sales $M':>9} {'Benchmark':>10}  Result"]
lines += [f"{y:<6} {n:>9,} {m:>9.2f} {BENCHMARK_SALES_M.get(y, float('nan')):>10.2f}  "
          f"{'match' if BENCHMARK_SALES_M.get(y) == m else 'DIFFERS'}" for y, n, m in annual]
lines += ["", "COLUMNS of sh_sales_enriched (and the yearly CSVs)"]
lines += [f"  {c[0]:<20} {c[1]}" for c in columns]
lines += ["", "DATA-QUALITY NOTES (all records kept)",
          f"  DQ-04  {dq['no_cost_rows']:,} sales (${dq['no_cost_amount']:,.2f}) have no cost row: cost, profit and unit_price are empty.",
          f"  DQ-11  {dq['price_diff_rows']:,} sales differ from the recorded unit_price ({dq['price_diff_products']} products on "
          f"{dq['price_diff_days']} days: the same product sold at more than one price that day). amount_sold is the revenue truth.",
          f"  DQ-12  {dq['shared_names']} products share the name 'Team shirt'; product = name + description keeps them apart.",
          f"         Use product_id to group exactly ({dq['products']} products sold).",
          f"  Dups   {dq['duplicate_sales']:,} identical sales rows found.",
          f"  Buyers {dq['buyers']:,} customers bought something (of 55,500 in the customer table).",
          "  Inventory: the SH schema has no inventory or stock table, so stock-level questions cannot be answered.",
          "  promotion is 'No promotion' for PROMO_ID 999 (DQ-03). household_size is a text category (DQ-09)."]
if problems:
    lines += ["", "PROBLEMS"] + [f"  {p}" for p in problems]
(args.out / "MANIFEST.txt").write_text("\n".join(lines) + "\n")
print("\n".join(lines))
sys.exit(1 if problems else 0)
