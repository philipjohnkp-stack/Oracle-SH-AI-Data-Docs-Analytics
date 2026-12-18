# Data processing evidence

This file traces the data from the raw CSV files through the project's Python pipeline, into Sage Pilot, and into the
answers Sage Pilot produced. Each step shows who or what did it, when, and the evidence. Times are local (−05:00).

## Lineage

```mermaid
flowchart LR
    A[(data/oracle_sh<br/>9 raw CSVs)] -->|src/load_and_validate.py<br/>12-17 00:04| B[(outputs/sh.duckdb<br/>46/46 checks)]
    A -->|src/build_sage_extracts.py<br/>12-17 23:26| C[outputs/sage_pilot/*.parquet<br/>reconciled to control totals]
    C -->|Sage Pilot Desktop loader<br/>12-17 23:36, SHA-256 identical| D[Sage Pilot datasets<br/>3 Parquet copies]
    D -->|Sage Pilot chat: Azure OpenAI writes SQL,<br/>Sage runs it locally<br/>12-17 23:39 to 12-18 00:11| E[18 Sage reports<br/>prompt, SQL, rows, answer]
    B -->|audit re-computation<br/>12-18| F{18/18 MATCH}
    E --> F
```

## Step by step

| # | Step | Performed by | When | Inputs → outputs | Evidence |
|---|---|---|---|---|---|
| 1 | Source data added to the repository | Git commit by Philip John | 2026-12-16 17:26 | Oracle SH sample schema CSVs → `data/oracle_sh/` | commit `d91b604` (`evidence/project_git_log.txt`) |
| 2 | Load, type fixes and 46 data-quality checks | **Python + DuckDB** (`src/load_and_validate.py`) | 2026-12-17 00:04:07 | 9 CSVs → `outputs/sh.duckdb`; `reports/01_data_quality_checks.md` (46/46 pass) | report header timestamp; commit `7671f55` |
| 3 | First extract build | **Python + DuckDB** (`src/build_sage_extracts.py`) | 2026-12-17 09:35 | Kit copy of the CSVs → extracts; this is the version in `Project Oracle/Sage Pilot Uploads/` | `Sage Pilot Uploads/MANIFEST.txt` line 2 |
| 4 | Script committed | Git commit by Philip John | 2026-12-17 09:37 | `src/build_sage_extracts.py`, `src/load_and_validate.py` | commit `7671f55` |
| 5 | Extracts rebuilt (the version Sage Pilot used) | **Python + DuckDB** (`src/build_sage_extracts.py`) | 2026-12-17 23:26 | `data/oracle_sh` → `outputs/sage_pilot/` (11 files), all re-read and reconciled: 918,843 rows · $98,205,831.21 | `evidence/extract_MANIFEST.txt`, `evidence/extract_hashes.txt` |
| 6 | Extracts loaded into Sage Pilot | **Sage Pilot** (Desktop loader → Parquet store), started by a user in the UI | 2026-12-17 23:36:40–46 | 3 Parquet extracts → Sage datasets `b8866db0…`, `91eb9817…`, `5d3981c7…` | `evidence/sage_datasets.json` (SHA-256 identical), `evidence/sage_app_log_extract.txt` |
| 7 | 18 questions answered | **Sage Pilot**: Azure OpenAI plans the SQL and writes the answer (1–2 AI calls each); Sage runs the SQL locally on the Parquet copy | 2026-12-17 23:39 to 2026-12-18 00:11 | `sh_sales_enriched` dataset → 18 reports (SQL, result rows, chart spec, written answer, self-checks) | `evidence/sage_reports.json`, `evidence/sage_chats.json`, `prompts_and_responses.md` |
| 8 | Independent re-computation | Audit scripts (Python + DuckDB) | 2026-12-18 | `outputs/sh.duckdb` vs `sage_reports.json` → 18/18 MATCH, 17/17 derived MATCH | `evidence/revalidation_results.json`, `validation_results.md` |

## Proof that Sage Pilot analysed the project's own extract

Sage Pilot keeps each loaded dataset as `instance/parquet/datasets/<id>/data/part-00000.parquet`. Their SHA-256 hashes
are byte-identical to the project's files:

| Sage dataset | Rows × columns | SHA-256 (Sage copy = project file) | Project file |
|---|---|---|---|
| `b8866db0c5e2492aaa69d58ca73203cc` | 918,843 × 19 | `abe8f59f0f39c1fb7e9af939fe2dbda43443cad541b2fbee661bb23b6f8a7438` | `outputs/sage_pilot/sh_sales_enriched.parquet` |
| `91eb98173d8e40f9be0e8f077c5f3647` | 77,277 × 15 | `ffee40d3d00a597f93496e81479a82a0b2f6acf6c21aefa848c5bd956ec9b3bb` | `outputs/sage_pilot/sh_sales_cube.parquet` |
| `5d3981c7c83b421a84f0dd8a40b9ecc6` | 7,059 × 16 | `4cbfc42745fafe794688717e63b1bf8462505ed8c11c69e4ffc741b712510d1f` | `outputs/sage_pilot/sh_customers.parquet` |

All 18 recorded questions ran on `sh_sales_enriched`: every chat's source is `parquet:b8866db0…`. No recorded question
used the cube or the customer dataset.

## Who did what

| Work | Tool | Verified |
|---|---|---|
| Loading, type fixes, 46 quality checks, cleaned views | Python + DuckDB | Yes: report and commit `7671f55` |
| Building and reconciling the upload-ready extracts | Python + DuckDB | Yes: MANIFEST and hashes |
| Loading extracts into Sage Pilot | Sage Pilot, started by a user | Yes: Sage dataset store, `app.log` |
| Writing the SQL for 17 questions; declining 1 | Sage Pilot (Azure OpenAI) | Yes: SQL stored in each report |
| Running the SQL and checking the results (8–9 tests) | Sage Pilot (local engine) | Yes: `validation` block in each report |
| Written answers, findings and 56 recommended actions | Sage Pilot (Azure OpenAI) | Yes: report `summary` / `findings` / `actions` |
| Fixing Sage Pilot's margin prompt and rounding between S2 and S3 | A person or tool editing `~/ai_sql_assistant` (uncommitted) | Change: yes. **Author: NOT VERIFIED** |
| Independent check of Sage's numbers | Audit scripts, 2026-12-18 | Yes: `revalidation_results.json` |
| Dashboard, story, charts in `reports/`, forecasts, comment labels | (planned for Sage Pilot) | **NOT VERIFIED**: no record exists |

## Data privacy

- Only Oracle's public SH sample data (MIT licence; a fictional company) was loaded into Sage Pilot, as the plan requires.
- Every answer was "Processed with external Azure OpenAI". This audit did not trace exactly which rows Sage sends to
  the model. Sage's code includes result rows and, on some paths, sampled rows. That is acceptable here only because the
  data is public sample data.
- The evidence files contain no credentials. The exported JSON and log extract were scanned for e-mail addresses,
  passwords, API keys and tokens, and none were found. Customer identifiers are the sample data's numeric IDs.

## The `Sage Pilot Uploads/` folder

`Project Oracle/Sage Pilot Uploads/` holds the **09:35** build of the extracts (step 3), not the 23:26 build Sage used:

- **Parquet files:** the cube and enriched parquet hashes differ from the files Sage loaded. The customer parquet is identical.
- **CSV files:** these were modified between 23:00 and 23:20. Their `year_month` values read `Jan-19` instead of `2019-01`,
  which suggests they were re-saved in a spreadsheet application. The cause is NOT VERIFIED.
- **Upload records:** there is **no record** that any of these files was uploaded to the hosted Sage Pilot, whose logs
  are in Azure and were not accessible to this audit.
