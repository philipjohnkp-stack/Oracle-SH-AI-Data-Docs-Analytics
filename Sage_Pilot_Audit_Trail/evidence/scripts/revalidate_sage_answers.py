"""Independently re-compute every number in Sage Pilot's saved SH reports.

Source of truth is outputs/sh.duckdb, built from the raw CSVs by src/load_and_validate.py — not the extract
Sage Pilot read — so a match means Sage Pilot's SQL, the extract and the answer are all consistent with the source.
Reads evidence/sage_reports.json and writes evidence/revalidation_results.json.

Usage: python Sage_Pilot_Audit_Trail/evidence/scripts/revalidate_sage_answers.py
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import duckdb

EVIDENCE = Path(__file__).resolve().parents[1]
REPO = EVIDENCE.parents[1]
TOLERANCE = 0.01  # one cent / 0.01 percentage point; Sage values are summed doubles or ROUND(x, 2)

con = duckdb.connect(str(REPO / "outputs" / "sh.duckdb"), read_only=True)

# Same DQ-12 product label rule as src/build_sage_extracts.py, rebuilt here from the source tables.
LABELLED = """
WITH labels AS (
    SELECT prod_id, CASE WHEN COUNT(*) OVER (PARTITION BY prod_name) > 1 THEN prod_name || ' - ' || prod_desc
                         ELSE prod_name END AS product FROM products),
src AS (
    SELECT s.*, year(s.time_id) AS year, strftime(s.time_id, '%Y-%m') AS year_month, l.product,
           p.prod_category AS category, ch.channel_desc AS channel, c.unit_price,
           s.amount_sold::DOUBLE - c.unit_cost * s.quantity_sold AS profit
    FROM sales s JOIN products p USING (prod_id) JOIN labels l USING (prod_id) JOIN channels ch USING (channel_id)
    LEFT JOIN costs c USING (prod_id, time_id, promo_id, channel_id))
"""

CHECKS = {
    "What were total sales by year?": (
        "SELECT year, SUM(amount_sold) FROM src GROUP BY year ORDER BY year", ["year"], ["total_sales"]),
    "What were total sales in 2019?": (
        "SELECT 'all', SUM(amount_sold) FROM src WHERE year = 2019", [], ["total_sales"]),
    "Which 10 products generated the highest revenue?": (
        "SELECT product, SUM(amount_sold) t FROM src GROUP BY product ORDER BY t DESC LIMIT 10",
        ["product"], ["total_revenue"]),
    "Which product categories performed best by total sales?": (
        "SELECT category, SUM(amount_sold) t FROM src GROUP BY category ORDER BY t DESC", ["category"], ["total_sales"]),
    "What were the monthly sales trends? Show total sales by year_month.": (
        "SELECT year_month, SUM(amount_sold) FROM src GROUP BY year_month ORDER BY year_month",
        ["year_month"], ["total_sales"]),
    "Which 10 customers contributed the most revenue?": (
        "SELECT cust_id, SUM(amount_sold) t, COUNT(*) FROM src GROUP BY cust_id ORDER BY t DESC LIMIT 10",
        ["customer_id"], ["total_revenue", "order_count"]),
    "How did product unit prices change by year? Show average unit_price per year.": (
        "SELECT year, ROUND(AVG(unit_price), 2), COUNT(*) FROM src WHERE unit_price IS NOT NULL GROUP BY year ORDER BY year",
        ["year"], ["avg_unit_price", "n_records"]),
    "Which products show declining performance? Compare 2022 sales with 2021 sales by product and list the biggest declines.": (
        """SELECT product, SUM(amount_sold) FILTER (year = 2021) a, COALESCE(SUM(amount_sold) FILTER (year = 2022), 0) b,
                  b - a, ROUND((b - a) / a * 100, 2)
           FROM src WHERE year IN (2021, 2022) GROUP BY product HAVING b - a < 0 ORDER BY b - a""",
        ["product"], ["sales_2021", "sales_2022", "decline_amount", "decline_pct"]),
}
# Margin was asked three times with two definitions; each is checked against the definition Sage Pilot used.
MARGIN_ALL_REVENUE = ("""SELECT channel, SUM(profit), SUM(amount_sold), 100 * SUM(profit) / SUM(amount_sold)
                         FROM src GROUP BY channel ORDER BY SUM(profit) DESC NULLS LAST""", ["channel"], ["total_profit", "total_revenue|total_sales", "margin_percent"])
MARGIN_COSTED_ROWS = ("""SELECT channel, SUM(profit), 100 * SUM(profit) / SUM(amount_sold) FILTER (profit IS NOT NULL)
                         FROM src GROUP BY channel ORDER BY SUM(profit) DESC NULLS LAST""", ["channel"], ["total_profit", "margin_percent"])


def column(columns: list[str], spec: str) -> int | None:
    return next((columns.index(name) for name in spec.split("|") if name in columns), None)


def compare(document: dict, sql: str, keys: list[str], metrics: list[str]) -> dict:
    columns, rows = document["data"]["columns"], document["data"]["rows"]
    expected = con.execute(LABELLED + sql).fetchall()
    key_index = [column(columns, k) for k in keys]
    # A metric Sage Pilot did not return (e.g. order_count in a later session) is skipped, not failed.
    present = [(position, name, column(columns, name)) for position, name in enumerate(metrics)
               if column(columns, name) is not None]
    metrics = [name for _, name, _ in present]
    sage = [(tuple(row[i] for i in key_index), [row[i] for _, _, i in present]) for row in rows]
    offset = len(keys) if keys else 1
    truth = [(tuple(row[:len(keys)]) if keys else (), [row[offset + p] for p, _, _ in present]) for row in expected]
    mismatches = []
    if [k for k, _ in sage] != [k for k, _ in truth]:
        mismatches.append(f"row keys/order differ: Sage {len(sage)} rows, source {len(truth)} rows")
    for (key, got), (_, want) in zip(sage, truth):
        for name, g, w in zip(metrics, got, want):
            if g is None and w is None:
                continue
            if g is None or w is None or abs(float(g) - float(w)) > TOLERANCE:
                mismatches.append(f"{key} {name}: Sage {g} vs source {w}")
    return {"rows_compared": len(sage), "values_compared": len(sage) * len(metrics),
            "result": "MATCH" if not mismatches else "MISMATCH", "mismatches": mismatches}


reports = json.loads((EVIDENCE / "sage_reports.json").read_text())
results = []
for report in reports:
    document = report["document"]
    question = document["question"]
    entry = {"report_id": report["report_id"], "created_local": report["created_local"], "question": question}
    if question in CHECKS:
        entry.update(method="independent DuckDB query on source tables", **compare(document, *CHECKS[question]))
    elif question == "What were profit and margin percent by channel?":
        costed_only = "CASE WHEN NOT profit IS NULL" in (document.get("sql") or "")
        check = MARGIN_COSTED_ROWS if costed_only else MARGIN_ALL_REVENUE
        entry.update(method="margin = profit / revenue on costed rows only" if costed_only
                     else "margin = profit / all revenue (incl. 2,804 uncosted rows)", **compare(document, *check))
    elif "inventory" in question.lower():
        tables = {name for (name,) in con.execute("SELECT table_name FROM information_schema.tables").fetchall()}
        has_inventory = any("inv" in name.lower() or "stock" in name.lower() for name in tables)
        entry.update(method="schema check: is there any inventory/stock table?", rows_compared=0, values_compared=0,
                     result="MATCH" if not has_inventory else "MISMATCH",
                     mismatches=[] if not has_inventory else ["an inventory table exists"],
                     note=f"Sage Pilot declined: no inventory data. Source tables: {', '.join(sorted(tables))}")
    else:
        entry.update(method="no check defined", result="NOT CHECKED", mismatches=[])
    results.append(entry)

# Figures Sage Pilot derived in its written answers (growth %, ranges, sums) are not in the result rows,
# so its own "Summary accuracy" test flags some of them; each is re-derived here from the source.
GROWTH = "SELECT 100 * (SUM(amount_sold) FILTER (year = {y}) / SUM(amount_sold) FILTER (year = {y} - 1) - 1) FROM src"
TOP10 = "(SELECT SUM(amount_sold)::DOUBLE t FROM sales GROUP BY cust_id ORDER BY t DESC LIMIT 10)"
MONTHS = "(SELECT SUM(amount_sold)::DOUBLE m FROM sales GROUP BY strftime(time_id, '%Y-%m'))"
PRICE = "(SELECT year, ROUND(AVG(unit_price), 2) p FROM src WHERE unit_price IS NOT NULL GROUP BY year)"
DECLINE = ("(SELECT product, SUM(amount_sold) FILTER (year = 2021) a, COALESCE(SUM(amount_sold) FILTER (year = 2022), 0) b "
           "FROM src WHERE year IN (2021, 2022) GROUP BY product HAVING b - a < 0)")
DERIVED = [
    ("e146dc36", "2020 vs 2019 growth %", -7.74, GROWTH.format(y=2020)),
    ("e146dc36", "2021 vs 2020 growth %", 6.96, GROWTH.format(y=2021)),
    ("e146dc36", "2022 vs 2021 growth %", 18.39, GROWTH.format(y=2022)),
    ("adee5525", "sum of 48 monthly totals", 98205831.21, f"SELECT SUM(m) FROM {MONTHS}"),
    ("adee5525", "lowest month 2020-04", 1573272.66, f"SELECT MIN(m) FROM {MONTHS}"),
    ("adee5525", "highest month 2022-12", 2547042.11, f"SELECT MAX(m) FROM {MONTHS}"),
    ("adee5525", "median monthly total", 2045630.87, f"SELECT MEDIAN(m) FROM {MONTHS}"),
    ("4e0cd599", "top-10 customer revenue total", 972279.37, f"SELECT SUM(t) FROM {TOP10}"),
    ("4e0cd599", "top-10 range (max - min)", 9768.34, f"SELECT MAX(t) - MIN(t) FROM {TOP10}"),
    ("4e0cd599", "top-10 mean", 97227.94, f"SELECT AVG(t) FROM {TOP10}"),
    ("5b5ab1f8", "avg unit price change 2020 -> 2021", 12.47,
     f"SELECT MAX(p) FILTER (year = 2021) - MAX(p) FILTER (year = 2020) FROM {PRICE}"),
    ("5b5ab1f8", "avg unit price change 2021 -> 2022", 6.37,
     f"SELECT MAX(p) FILTER (year = 2022) - MAX(p) FILTER (year = 2021) FROM {PRICE}"),
    ("5b5ab1f8", "2022 below 2019 by", 26.22,
     f"SELECT MAX(p) FILTER (year = 2019) - MAX(p) FILTER (year = 2022) FROM {PRICE}"),
    ("5b5ab1f8", "costed sale rows behind the averages", 916039,
     "SELECT COUNT(*) FROM src WHERE unit_price IS NOT NULL"),
    ("7ece9198", "2021 total of declining products", 12712338.26, f"SELECT SUM(a) FROM {DECLINE}"),
    ("7ece9198", "2022 total of declining products", 10258017.08, f"SELECT SUM(b) FROM {DECLINE}"),
    ("df0121dc", "total profit across channels", 20121994.87, "SELECT SUM(profit) FROM src"),
]
derived = []
for report, label, stated, sql in DERIVED:
    actual = float(con.execute(LABELLED + sql).fetchone()[0])
    derived.append({"report_id_prefix": report, "figure": label, "sage_stated": stated, "source": round(actual, 4),
                    "result": "MATCH" if abs(actual - stated) <= TOLERANCE else "MISMATCH"})

summary = {"run_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "duckdb": duckdb.__version__,
           "source": "outputs/sh.duckdb (raw CSVs via src/load_and_validate.py)", "tolerance": TOLERANCE,
           "reports": len(results), "matched": sum(r["result"] == "MATCH" for r in results), "results": results,
           "derived_figures": derived, "derived_matched": sum(d["result"] == "MATCH" for d in derived)}
(EVIDENCE / "revalidation_results.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
for r in results:
    print(f"{r['result']:11} {r['report_id'][:8]} {r.get('values_compared', 0):>4} values  {r['question'][:70]}")
    for m in r["mismatches"][:5]:
        print("            ", m)
for d in derived:
    print(f"{d['result']:11} {d['report_id_prefix']}  {d['figure']}: Sage {d['sage_stated']} vs source {d['source']}")
print(f"{summary['matched']}/{summary['reports']} reports match the source; "
      f"{summary['derived_matched']}/{len(derived)} derived figures match")
