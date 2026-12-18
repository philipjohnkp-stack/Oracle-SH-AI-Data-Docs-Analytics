# Audit summary: Sage Pilot on the Oracle SH project

**Audit date:** 2026-12-18 · **Scope:** every Sage Pilot record available on this Mac, plus the project repository and its
GitHub history · **Rule applied:** only records found in Sage Pilot's own stores count as verified; nothing was
reconstructed.

## Conclusion

Sage Pilot's verified work on this project is **one evening's analysis session** on **2026-12-17 23:36 to 2026-12-18
00:11**:

- **Datasets:** it loaded 3 of the project's extracts; their SHA-256 hashes are identical to the files in the project.
- **Questions:** it answered **18 questions** across 3 conversations. It wrote the SQL for 17 and correctly declined the
  inventory question.
- **Accuracy:** every number it produced matches an **independent re-computation from the raw data** (18/18 reports,
  356 values, plus 17/17 derived figures).
- **Correction:** one definitional issue (margin denominator) was found and **corrected in Sage's third session** after a
  change to Sage Pilot's code.

Everything else the project plan assigns to Sage Pilot has **no record** and is **NOT VERIFIED**: the dashboard, story,
charts, SQL Assistant, customer segmentation, comment labelling, test questions and forecast. No Sage Pilot output has
been approved, exported or committed yet.

## 1. Verified Sage Pilot activities

| Activities | When | What Sage Pilot did | Evidence |
|---|---|---|---|
| SP-001 to SP-003 | 12-17 23:36:40–46 | Loaded `sh_sales_enriched` (918,843 rows), `sh_sales_cube` (77,277) and `sh_customers` (7,059) as Parquet datasets | `evidence/sage_datasets.json`, `sage_app_log_extract.txt` |
| SP-004 to SP-013 (S1) | 12-17 23:39–23:45 | 10 questions: yearly and 2019 sales, top 10 products, categories, monthly trend, top 10 customers, unit price by year, inventory (declined), 2022 vs 2021 declines, margin by channel | `prompts_and_responses.md` §1–10 |
| SP-014 to SP-017 (S2) | 12-17 23:50–23:52 | 4 of the S1 questions repeated | §11–14 |
| SP-018 to SP-021 (S3) | 12-18 00:09–00:11 | The same 4 questions on the changed Sage code; corrected margin | §15–18 |

The full record of every activity, with all 13 required fields, is in `sage_activity_log.csv`.

## 2. Evidence that exists

| Evidence | What it proves |
|---|---|
| Sage `studio.sqlite3`: `parquet_datasets`, `chats`, `reports` → `evidence/sage_*.json` | Exact prompts, answers, generated SQL, result rows, Sage's checks and timestamps |
| Sage `logs/app.log` → `evidence/sage_app_log_extract.txt` (51 lines, running app only) | Times of loads and answers, matching report ids, AI call counts and durations |
| SHA-256 hashes (`evidence/sage_datasets.json`, `extract_hashes.txt`) | Sage analysed the project's own extract, byte for byte |
| `evidence/sage_pilot_code_change_2026-12-18.diff` + file times | What changed in Sage Pilot between S2 and S3 |
| `evidence/revalidation_results.json` | Independent confirmation of every Sage number |
| `evidence/project_git_log.txt` | Repository changes: pipeline (`7671f55`) and the Sage-first design decision (`25db424`). Commits do not show Sage Pilot doing anything |

## 3. Activities that cannot be verified

The 13 activities NV-001 to NV-013 in `sage_activity_log.csv` cannot be verified. They include:

- **Day 1–2:** the record-count question, hosted (Azure) uploads, the channel/region mix, top countries, promotions,
  customer segments (the dataset was loaded but no question was recorded), SQL Assistant with `LAG()`, charts in
  `reports/`, the dashboard and the story.
- **Day 3:** comment labelling.
- **Day 4:** the 8 test questions and the forecast.

Also NOT VERIFIED:

- who typed the prompts (Sage logs `anonymous`) and who made the Sage Pilot code change;
- whether anything in `Project Oracle/Sage Pilot Uploads/` was uploaded;
- anything done on the hosted Azure Sage Pilot, whose logs were not accessible;
- Sage Pilot screenshots: none were found on this Mac.

## 4. Day-wise contribution

The plan (`Oracle_SH_Project_Plan.md`) defines Days 1–4. There is no Day 5 or Power BI stage in this project. The plan
does not give calendar dates, so activities are mapped to days by task content.

| | Day 1: M1 data foundation | Day 2: M2 analysis in Sage Pilot | Day 3: M3 document Q&A and comments | Day 4: M4 evaluation and demo |
|---|---|---|---|---|
| **Done manually or by the person** | Schema review; design decision H-01 | Re-asking questions (H-05, H-07); unknown actor's Sage code fix (H-06) | not started | not started |
| **Done with Python / DuckDB / SQL** | `load_and_validate.py` (46/46 checks), `build_sage_extracts.py` (reconciled extracts): commit `7671f55` | none (`check_results.py` and memo not built) | not started (`retrieval.py` missing) | not started |
| **Where Sage Pilot actually contributed** | Loaded the 3 extracts (SP-001 to SP-003); yearly-total check (SP-004/005) | 16 analytical answers with SQL (SP-006 to SP-021) | none recorded | none recorded |
| **What Sage Pilot recommended** | none | 56 actions (see §5) | none | none |
| **What was implemented** | Extracts used as designed | Margin definition fixed in Sage Pilot (H-06); nothing used in a deliverable yet | none | none |
| **What was independently validated** | Extract hashes; control totals | All 18 answers: 18/18 MATCH (H-10, during this audit) | none | none |
| **Evidence** | `extract_MANIFEST.txt`, `sage_datasets.json`, `project_git_log.txt` | `sage_reports.json`, `revalidation_results.json`, code diff | none | none |

Sage Pilot's answers to SP-004, SP-007 and SP-006 already agree with the expected answers to test questions D2 (2022 is
the highest year), D4 (Baseball) and D6 (Lithium Electric Golf Caddy) in `eval/assistant_test_questions.csv`. The formal
Day 4 test has not been run.

## 5. AI-generated recommendations and what happened to them

Sage Pilot generated **56 recommended actions** across 15 answers (full text in `prompts_and_responses.md`):

| Type | Count | Example | Implemented? |
|---|---:|---|---|
| Validate figures, units, coverage or definitions | 22 | "Validate the profit and margin calculations…"; "Investigate why Tele Sales profit and margin are missing" | **Addressed.** Figures were confirmed by the independent re-computation (H-10, during this audit). The Tele Sales gap is explained by the existing DQ-04 finding (no cost rows). The margin definition was changed in Sage before S3 (H-06). Amounts are shown in US$ in the project README; Oracle's SH schema document does not state a currency. |
| Further analysis | 21 | "Investigate the causes of the low point in 2020-04"; "Segment averages by product category or channel" | **No.** No record of follow-up. |
| Business actions for the (fictional) SH company | 13 | "Prioritize retention… for the listed customer IDs"; "Target planning and promotions in months below the mean" | **No.** These are outside the scope of an analytics project. |

## 6. Logging capabilities: before and now

| Requirement | Before this audit | Now (Sage Pilot `audit_log.py`, opt-in) |
|---|---|---|
| Timestamp | Yes (`app.log`, reports) | Yes, with milliseconds and time zone |
| Project identifier | **No** | Yes: `SAGE_AUDIT_PROJECT` |
| Session identifier | Yes (conversation hash) | Yes (same id as `app.log`) |
| User request | Only inside the chat store (can be cleared) | Yes: text, or a SHA-256 fingerprint in `metadata` mode |
| AI response / reference | Only inside the report store | Yes: report id, plus summary text in `full` mode |
| Tools invoked | Partly (AI call counts) | Yes: assistant type, SQL, Azure OpenAI |
| Data sources accessed | Only inside reports | Yes, on every answer and dataset load |
| Generated artifacts | **No** (exports logged without a link) | Yes: reports, datasets, PDF/XLSX/SVG exports |
| Validation outcome | Only inside reports | Yes: score and the tests that did not pass |
| Errors | `app.log` (not linked to a request) | Yes: error events with action and HTTP status |
| Human approval status | `reviewed` flag only | Yes: `not_reviewed` / `pending` / `approved` / `approved_edited` / `reviewed` |
| Tamper evidence | **No** | Yes: SHA-256 hash chain, `verify_chain()` |
| Protection of secrets and personal data | `app.log` redaction | The same redaction plus `privacy.redact_text`; result rows never written; off by default |

How to switch it on and export the records: `README.md` → *Recording future activity*.
