"""Re-check every reported number independently before it goes into a report (plan Day 2, 16:00).

    python src/check_results.py

Independent truth: the raw CSVs in data/oracle_sh, read with pandas. No DuckDB database, no extract.
Checks
  A. The Day 2 analysis (reports/data/m2_results.json, from src/analysis.py on DuckDB) against that truth.
  B. Every Sage Pilot answer saved by src/sage_client.py (reports/evidence/sage/*.json):
     1. re-execute    Sage's own SQL, translated MySQL -> DuckDB as Sage does, on the same extract, read-only
     2. faithful      every number in Sage's written answer appears in that result (or its column total)
     3. correct       the key facts of the question, from the independent truth, appear in Sage's result
  C. The 18 earlier Sage answers: summary of Sage_Pilot_Audit_Trail/evidence/revalidation_results.json.
Writes reports/data/check_results.json and reports/02_results_check.md; exits 1 if a check in A fails.
Sage failures are reported, not hidden: they are findings about the AI tool, not errors in this script.
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import duckdb
import pandas as pd
import sqlglot

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
RAW, SAGE, EXTRACTS = ROOT / "data" / "oracle_sh", ROOT / "reports" / "evidence" / "sage", ROOT / "outputs" / "sage_pilot"
TOL = 0.011  # values are compared after rounding to cents / hundredths of a percent

# ------------------------------------------------------------------ independent truth from the raw CSVs
sales = pd.read_csv(RAW / "sales.csv", dtype={"AMOUNT_SOLD": str})
sales["AMOUNT"] = sales.AMOUNT_SOLD.str.strip().astype(float)            # DQ-01: trailing spaces
sales["YEAR"] = sales.TIME_ID.str[:4].astype(int)
costs = pd.read_csv(RAW / "costs.csv")
products = pd.read_csv(RAW / "products.csv")
channels = pd.read_csv(RAW / "channels.csv")
customers = pd.read_csv(RAW / "customers.csv", usecols=["CUST_ID", "COUNTRY_ID"])
countries = pd.read_csv(RAW / "countries.csv")
demo = pd.read_csv(RAW / "supplementary_demographics.csv", usecols=["CUST_ID", "AFFINITY_CARD"])

s = (sales.merge(products[["PROD_ID", "PROD_NAME", "PROD_CATEGORY"]], on="PROD_ID")
     .merge(channels[["CHANNEL_ID", "CHANNEL_DESC"]], on="CHANNEL_ID")
     .merge(customers, on="CUST_ID").merge(countries[["COUNTRY_ID", "COUNTRY_NAME", "COUNTRY_REGION"]], on="COUNTRY_ID")
     .merge(costs, on=["PROD_ID", "TIME_ID", "PROMO_ID", "CHANNEL_ID"], how="left"))
s["COST"] = s.UNIT_COST * s.QUANTITY_SOLD
s["PROFIT"] = s.AMOUNT - s.COST
assert len(s) == 918843 and round(s.AMOUNT.sum(), 2) == 98205831.21, "raw data does not reconcile to the control totals"
TOTAL = s.AMOUNT.sum()


def by(col: str) -> pd.DataFrame:
    g = s.groupby(col).agg(revenue=("AMOUNT", "sum"), rows=("AMOUNT", "size"))
    g["share"] = 100 * g.revenue / TOTAL
    costed = s[s.COST.notna()].groupby(col).agg(profit=("PROFIT", "sum"), costed=("AMOUNT", "sum"))
    g = g.join(costed)
    g["margin"] = 100 * g.profit / g.costed
    return g.sort_values("revenue", ascending=False)


year, channel, category, region, country = by("YEAR"), by("CHANNEL_DESC"), by("PROD_CATEGORY"), by("COUNTRY_REGION"), by("COUNTRY_NAME")
year = year.sort_index()
year["growth"] = 100 * year.revenue.pct_change()
promo = s.assign(P=s.PROMO_ID != 999).groupby("P").agg(rows=("AMOUNT", "size"), ticket=("AMOUNT", "mean"))
promo["share"] = 100 * promo.rows / len(s)
buyers = s.groupby("CUST_ID").agg(spend=("AMOUNT", "sum"), purchases=("AMOUNT", "size")).reset_index().merge(demo, on="CUST_ID", how="left")
aff = buyers.groupby(buyers.AFFINITY_CARD.fillna(-1)).agg(n=("CUST_ID", "size"), spend=("spend", "mean"), purchases=("purchases", "mean"))
products_rev = s.groupby("PROD_NAME").AMOUNT.sum().sort_values(ascending=False)
costed = s[s.COST.notna()]

# ------------------------------------------------------------------ A. the Day 2 analysis
m2 = json.loads((ROOT / "reports" / "data" / "m2_results.json").read_text())
A = []


def check(name: str, reported, truth) -> None:
    ok = reported is not None and abs(float(reported) - float(truth)) <= TOL
    A.append({"check": name, "reported": reported, "truth": round(float(truth), 4), "result": "MATCH" if ok else "MISMATCH"})


check("revenue", m2["kpi"]["revenue"], TOTAL)
check("sales rows", m2["kpi"]["sales_rows"], len(s))
check("profit (costed rows)", m2["kpi"]["profit"], costed.PROFIT.sum())
check("margin % (costed rows)", m2["kpi"]["margin_pct"], 100 * costed.PROFIT.sum() / costed.AMOUNT.sum())
check("uncosted rows (DQ-04)", m2["kpi"]["uncosted_rows"], s.COST.isna().sum())
check("buyers", m2["kpi"]["buyers"], s.CUST_ID.nunique())
for a in m2["annual"]:
    check(f"revenue {a['year']}", a["revenue"], year.revenue[a["year"]])
    if a["growth_pct"] is not None:
        check(f"growth % {a['year']}", a["growth_pct"], year.growth[a["year"]])
for key, table, col in (("channel", channel, "channel"), ("category", category, "category"), ("region", region, "region")):
    for r in m2[key]:
        check(f"{key} {r[col]} revenue", r["revenue"], table.revenue[r[col]])
        check(f"{key} {r[col]} share %", r["share_pct"], table.share[r[col]])
        if r["margin_pct"] is not None:
            check(f"{key} {r[col]} margin %", r["margin_pct"], table.margin[r[col]])
for i, r in enumerate(m2["top_countries"]):
    check(f"country #{i + 1} {r['country']}", r["revenue"], country.revenue.iloc[i])
check("top product revenue", m2["top_products"][0]["revenue"], products_rev.iloc[0])
for r in m2["promotion"]:
    p = r["promotion"] == "Promotion"
    check(f"{r['promotion']} row share %", r["row_share_pct"], promo.share[p])
    check(f"{r['promotion']} average ticket", r["avg_ticket"], promo.ticket[p])
for r in m2["affinity"]:
    code = {"Card holder": 1, "No card": 0, "Unknown": -1}[r["affinity"]]
    check(f"affinity {r['affinity']} buyers", r["buyers"], aff.n[code])
    check(f"affinity {r['affinity']} average spend", r["avg_spend"], aff.spend[code])
bc = {c: s[s.YEAR == 2022].groupby("CHANNEL_DESC").AMOUNT.sum().get(c, 0) - s[s.YEAR == 2021].groupby("CHANNEL_DESC").AMOUNT.sum().get(c, 0)
      for c in ("Internet", "Partners", "Direct Sales")}
for r in m2["bridge_channel"]:
    if r["channel"] in bc:
        check(f"2022 vs 2021 change {r['channel']}", r["change"], bc[r["channel"]])

# ------------------------------------------------------------------ B. Sage Pilot answers
R2 = lambda v: round(float(v), 2)  # noqa: E731
FACTS = {   # question -> key facts (independent truth) that a correct answer's result must contain
    "Total amount by year and the growth % vs the previous year.":
        [R2(v) for v in year.revenue] + [R2(v) for v in year.growth.dropna()],
    "Sales by channel with % share of total sales.": [R2(v) for v in channel.revenue] + [R2(v) for v in channel.share],
    "Sales by category with % share of total sales.": [R2(v) for v in category.revenue] + [R2(v) for v in category.share],
    "Sales by region with % share of total sales.": [R2(v) for v in region.revenue] + [R2(v) for v in region.share],
    "Top 5 countries by amount.": [R2(v) for v in country.revenue.iloc[:5]],
    "Profit and margin % by category.": [R2(v) for v in category.profit] + [R2(v) for v in category.margin],
    "Compare sales rows where promotion = 'No promotion' with all other rows: share of rows (%) and average amount_sold per row for each group.":
        [int(promo.rows[False]), R2(promo.share[False]), R2(promo.ticket[False]), int(promo.rows[True]), R2(promo.share[True]), R2(promo.ticket[True])],
    "Average spend and number of purchases for affinity-card holders vs non-holders.":
        [int(aff.n[1]), R2(aff.spend[1]), R2(aff.purchases[1]), int(aff.n[0]), R2(aff.spend[0]), R2(aff.purchases[0])],
    "What is the total amount sold across all years?": [R2(TOTAL)],
    "Which year had the highest total sales?": [int(year.revenue.idxmax()), R2(year.revenue.max())],
    "Which channel had the highest total sales?": [channel.index[0], R2(channel.revenue.iloc[0])],
    "Which product category had the highest total sales?": [category.index[0], R2(category.revenue.iloc[0])],
    "Which country had the highest total sales?": [country.index[0], R2(country.revenue.iloc[0])],
    "Which product had the highest total sales?": [products_rev.index[0], R2(products_rev.iloc[0])],
    "How many distinct customers bought something?": [int(s.CUST_ID.nunique())],
    "What percentage of sales rows had no promotion?": [R2(promo.share[False])],
}
# Questions without a single right answer (method choices) get re-execution + faithfulness + analyst review only.
REVIEW = {
    "Segment buyers by recency, frequency and spend; compare affinity-card holders.":
        "Sage's summary says affinity-card holders are 'about 940 of 7,059 customers'. 940 is the number of buyers with "
        "a known AFFINITY_CARD value (223 holders + 717 non-holders); 6,119 buyers have no survey record. Semantic error. "
        "Its NTILE ordering has no tie-breaker, so re-executing the SQL can return a different row count (95 or 96).",
    "Forecast 2023 monthly sales by channel.":
        "Method: latest year x (1 + average annual growth) x seasonal share. The annual totals are correct sums of its "
        "monthly rows, but averaging growth rates lets Internet's one-off +257% (2022) drive a +73% forecast, and Tele "
        "Sales (no sales since 2019) is forecast at $416K. Compared with the backtested forecast in reports/04_evaluation.md.",
}

con = duckdb.connect()
con.execute("CREATE SCHEMA excel")
for label in ("sh_sales_enriched", "sh_customers"):
    con.execute(f"CREATE TABLE {label} AS SELECT * FROM read_parquet('{(EXTRACTS / f'{label}.parquet').as_posix()}')")
con.execute("SET enable_external_access = false")
con.execute("SET lock_configuration = true")
SOURCE_TABLE = {"sh_sales_enriched · data (Parquet)": "sh_sales_enriched", "sh_customers · data (Parquet)": "sh_customers"}
NUMBER = re.compile(r"(?<![\w.])-?\d[\d,]*\.?\d*")


def numbers(text: str) -> list[float]:
    found = []
    for token in NUMBER.findall(text or ""):
        value = float(token.replace(",", ""))
        if not (1900 <= value <= 2100 and float(value).is_integer()) and abs(value) not in (0.0, 1.0, 2.0, 3.0, 4.0, 5.0, 10.0):
            found.append(value)   # years and list counters are not reported values
    return found


def contains(values: list, fact) -> bool:
    if isinstance(fact, str):
        return any(isinstance(v, str) and v.strip().lower() == fact.lower() for v in values)
    return any(isinstance(v, (int, float)) and v is not None and abs(round(float(v), 2) - fact) <= TOL for v in values)


def rerun(record: dict) -> tuple[list[str], list[tuple]]:
    table = SOURCE_TABLE[record["sources"][0]]
    sql = sqlglot.parse_one(record["sql"], read="mysql")
    assert isinstance(sql, (sqlglot.exp.Select, sqlglot.exp.Union)) or sql.find(sqlglot.exp.Select), "not a SELECT"
    for node in list(sql.find_all(sqlglot.exp.Table)):
        if node.name.lower() == "records":            # Sage's alias for the selected dataset, quoted or not
            node.replace(sqlglot.exp.to_table(table))
    translated = sql.sql(dialect="duckdb")
    cursor = con.execute(f"SELECT * FROM ({translated}) LIMIT 200")
    return [d[0] for d in cursor.description], cursor.fetchall()


B = []
for path in sorted(SAGE.glob("*.json")):
    for rec in json.loads(path.read_text())["records"]:
        q = rec["question"]
        entry = {"file": path.name, "question": q, "seconds": rec["seconds"], "report_id": rec.get("report_id")}
        if rec.get("error"):
            B.append(entry | {"status": "SAGE ERROR", "detail": rec["error"]}); continue
        if not rec.get("sql") or path.name == "comments.json":
            B.append(entry | {"status": "NO SQL", "detail": "answer without a query (scored elsewhere)"}); continue
        columns, rows = rerun(rec)
        cells = [v for row in rows for v in row] + [sum(v for v in col if isinstance(v, (int, float)))
                                                    for col in zip(*rows) if any(isinstance(v, (int, float)) for v in col)]
        # Totals per value of the first column (e.g. an annual total per channel summed from monthly rows).
        groups: dict = {}
        for row in rows:
            for i, v in enumerate(row[1:], start=1):
                if isinstance(v, (int, float)):
                    groups[(row[0], i)] = groups.get((row[0], i), 0) + v
        cells += list(groups.values())
        stated = numbers(rec["answer"])
        unfaithful = [v for v in stated if not contains(cells, round(v, 2))]
        facts = FACTS.get(q)
        missing = [f for f in facts if not contains(cells, f)] if facts else None
        status = ("REVIEW" if facts is None else "CORRECT" if not missing else "WRONG")
        entry |= {"rows_returned": len(rows), "numbers_stated": len(stated), "numbers_not_in_result": unfaithful,
                  "facts_checked": len(facts or []), "facts_missing": missing, "status": status,
                  "review": REVIEW.get(q)}
        B.append(entry)

# ------------------------------------------------------------------ D. SQL Assistant: Sage-written SQL run locally
# Plan Day 2, 14:45: the SQL is run only on a read-only DuckDB connection, external access off, configuration locked,
# as a single SELECT with a 200-row cap.
assistant = json.loads((SAGE / "sql_assistant.json").read_text())["records"][0]
sql_text = re.search(r"SQL:\s*(.+?;)", assistant["answer"], re.S).group(1)
statements = sqlglot.parse(sql_text, read="duckdb")
assert len([s_ for s_ in statements if s_ is not None]) == 1 and statements[0].find(sqlglot.exp.Select), "not a single SELECT"
ro = duckdb.connect(str(ROOT / "outputs" / "sh.duckdb"), read_only=True)
ro.execute("SET enable_external_access = false")
ro.execute("SET lock_configuration = true")
got = ro.execute(f"SELECT * FROM ({sql_text.rstrip(';')}) LIMIT 200").fetchall()
D = {"sql": sql_text, "rows": [[int(r[0]), float(r[1]), None if r[2] is None else float(r[2])] for r in got],
     "matches_truth": all(abs(float(r[1]) - year.revenue[int(r[0])]) <= TOL and
                          (r[2] is None or abs(float(r[2]) - round(year.growth[int(r[0])], 2)) <= TOL) for r in got)
                      and len(got) == 4}

# ------------------------------------------------------------------ C. earlier Sage answers (audit trail)
reval = json.loads((ROOT / "Sage_Pilot_Audit_Trail" / "evidence" / "revalidation_results.json").read_text())
C = {"reports": reval["reports"], "matched": reval["matched"], "derived_matched": reval["derived_matched"],
     "derived_total": len(reval["derived_figures"]), "run_at": reval["run_at"]}

result = {"A_analysis": {"checks": len(A), "matched": sum(a["result"] == "MATCH" for a in A), "items": A},
          "B_sage": B, "C_earlier_sage": C, "D_sql_assistant": D}
(ROOT / "reports" / "data" / "check_results.json").write_text(json.dumps(result, indent=2, default=str) + "\n")

# ------------------------------------------------------------------ markdown
md = ["# Results check (Day 2)\n",
      "Generated by `src/check_results.py`. Independent truth = the raw CSVs read with pandas (no DuckDB, no extract).\n",
      f"## A. Day 2 analysis: {result['A_analysis']['matched']} / {len(A)} numbers match\n",
      "| Check | Reported | Independent | Result |", "|---|---:|---:|---|"]
md += [f"| {a['check']} | {a['reported']:,.2f} | {a['truth']:,.2f} | {a['result']} |" for a in A]
md += ["", "## B. Sage Pilot answers (2026-12-18 run)\n",
       "Each answer's own SQL was re-executed on the same extract. **Faithful** = every number Sage wrote is in its result. "
       "**Correct** = the question's key facts from the raw data are in its result.\n",
       "| Sage question | Seconds | Result rows | Numbers in text not in result | Key facts | Verdict |", "|---|---:|---:|---|---|---|"]
for b in B:
    if b["status"] in ("SAGE ERROR", "NO SQL"):
        md.append(f"| {b['question'][:90]} | {b['seconds']} | – | – | – | {b['status']}: {b['detail'][:80]} |")
        continue
    facts = "n/a (method choice)" if b["facts_missing"] is None else (
        f"{b['facts_checked']}/{b['facts_checked']}" if not b["facts_missing"] else
        f"{b['facts_checked'] - len(b['facts_missing'])}/{b['facts_checked']}; missing {b['facts_missing']}")
    unf = ", ".join(f"{v:g}" for v in b["numbers_not_in_result"]) or "none"
    md.append(f"| {b['question'][:90]} | {b['seconds']} | {b['rows_returned']} | {unf} | {facts} | **{b['status']}** |")
reviews = [b for b in B if b.get("review")]
if reviews:
    md += ["", "Analyst review notes:"] + [f"- *{b['question']}*: {b['review']}" for b in reviews]
md += ["", "## C. Earlier Sage answers (2026-12-17/18 sessions)\n",
       f"{C['matched']} / {C['reports']} reports and {C['derived_matched']} / {C['derived_total']} derived figures match the source "
       "(`Sage_Pilot_Audit_Trail/evidence/revalidation_results.json`)."]
md += ["", "## D. SQL Assistant: Sage-written SQL run locally on the read-only database\n",
       "Sage Pilot (General / SQL help) wrote this DuckDB query for yearly growth with `LAG()`. It was run unchanged on "
       "`outputs/sh.duckdb` (read-only, external access off, configuration locked, single SELECT, 200-row cap):\n",
       "```sql", D["sql"], "```", "", "| Year | Total amount | Growth % |", "|---:|---:|---:|"]
md += [f"| {r[0]} | {r[1]:,.2f} | {'–' if r[2] is None else f'{r[2]:+.2f}'} |" for r in D["rows"]]
md += ["", f"Matches the independent yearly totals and growth: **{'yes' if D['matches_truth'] else 'NO'}**."]
(ROOT / "reports" / "02_results_check.md").write_text("\n".join(md) + "\n")

print(f"A. analysis: {result['A_analysis']['matched']}/{len(A)} match")
for b in B:
    print(f"B. {b['status']:<10} {b['question'][:70]}  {b.get('facts_missing') or ''} {b.get('numbers_not_in_result') or ''}")
print(f"C. earlier Sage: {C['matched']}/{C['reports']} reports, {C['derived_matched']}/{C['derived_total']} derived")
print(f"D. SQL Assistant query run locally: {len(D['rows'])} rows, matches truth: {D['matches_truth']}")
sys.exit(0 if result["A_analysis"]["matched"] == len(A) else 1)
