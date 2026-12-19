"""Run the project's Sage Pilot tasks through Sage Pilot's local API and save every answer as evidence.

    python src/sage_client.py day2 | customers | sql_assistant | comments | day4 | forecast | all

Sage Pilot (the project's AI tool) must be running locally on http://127.0.0.1:8502 in local mode, with the SH
extracts loaded (outputs/sage_pilot/*.parquet, see src/build_sage_extracts.py). Each question is sent exactly as
written below; the answer, generated SQL, Sage's own result checks, report id and response time are written to
reports/evidence/sage/<task>.json. Nothing here is trusted until src/check_results.py re-computes it from the source.
Only Oracle's public SH sample data is involved.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())
OUT = ROOT / "reports" / "evidence" / "sage"
BASE = "http://127.0.0.1:8502"
# Sage Pilot dataset ids of the extracts loaded on 2026-12-17 23:36 (audit trail SP-001 to SP-003).
SALES = "parquet:b8866db0c5e2492aaa69d58ca73203cc:0"        # sh_sales_enriched.parquet, 918,843 rows
CUSTOMERS = "parquet:5d3981c7c83b421a84f0dd8a40b9ecc6:0"    # sh_customers.parquet, 7,059 buyers
GENERAL = "general"

TASKS = {
    # Day 2 (plan 10:00-12:00): growth, mix, leaders, profitability, promotions.
    "day2": (SALES, [
        "Total amount by year and the growth % vs the previous year.",
        "Sales by channel with % share of total sales.",
        "Sales by category with % share of total sales.",
        "Sales by region with % share of total sales.",
        "Top 5 countries by amount.",
        "Profit and margin % by category.",
        "Share of rows and average ticket with vs without a promotion.",
    ]),
    # Day 2 (plan 14:00): customer segments and the affinity-card programme.
    "customers": (CUSTOMERS, [
        "Segment buyers by recency, frequency and spend; compare affinity-card holders.",
        "Average spend and number of purchases for affinity-card holders vs non-holders.",
    ]),
    # Day 2 (plan 14:45): SQL Assistant writes the SQL; it is run locally on a read-only connection.
    "sql_assistant": (GENERAL, [
        "Write DuckDB SQL for yearly growth with LAG(): table sales(time_id DATE, amount_sold DECIMAL). "
        "Return year, total amount and growth % vs the previous year.",
    ]),
    # Day 4 (plan 10:00): the 8 data questions of eval/assistant_test_questions.csv are added at run time.
    "day4": (SALES, []),
    # Day 4 (plan 14:00): forecast request.
    "forecast": (SALES, ["Forecast 2023 monthly sales by channel."]),
}

COMMENT_PROMPT = (
    "Label each customer comment below with a sentiment (positive, neutral or negative) and one theme "
    "(price, privacy, affinity card, service or other). Reply with exactly one line per comment in the form "
    "`<number> | <sentiment> | <theme>` and nothing else.\n\n"
)


class Sage:
    def __init__(self) -> None:
        self.http = requests.Session()
        page = self.http.get(BASE + "/", timeout=30)
        page.raise_for_status()
        self.csrf = re.search(r'name="csrf-token" content="([^"]+)"', page.text).group(1)

    def post(self, path: str, body: dict) -> requests.Response:
        return self.http.post(BASE + path, json=body, headers={"X-CSRF-Token": self.csrf}, timeout=300)

    def new_chat(self, source: str) -> None:
        response = self.post("/api/new", {"source": source})
        response.raise_for_status()

    def ask(self, question: str) -> dict:
        for attempt in range(4):
            started = time.perf_counter()
            response = self.post("/api/chat", {"question": question, "allow_external_ai": True})
            seconds = round(time.perf_counter() - started, 1)
            if response.status_code == 429:          # Sage allows 5 analyses a minute per address
                time.sleep(65)
                continue
            break
        record = {"question": question, "asked_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                  "seconds": seconds, "http_status": response.status_code}
        payload = response.json()
        if response.status_code != 200:
            return record | {"error": payload.get("error")}
        message = payload["message"]
        record |= {"answer": message["content"], "report_id": message.get("report_id")}
        if message.get("report_id"):
            document = self.http.get(f"{BASE}/api/reports/{message['report_id']}", timeout=60).json()["document"]
            validation = document.get("validation") or {}
            record |= {
                "title": document.get("title"), "sql": document.get("sql"), "findings": document.get("findings", []),
                "actions": document.get("actions", []), "limitations": document.get("limitations", []),
                "sources": document.get("sources", []), "processing": document.get("processing"),
                "validation": {"label": validation.get("label"), "passed": validation.get("passed"),
                               "total": validation.get("total"),
                               "not_passed": [f"{t['name']}: {t['status']}" for t in validation.get("tests", [])
                                              if t["status"] != "pass"]},
                "performance": document.get("performance"),
            }
        return record


def comment_batches(size: int = 15) -> list[tuple[list[str], str]]:
    comments = pd.read_csv(ROOT / "outputs" / "sage_pilot" / "sh_comments.csv")["comment"].tolist()
    batches = []
    for start in range(0, len(comments), size):
        chunk = comments[start:start + size]
        lines = "\n".join(f"{start + i + 1}. {text}" for i, text in enumerate(chunk))
        batches.append((chunk, COMMENT_PROMPT + lines))
    return batches


def run(task: str) -> Path:
    sage = Sage()
    records: list[dict] = []
    if task == "comments":
        for chunk, prompt in comment_batches():
            sage.new_chat(GENERAL)                  # a fresh conversation per batch: no carry-over between batches
            records.append(sage.ask(prompt) | {"comments": chunk})
            print(f"{records[-1]['http_status']} {records[-1]['seconds']:>6}s  comments batch of {len(chunk)}", flush=True)
    else:
        source, questions = TASKS[task]
        if task == "day4":
            tests = pd.read_csv(ROOT / "eval" / "assistant_test_questions.csv")
            questions = tests.loc[tests.route == "data", "question"].tolist()
        sage.new_chat(source)
        for question in questions:
            records.append(sage.ask(question))
            print(f"{records[-1]['http_status']} {records[-1]['seconds']:>6}s  {question[:80]}", flush=True)
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{task}.json"
    path.write_text(json.dumps({"task": task, "sage_url": BASE, "run_at": datetime.now().astimezone().isoformat(
        timespec="seconds"), "records": records}, indent=2, ensure_ascii=False) + "\n")
    return path


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("task", choices=[*TASKS, "comments", "all"])
    names = list(TASKS) + ["comments"] if (task := ap.parse_args().task) == "all" else [task]
    for name in names:
        print(f"== {name} -> {run(name).relative_to(ROOT)}", flush=True)
    sys.exit(0)
