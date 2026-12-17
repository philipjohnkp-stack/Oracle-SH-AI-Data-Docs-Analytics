"""Load Oracle's SH sample data into DuckDB and verify it before any analysis.

    python src/load_and_validate.py

Builds outputs/sh.duckdb (tables + views profits, customers_clean, sales_enriched), runs the data-quality and
reconciliation checks, and writes the evidence to reports/01_data_quality_checks.md and
outputs/validation_results.json. Exits with status 1 if any check fails.
"""
import json
import platform
import sys
from datetime import datetime
from pathlib import Path

import duckdb

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
DATA, OUT, REPORTS = ROOT / "data" / "oracle_sh", ROOT / "outputs", ROOT / "reports"
OUT.mkdir(exist_ok=True)
REPORTS.mkdir(exist_ok=True)

TABLES = ["sales", "costs", "customers", "products", "channels", "countries", "promotions", "times",
          "supplementary_demographics"]
EXPECTED_ROWS = {"sales": 918843, "costs": 82112, "customers": 55500, "products": 72, "channels": 5,
                 "countries": 35, "promotions": 503, "times": 1826, "supplementary_demographics": 4500}
CONTROL_ROWS, CONTROL_AMOUNT = 918843, 98205831.21

db_path = OUT / "sh.duckdb"
db_path.unlink(missing_ok=True)
con = duckdb.connect(str(db_path))


def one(sql):
    return con.execute(sql).fetchall()[0][0]


for t in TABLES:
    con.execute(f"CREATE TABLE {t} AS SELECT * FROM read_csv_auto('{(DATA / f'{t}.csv').as_posix()}')")

# DQ-01: every sales line ends with trailing spaces, so AMOUNT_SOLD is inferred as text. Fix it in the load step.
raw_amount_type = one("SELECT data_type FROM information_schema.columns "
                      "WHERE table_name = 'sales' AND column_name = 'AMOUNT_SOLD'")
con.execute("CREATE OR REPLACE TABLE sales AS "
            "SELECT * REPLACE (CAST(TRIM(amount_sold) AS DECIMAL(10, 2)) AS amount_sold) FROM sales")

# ------------------------------------------------------------------ views
con.execute("""CREATE VIEW profits AS
    SELECT s.*, c.unit_cost, c.unit_price,
           c.unit_cost * s.quantity_sold                 AS total_cost,
           s.amount_sold - c.unit_cost * s.quantity_sold AS profit
    FROM sales s JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")      # DQ-04: inner join, as Oracle's view
con.execute("""CREATE VIEW customers_clean AS
    SELECT * EXCLUDE (cust_src_id, cust_eff_to)                                         -- DQ-06: always empty
             REPLACE (COALESCE(cust_marital_status, 'unknown') AS cust_marital_status,  -- DQ-05
                      COALESCE(cust_income_level, 'unknown') AS cust_income_level)
    FROM customers""")
con.execute("""CREATE VIEW sales_enriched AS
    SELECT s.time_id, year(s.time_id) AS year, month(s.time_id) AS month,
           s.prod_id, p.prod_name, p.prod_subcategory, p.prod_category,
           s.channel_id, ch.channel_desc,
           s.cust_id, co.country_name, co.country_subregion, co.country_region,
           s.promo_id, s.promo_id <> 999 AS has_promotion,                               -- DQ-03
           s.quantity_sold, s.amount_sold,
           c.unit_cost * s.quantity_sold                 AS total_cost,                  -- NULL for DQ-04 rows
           s.amount_sold - c.unit_cost * s.quantity_sold AS profit
    FROM sales s
    JOIN products p USING (prod_id)
    JOIN channels ch USING (channel_id)
    JOIN customers cu USING (cust_id)
    JOIN countries co ON co.country_id = cu.country_id
    LEFT JOIN costs c USING (prod_id, time_id, promo_id, channel_id)""")

# ------------------------------------------------------------------ checks: (area, name, got, expected)
checks = []


def check(area, name, got, expected):
    checks.append({"area": area, "check": name, "result": got, "expected": expected, "ok": got == expected})


for t, n in EXPECTED_ROWS.items():
    check("Row counts", f"{t} rows", one(f"SELECT COUNT(*) FROM {t}"), n)

check("Reconciliation", "sales rows (control total)", one("SELECT COUNT(*) FROM sales"), CONTROL_ROWS)
check("Reconciliation", "total AMOUNT_SOLD (control total)", float(one("SELECT SUM(amount_sold) FROM sales")), CONTROL_AMOUNT)
check("Reconciliation", "sales_enriched rows = sales rows", one("SELECT COUNT(*) FROM sales_enriched"), CONTROL_ROWS)
check("Reconciliation", "sales_enriched amount = sales amount",
      float(one("SELECT SUM(amount_sold) FROM sales_enriched")), CONTROL_AMOUNT)

for t, key in [("customers", "cust_id"), ("products", "prod_id"), ("channels", "channel_id"),
               ("promotions", "promo_id"), ("times", "time_id"), ("countries", "country_id")]:
    check("Keys", f"duplicate {key} in {t}", one(f"SELECT COUNT(*) - COUNT(DISTINCT {key}) FROM {t}"), 0)
for t, key in [("customers", "cust_id"), ("products", "prod_id"), ("channels", "channel_id"),
               ("promotions", "promo_id"), ("times", "time_id")]:
    check("Keys", f"sales with no matching {t} row", one(f"SELECT COUNT(*) FROM sales ANTI JOIN {t} USING ({key})"), 0)
check("Keys", "customers with no matching country", one("SELECT COUNT(*) FROM customers ANTI JOIN countries USING (country_id)"), 0)

check("DQ-01", "AMOUNT_SOLD inferred as text before the fix", raw_amount_type, "VARCHAR")
check("DQ-02", "rows where QUANTITY_SOLD <> 1", one("SELECT COUNT(*) FROM sales WHERE quantity_sold <> 1"), 0)
check("DQ-03", "% of sales rows with no promotion (PROMO_ID 999)",
      round(float(one("SELECT 100.0 * AVG((promo_id = 999)::INT) FROM sales")), 1), 96.6)
check("DQ-03", "PROMO_ID 999 placeholder begin date", str(one("SELECT promo_begin_date FROM promotions WHERE promo_id = 999")), "9999-01-01")
check("DQ-04", "sales rows with no cost row",
      one("SELECT COUNT(*) FROM sales ANTI JOIN costs USING (prod_id, time_id, promo_id, channel_id)"), 2804)
check("DQ-04", "amount on sales rows with no cost row",
      float(one("SELECT SUM(amount_sold) FROM sales ANTI JOIN costs USING (prod_id, time_id, promo_id, channel_id)")), 366554.96)
check("DQ-04", "profits view rows", one("SELECT COUNT(*) FROM profits"), 916039)
check("DQ-05", "customers missing marital status", one("SELECT COUNT(*) FROM customers WHERE cust_marital_status IS NULL"), 17506)
check("DQ-05", "customers missing income level", one("SELECT COUNT(*) FROM customers WHERE cust_income_level IS NULL"), 41)
check("DQ-06", "CUST_SRC_ID non-empty values", one("SELECT COUNT(cust_src_id) FROM customers"), 0)
check("DQ-06", "CUST_EFF_TO non-empty values", one("SELECT COUNT(cust_eff_to) FROM customers"), 0)
check("DQ-07", "customers who bought something", one("SELECT COUNT(DISTINCT cust_id) FROM sales"), 7059)
check("DQ-08", "Catalog channel sales rows",
      one("SELECT COUNT(*) FROM sales JOIN channels USING (channel_id) WHERE channel_desc = 'Catalog'"), 0)
check("DQ-08", "Middle East total amount",
      float(one("SELECT SUM(amount_sold) FROM sales_enriched WHERE country_region = 'Middle East'")), 903.83)
check("DQ-09", "HOUSEHOLD_SIZE distinct text values",
      one("SELECT string_agg(DISTINCT household_size, ', ' ORDER BY household_size) FROM supplementary_demographics"),
      "1, 2, 3, 4-5, 6-8, 9+")
check("DQ-10", "non-empty COMMENTS", one("SELECT COUNT(comments) FROM supplementary_demographics"), 4295)
check("DQ-10", "unique COMMENTS", one("SELECT COUNT(DISTINCT comments) FROM supplementary_demographics"), 44)
check("Views", "customers_clean rows", one("SELECT COUNT(*) FROM customers_clean"), 55500)
check("Views", "customers_clean missing marital status / income",
      one("SELECT COUNT(*) FROM customers_clean WHERE cust_marital_status IS NULL OR cust_income_level IS NULL"), 0)

profit = float(one("SELECT SUM(profit) FROM profits"))
margin = 100 * profit / float(one("SELECT SUM(amount_sold) FROM profits"))
check("Views", "profit on costed rows ($ M)", round(profit / 1e6, 2), 20.12)
check("Views", "margin on costed rows (%)", round(margin, 1), 20.6)
con.close()

# ------------------------------------------------------------------ evidence
failed = [c for c in checks if not c["ok"]]
run = {"run_at": datetime.now().isoformat(timespec="seconds"), "python": platform.python_version(),
       "duckdb": duckdb.__version__, "checks": len(checks), "passed": len(checks) - len(failed), "results": checks}
(OUT / "validation_results.json").write_text(json.dumps(run, indent=2, default=str))


def fmt(v):
    return f"{v:,.2f}" if isinstance(v, float) else f"{v:,}" if isinstance(v, int) else str(v)


lines = ["# Data-quality and reconciliation checks", "",
         f"Generated by `src/load_and_validate.py` on {run['run_at']} · Python {run['python']} · DuckDB {run['duckdb']}", "",
         f"**{run['passed']} of {run['checks']} checks passed.**", "",
         "| Area | Check | Result | Expected | Status |", "|---|---|---:|---:|---|"]
lines += [f"| {c['area']} | {c['check']} | {fmt(c['result'])} | {fmt(c['expected'])} | {'✅' if c['ok'] else '❌'} |" for c in checks]
(REPORTS / "01_data_quality_checks.md").write_text("\n".join(lines) + "\n")

for c in checks:
    print(f"{'OK ' if c['ok'] else 'BAD'} [{c['area']}] {c['check']}: {fmt(c['result'])} (expected {fmt(c['expected'])})")
print(f"\n{run['passed']}/{run['checks']} checks passed -> outputs/sh.duckdb, reports/01_data_quality_checks.md")
sys.exit(1 if failed else 0)
