# Sage Pilot audit trail

An evidence-based record of **what Sage Pilot actually did on this project, when it did it, what it produced, and how
the results were validated**. Sage Pilot is the AI data assistant (Azure OpenAI) used for analysis.

Every entry is either **VERIFIED** (backed by a record from Sage Pilot's own stores, a file hash or a git commit) or
**NOT VERIFIED** (planned or claimed, but no record exists). No prompt, response, timestamp or activity was reconstructed.

**Start with [`audit_summary.md`](audit_summary.md).**

## Contents

| File | What it holds |
|---|---|
| [`audit_summary.md`](audit_summary.md) | Conclusion; verified vs not-verified activities; contribution by day; AI recommendations and what happened to them; logging before and after |
| [`sage_activity_log.csv`](sage_activity_log.csv) | One row per activity (21 verified, 13 not verified) with the 13 required fields: time, project day, task, prompt, response, data source, processing, outputs, validation, human action, result, evidence, commit |
| [`prompts_and_responses.md`](prompts_and_responses.md) | The 18 prompts and Sage Pilot's answers, findings, recommended actions and generated SQL, verbatim |
| [`data_processing_evidence.md`](data_processing_evidence.md) | Lineage from raw CSVs to extracts to Sage datasets to answers, with hashes proving which file Sage analysed |
| [`validation_results.md`](validation_results.md) | The project's checks, Sage's self-checks, and the independent re-computation of every Sage number |
| [`human_intervention_log.md`](human_intervention_log.md) | Human decisions, re-runs, the Sage Pilot code change, missing approvals |
| [`evidence/`](evidence/README.md) | Raw exports, log extract, hashes, code diff, git log and the scripts that produced them |

## Sources inspected

| Source | Found |
|---|---|
| Sage Pilot local store `~/ai_sql_assistant/instance/studio.sqlite3` | 3 SH datasets, 3 chats, 18 reports |
| Sage Pilot local store `instance/local-sage.sqlite3` | nothing project-related |
| Sage Pilot `logs/app.log*` | 51 lines from the running app on 12-16 to 12-18 |
| Sage Pilot dataset files `instance/parquet/datasets/` | 3 Parquet copies, hash-identical to `outputs/sage_pilot/` |
| Sage Pilot source code (git) | uncommitted change of 12-18 00:06–00:12 |
| This repository and its GitHub history | 6 commits (12-16 to 12-17); no Sage outputs committed |
| `Project Oracle/Sage Pilot Uploads/`, `Oracle_Execution Plan/` | an earlier extract build; the project plan |
| Screenshots, exports or PDFs from Sage Pilot (Desktop, Downloads, Documents, Pictures) | none |
| Hosted Sage Pilot on Azure (Application Insights, container logs) | **not accessible to this audit**; activity there is NOT VERIFIED |

## Reproduce

From the repository root, with the project's `.venv`:

```bash
python Sage_Pilot_Audit_Trail/evidence/scripts/export_sage_evidence.py    # re-export from Sage Pilot (read-only)
python Sage_Pilot_Audit_Trail/evidence/scripts/revalidate_sage_answers.py # re-compute every Sage number from outputs/sh.duckdb
python Sage_Pilot_Audit_Trail/evidence/scripts/build_audit_records.py     # rebuild sage_activity_log.csv + prompts_and_responses.md
```

Requirements: `outputs/sh.duckdb` (run `src/load_and_validate.py`), `outputs/sage_pilot/` (run `src/build_sage_extracts.py`),
and Sage Pilot at `~/ai_sql_assistant` (`--sage` to change the path).

## Recording future activity

Sage Pilot now has an **opt-in structured audit log** (`~/ai_sql_assistant/audit_log.py`, tests in
`tests/test_audit_log.py`). It is **off by default** and is not yet committed in the Sage Pilot repository.

When on, every answer, SQL review or approval, report preview, export, dataset load and failed request is appended to
`~/ai_sql_assistant/logs/audit.jsonl` as one JSON line. Each line records the timestamp, project id, session id, user,
request, response (or report reference), SQL, tools, data sources, artifacts, validation outcome, errors and approval
status. Each line also carries the SHA-256 of the previous line, so an edited or deleted entry is detectable.

**Before turning it on, check what data the sessions will use.**

| Setting | Meaning |
|---|---|
| `SAGE_AUDIT_LOG=true` | Turns the log on |
| `SAGE_AUDIT_PROJECT=oracle-sh` | Project identifier on every event |
| `SAGE_AUDIT_CONTENT=metadata` (default) | Prompts and answers are stored only as SHA-256 + length; the report id is the response reference. Safe for confidential data. |
| `SAGE_AUDIT_CONTENT=full` | Prompts, answer summaries and SQL are stored as text. Use only for data cleared for it, such as this project's public SH sample data. |

Secrets (configured passwords, API keys, tokens) and personal data patterns (e-mails, card numbers, IPs, names after
"customer"/"employee") are redacted in both modes. Result rows are never written.

Steps for the remaining Day 2–4 work:

1. Add the three settings to `~/ai_sql_assistant/.env` and restart Sage Pilot. The hosted Azure app needs the code
   deployed and the same settings in its environment.
2. Work in Sage Pilot as usual.
3. After each session, run:
   ```bash
   python Sage_Pilot_Audit_Trail/evidence/scripts/build_audit_records.py --audit-log ~/ai_sql_assistant/logs/audit.jsonl
   ```
   New events become `SP-…` rows marked "VERIFIED (Sage audit log, hash chain intact)", or NOT VERIFIED if the chain is
   broken. The historical export stays frozen at its 2026-12-16 to 12-18 window, so nothing is counted twice.
4. Add each new question to `CHECKS` in `revalidate_sage_answers.py` so its numbers are re-computed from the source.
   Record approvals in `human_intervention_log.md` and link the commit that uses the output.
