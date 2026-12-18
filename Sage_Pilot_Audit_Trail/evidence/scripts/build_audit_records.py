"""Build sage_activity_log.csv and prompts_and_responses.md from the evidence files — nothing is typed by hand.

Sources:
  evidence/sage_datasets.json, sage_reports.json, sage_chats.json   historical Sage Pilot records (export_sage_evidence.py)
  evidence/revalidation_results.json                                independent re-computation (revalidate_sage_answers.py)
  --audit-log <path to Sage Pilot logs/audit.jsonl>                  future activity, once SAGE_AUDIT_LOG is on
Planned Sage Pilot activities with no record are listed as NOT VERIFIED rows.

Usage: python Sage_Pilot_Audit_Trail/evidence/scripts/build_audit_records.py [--audit-log ~/ai_sql_assistant/logs/audit.jsonl]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parents[1]
AUDIT = EVIDENCE.parent

COLUMNS = ["activity_id", "verification_status", "date_time_local", "project_day", "task", "user_request",
           "sage_response", "data_source", "processing_performed", "outputs_generated", "validation_performed",
           "human_modifications_or_approvals", "final_result", "evidence_reference", "github_commit"]
SESSIONS = {"155ba5fc690f40f59cc6ba939fbf7a82": "S1", "aa45556637eb41e1875203f285098bc0": "S2",
            "b987852c8938478b8b5d04ac9e94bda8": "S3"}
NO_COMMIT = "None: Sage Pilot outputs are not committed (outputs/ is git-ignored; no report uses them yet)"
EXTRACT_COMMIT = "7671f55 committed src/build_sage_extracts.py, which built this file (the file itself is git-ignored)"
DAY1 = "Day 1 - M1 (plan 15:30: load extract into Sage Pilot)"
DAY1_CHECK = "Day 1 - M1 (plan 15:30: 'Total amount by year' check) / Day 2 growth"
DAY2 = "Day 2 - M2 Analysis in Sage Pilot"

# Activities the plan (Oracle_SH_Project_Plan.md) assigns to Sage Pilot for which no record exists anywhere inspected.
NOT_VERIFIED = [
    (DAY1, "Ask 'How many records are there?' on sh_sales_cube.csv"),
    (DAY2, "Upload sh_sales_cube.csv and sh_customers.csv to the hosted (Azure) Sage Pilot"),
    (DAY2, "Mix: sales by channel, category and region with % share"),
    (DAY2, "Leaders: top 5 countries by amount"),
    (DAY2, "Promotions: share of rows and average ticket with vs without promotion"),
    (DAY2, "Customers: RFM segments and affinity-card comparison on sh_customers (dataset was loaded; no question recorded)"),
    (DAY2, "SQL Assistant: DuckDB SQL for yearly growth with LAG()"),
    (DAY2, "Visualize: charts exported to reports/"),
    (DAY2, "Dashboard: executive KPI dashboard"),
    (DAY2, "Story: five insights and recommendations for leadership"),
    ("Day 3 - M3", "Label the 44 comments (sentiment + theme) on sh_comments.csv and score vs hand labels"),
    ("Day 4 - M4", "Ask the 8 data test questions (eval/assistant_test_questions.csv) and record answer + seconds"),
    ("Day 4 - M4", "Predict: forecast 2023 monthly sales by channel"),
]


def load(name: str):
    return json.loads((EVIDENCE / name).read_text())


def short(text: str, limit: int = 600) -> str:
    text = " ".join(str(text).split())
    return text if len(text) <= limit else text[:limit - 1] + "…"


def day_for(question: str) -> str:
    return DAY1_CHECK if question.startswith(("What were total sales by year", "What were total sales in 2019")) else DAY2


def historical_rows() -> list[dict[str, str]]:
    rows = []
    for number, d in enumerate(load("sage_datasets.json"), start=1):
        sheet = d["info"]["sheets"][0]
        rows.append({
            "activity_id": f"SP-{number:03d}", "verification_status": "VERIFIED",
            "date_time_local": d["registered_local"], "project_day": DAY1,
            "task": f"Load {d['label']} into Sage Pilot (Desktop loader, Parquet)",
            "user_request": "UI action: Desktop > load file (no text prompt)",
            "sage_response": f"Registered dataset {d['dataset_id']}: {sheet['rows']:,} rows x {sheet['columns']} columns, "
                             f"{sheet['coerced']} values coerced",
            "data_source": f"{d['project_file']} (SHA-256 {d['project_file_sha256'][:12]}…)",
            "processing_performed": "parquet.convert + desktop.load (HTTP 201)",
            "outputs_generated": f"Sage dataset {d['dataset_id']}",
            "validation_performed": "Audit: SHA-256 of Sage's stored copy " + ("= " if d["identical"] else "!= ")
                                    + "project extract; row count matches extract_MANIFEST.txt",
            "human_modifications_or_approvals": "Loaded by a user in the Sage UI; user logged as 'anonymous', identity NOT VERIFIED",
            "final_result": "Dataset available to Sage Pilot chats" if d["identical"] else "Loaded file differs from project extract",
            "evidence_reference": "evidence/sage_datasets.json; evidence/sage_app_log_extract.txt "
                                  f"({d['registered_local'][11:19]}); evidence/extract_hashes.txt",
            "github_commit": EXTRACT_COMMIT,
        })
    checks = {r["report_id"]: r for r in load("revalidation_results.json")["results"]}
    asked: dict[str, int] = {}
    for report in load("sage_reports.json"):
        d, session = report["document"], SESSIONS.get(report["chat_id"], report["chat_id"][:8])
        question = d["question"]
        asked[question] = asked.get(question, 0) + 1
        v, perf, check = d.get("validation") or {}, d.get("performance", {}), checks[report["report_id"]]
        not_passed = [f"{t['name']} {t['status']}" for t in v.get("tests", []) if t["status"] != "pass"]
        sage_checks = (f"Sage self-checks {v.get('passed')}/{v.get('total')} ({v.get('label')})"
                       + (f"; not passed: {', '.join(not_passed)}" if not_passed else "")) if v.get("total") else "No result checks (no query ran)"
        human = ["Sage 'reviewed' flag = 0 (no approval recorded in Sage)"]
        if asked[question] > 1:
            human.append(f"question re-asked by a user (ask #{asked[question]})")
        if session == "S3":
            human.append("ran after the uncommitted Sage Pilot code change of 2026-12-18 00:06 (author NOT VERIFIED); see human_intervention_log.md H-06")
        final = "Correct per independent re-computation; not yet used in a committed report"
        if "margin" in question and "CASE WHEN NOT profit IS NULL" not in (d.get("sql") or ""):
            final = ("Arithmetic correct, definition superseded: margin divides by all revenue incl. 730 uncosted Internet "
                     "sales (Internet 19.21%); S3 used costed rows only (19.33%)")
        elif "inventory" in question:
            final = "Correct refusal: the SH schema has no inventory table"
        rows.append({
            "activity_id": f"SP-{len(rows) + 1:03d}", "verification_status": "VERIFIED",
            "date_time_local": report["created_local"], "project_day": day_for(question),
            "task": f"{session}: {d.get('title', 'Sage answer')}", "user_request": question,
            "sage_response": short(d["summary"]),
            "data_source": "; ".join(d.get("sources", [])) + " = outputs/sage_pilot/sh_sales_enriched.parquet",
            "processing_performed": (f"Text-to-SQL ({perf.get('ai_calls')} Azure OpenAI calls, {perf.get('ai_ms')} ms AI); "
                                     f"query {perf.get('query_ms')} ms, {perf.get('rows_returned')} rows") if d.get("sql")
                                    else f"No query; answered by Azure OpenAI ({perf.get('ai_calls')} call)",
            "outputs_generated": f"Sage report {report['report_id']}" + (f" + {d['chart']['kind']} chart spec" if d.get("chart") else ""),
            "validation_performed": f"{sage_checks}. Audit 2026-12-18: {check['result']} vs source "
                                    f"({check.get('values_compared', 0)} values; {check['method']})",
            "human_modifications_or_approvals": "; ".join(human),
            "final_result": final,
            "evidence_reference": f"evidence/sage_reports.json#{report['report_id']}; evidence/sage_chats.json#{report['chat_id']}; "
                                  f"evidence/sage_app_log_extract.txt ({report['created_local'][11:19]}); evidence/revalidation_results.json",
            "github_commit": NO_COMMIT,
        })
    return rows


def verify_chain(path: Path) -> tuple[bool, str]:
    """Same check as Sage Pilot's audit_log.verify_chain, kept here so this script needs no Sage dependencies."""
    previous = "0" * 64
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        entry = json.loads(line)
        stored, link = entry.pop("hash", None), entry.pop("prev_hash", None)
        body = json.dumps(entry, sort_keys=True, ensure_ascii=False, separators=(",", ":"), default=str)
        if link != previous or hashlib.sha256((previous + body).encode("utf-8")).hexdigest() != stored:
            return False, f"line {number}"
        previous = stored
    return True, ""


def future_rows(path: Path, start: int) -> list[dict[str, str]]:
    """Events from Sage Pilot's structured audit log; the hash chain is checked before any row is trusted."""
    intact, problem = verify_chain(path)
    status = "VERIFIED (Sage audit log, hash chain intact)" if intact else f"NOT VERIFIED (audit chain broken: {problem})"
    rows = []
    for event in map(json.loads, path.read_text(encoding="utf-8").splitlines()):
        text = lambda field: (field or {}).get("text") or (f"sha256:{field['sha256'][:12]}… ({field['chars']} chars)" if field else "")
        response = event.get("response") or {}
        validation = event.get("validation") or {}
        rows.append({
            "activity_id": f"SP-{start + len(rows):03d}", "verification_status": status,
            "date_time_local": event["timestamp"], "project_day": "Assign from project plan",
            "task": f"{event['event']} [project {event['project_id']}, session {event['session_id']}]",
            "user_request": text(event.get("request")), "sage_response": short(text(response.get("summary"))),
            "data_source": "; ".join(event["data_sources"]),
            "processing_performed": "tools: " + ", ".join(event["tools"]) + (f"; SQL: {short(text(event.get('sql')), 300)}" if event.get("sql") else ""),
            "outputs_generated": "; ".join(event["artifacts"]) or (f"report {response['report_id']}" if response.get("report_id") else ""),
            "validation_performed": (f"Sage self-checks {validation.get('passed')}/{validation.get('total')} ({validation.get('label')})"
                                     if validation else "") + ("; errors: " + "; ".join(event["errors"]) if event["errors"] else ""),
            "human_modifications_or_approvals": f"approval: {event['approval']}",
            "final_result": "Pending independent re-computation", "evidence_reference": f"{path.name}#{event['event_id']}",
            "github_commit": "Link when the output is committed",
        })
    return rows


def prompts_markdown() -> str:
    checks = {r["report_id"]: r for r in load("revalidation_results.json")["results"]}
    chats = {c["chat_id"]: c for c in load("sage_chats.json")}
    out = ["# Prompts and responses\n",
           "Generated by `evidence/scripts/build_audit_records.py` from Sage Pilot's own stored records "
           "(`evidence/sage_reports.json`, `evidence/sage_chats.json`). Prompts, answers and SQL are verbatim; "
           "nothing was reconstructed. Times are local (−05:00). Result rows are in `sage_reports.json`.\n",
           "| Session | Chat id | Turns | Last activity |", "|---|---|---:|---|"]
    for chat_id, chat in chats.items():
        out.append(f"| {SESSIONS.get(chat_id, '?')} | `{chat_id}` | {len(chat['messages']) // 2} | {chat['last_updated_local']} |")
    out.append("")
    for number, report in enumerate(load("sage_reports.json"), start=1):
        d = report["document"]
        v = d.get("validation") or {}
        check = checks[report["report_id"]]
        out += [f"## {number}. {SESSIONS.get(report['chat_id'])} · {report['created_local']} · {d.get('title', '')}\n",
                f"**Prompt (user):** {d['question']}\n",
                f"**Response (Sage Pilot):** {d['summary']}\n"]
        if d.get("findings"):
            out += ["**Findings:**"] + [f"- {item}" for item in d["findings"]] + [""]
        if d.get("actions"):
            out += ["**Recommended actions (AI-generated; implementation status: see audit_summary.md):**"] + [f"- {item}" for item in d["actions"]] + [""]
        if d.get("sql"):
            out += ["**SQL generated by Sage Pilot:**", "```sql", d["sql"], "```", ""]
        out += [f"- Report id: `{report['report_id']}` · source: {'; '.join(d.get('sources', []))} · {d.get('processing', '')}",
                f"- Sage self-checks: {v.get('passed', 0)}/{v.get('total', 0)} ({v.get('label', 'n/a')}, confidence {v.get('confidence')})"
                + "".join(f"; {t['name']}: {t['status']}" for t in v.get("tests", []) if t["status"] != "pass"),
                f"- Independent re-computation (audit, 2026-12-18): **{check['result']}** ({check.get('values_compared', 0)} values; {check['method']})",
                ""]
    return "\n".join(out)


parser = argparse.ArgumentParser()
parser.add_argument("--audit-log", type=Path, help="Sage Pilot logs/audit.jsonl to append future activity from")
args = parser.parse_args()

rows = historical_rows()
if args.audit_log and args.audit_log.exists():
    rows += future_rows(args.audit_log, len(rows) + 1)
for number, (day, task) in enumerate(NOT_VERIFIED, start=1):
    rows.append({key: "" for key in COLUMNS} | {
        "activity_id": f"NV-{number:03d}", "verification_status": "NOT VERIFIED", "date_time_local": "NOT VERIFIED",
        "project_day": day, "task": task, "user_request": "NOT VERIFIED: no record found",
        "sage_response": "NOT VERIFIED: no record found",
        "evidence_reference": "Searched: Sage studio.sqlite3, local-sage.sqlite3, logs/app.log*, project repo, Sage Pilot Uploads/; hosted Azure logs not accessible",
        "github_commit": "None"})
with (AUDIT / "sage_activity_log.csv").open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=COLUMNS)
    writer.writeheader()
    writer.writerows(rows)
(AUDIT / "prompts_and_responses.md").write_text(prompts_markdown() + "\n", encoding="utf-8")
verified = sum(r["verification_status"].startswith("VERIFIED") for r in rows)
print(f"sage_activity_log.csv: {len(rows)} rows ({verified} verified, {len(rows) - verified} not verified); prompts_and_responses.md written")
