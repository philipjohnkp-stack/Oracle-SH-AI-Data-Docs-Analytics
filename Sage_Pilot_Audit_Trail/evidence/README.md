# Evidence

These are raw records exported from Sage Pilot and the project, plus the scripts that produced them. Every summary in
the audit trail points back to one of these files. Sizes and SHA-256 prefixes are as captured on 2026-12-18; re-running
a script regenerates its file, which changes the hash only if the underlying records have changed.

| File | Bytes | SHA-256 (prefix) |
|---|---:|---|
| `sage_datasets.json` | 2,145 | `a340b12bd379f221…` |
| `sage_chats.json` | 8,687 | `4ccde897ad08268b…` |
| `sage_reports.json` | 144,005 | `6791c6f0b4fd901d…` |
| `sage_app_log_extract.txt` | 8,356 | `f59dae7cf15f4872…` |
| `sage_source_hashes.txt` | 1,058 | `99ae42d05f0e56d8…` |
| `sage_pilot_code_change_2026-12-18.diff` | 13,816 | `e2cd760d6e050707…` |
| `extract_MANIFEST.txt` | 3,159 | `80e2a7b88ec5404f…` |
| `extract_hashes.txt` | 1,687 | `8fd0bcdbe49896db…` |
| `project_git_log.txt` | 1,632 | `81c168e26631240c…` |
| `revalidation_results.json` | 10,001 | `ce116591a902612e…` |

## What each file is

| File | Source | Content |
|---|---|---|
| `sage_datasets.json` | Sage `studio.sqlite3` → `parquet_datasets` + the stored Parquet files | The 3 SH datasets Sage registered, row and column counts, registration time, and SHA-256 of Sage's copy vs the project file (`identical: true` for all 3) |
| `sage_chats.json` | Sage `studio.sqlite3` → `chats` | The 3 conversations on the SH dataset (S1, S2, S3): every user prompt and assistant reply, with report ids |
| `sage_reports.json` | Sage `studio.sqlite3` → `reports` | The 18 saved reports: prompt, answer, findings, actions, limitations, **generated SQL**, result rows, chart spec, Sage's validation tests, timings, data source |
| `sage_app_log_extract.txt` | Sage `logs/app.log*`, logger `__main__` only, 12-16 to 12-18 | 51 lines from the running app: start-ups, Desktop scans and loads, Parquet conversions, 18 `report.generate` + `answer.timing` pairs. Lines from Sage's test suite (logger `app`) are excluded |
| `sage_source_hashes.txt` | `app.log`, `studio.sqlite3` | Hashes of the Sage sources at capture. Also documents that a later test run rotated `app.log` to `app.log.1` without changing any line |
| `sage_pilot_code_change_2026-12-18.diff` | `git diff` in `~/ai_sql_assistant` | The uncommitted Sage Pilot change between S2 and S3 (H-06), with file modification times. The author is NOT VERIFIED |
| `extract_MANIFEST.txt` | `outputs/sage_pilot/MANIFEST.txt` | Control totals and reconciliation of the extracts Sage analysed (built 12-17 23:26) |
| `extract_hashes.txt` | `outputs/sage_pilot/` | Size, modification time and SHA-256 of all 11 extract files |
| `project_git_log.txt` | `git log --all` | The 6 commits of this repository. A commit shows a change to the repository, not that Sage Pilot did the work |
| `revalidation_results.json` | `scripts/revalidate_sage_answers.py` | Independent re-computation of every Sage answer and derived figure from `outputs/sh.duckdb` |

## Scripts

| Script | Does | Writes |
|---|---|---|
| `scripts/export_sage_evidence.py` | Reads Sage Pilot's stores **read-only** (`sqlite mode=ro`) | `sage_datasets.json`, `sage_chats.json`, `sage_reports.json`, `sage_app_log_extract.txt` |
| `scripts/revalidate_sage_answers.py` | Re-answers each question with independent SQL on the source database | `revalidation_results.json` |
| `scripts/build_audit_records.py` | Builds the activity log and the prompt record from the files above, and optionally from Sage's future `audit.jsonl` (after checking its hash chain) | `../sage_activity_log.csv`, `../prompts_and_responses.md` |

## Sensitive data check

The exports were scanned for e-mail addresses, passwords, API keys and tokens, and none were found. Sage Pilot's `.env`
files were not opened. During inspection, the `settings` table of `studio.sqlite3` was listed, and it holds Sage's
cookie-signing secret. That value was not written to any file here. The data is Oracle's public SH sample schema (MIT
licence, a fictional company); customer ids are its numeric sample ids.
