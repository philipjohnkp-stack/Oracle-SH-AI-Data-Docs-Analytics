# Validation results

Three independent layers of checking. The project's working rule (`Oracle_SH_Project_Plan.md`) is **Python + DuckDB
is the source of truth; a Sage Pilot number is used only when a script reproduces it.**

| Layer | Who / what | When | Result | Evidence |
|---|---|---|---|---|
| 1. Pipeline checks on the source data | `src/load_and_validate.py` (Python + DuckDB) | 2026-12-17 00:04 | **46 / 46 passed** | `reports/01_data_quality_checks.md`, commit `7671f55` |
| 2. Extract reconciliation | `src/build_sage_extracts.py` | 2026-12-17 23:26 (last run) | **ALL FILES RECONCILED**: 918,843 rows · $98,205,831.21 | `evidence/extract_MANIFEST.txt` |
| 3a. Sage Pilot's own result checks | Sage Pilot (8–9 automatic tests per answer) | at answer time | 13 High · 4 Medium · 1 not applicable (no query); warnings listed below | `evidence/sage_reports.json` → `validation` |
| 3b. **Independent re-computation of every Sage number** | Audit script `evidence/scripts/revalidate_sage_answers.py` | **2026-12-18 (during this audit)** | **18 / 18 reports MATCH (356 values) · 17 / 17 derived figures MATCH** | `evidence/revalidation_results.json` |

> **Important.** Layer 3b was performed **during this audit on 2026-12-18**, not during the project. The project's
> planned results checker (`src/check_results.py`, Day 2) does not exist, so before this audit **no Sage Pilot number had
> been independently checked**. That is recorded as a gap in `human_intervention_log.md`.

## Method (layer 3b)

- **Source of truth:** `outputs/sh.duckdb`, built from the 9 raw CSVs by `src/load_and_validate.py`. This is **not** the
  extract Sage Pilot read, so a match confirms Sage's SQL, the extract and the written answer at the same time.
- **Independent queries:** each question is re-answered with SQL written for the audit (DuckDB 2.0.1), using the same
  business rules as the extract (DQ-12 product labels; profit = amount − unit cost × quantity; NULL when no cost row).
- **Comparison:** row keys and order (for top-N lists) must match exactly; each numeric value must be within ±0.01.
- **Derived figures:** growth %, ranges, sums and means that appear only in Sage's written text are re-derived separately.

Re-run: `.venv/bin/python Sage_Pilot_Audit_Trail/evidence/scripts/revalidate_sage_answers.py`

## Results per Sage Pilot answer

| # | Activity | Session · time | Prompt | Sage self-checks | Audit re-computation | Values |
|---:|---|---|---|---|---|---:|
| 1 | SP-004 | S1 23:39 | What were total sales by year? | 8/8 | **MATCH** | 4 |
| 2 | SP-005 | S1 23:40 | What were total sales in 2019? | 8/8 | **MATCH** | 1 |
| 3 | SP-006 | S1 23:40 | Which 10 products generated the highest revenue? | 7/8 (Outliers warn) | **MATCH** | 10 |
| 4 | SP-007 | S1 23:41 | Which product categories performed best by total sales? | 8/8 | **MATCH** | 5 |
| 5 | SP-008 | S1 23:42 | Monthly sales trends by year_month | 7/8 (Summary accuracy warn) | **MATCH** | 48 |
| 6 | SP-009 | S1 23:42 | Which 10 customers contributed the most revenue? | 7/8 (Outliers warn) | **MATCH** | 20 |
| 7 | SP-010 | S1 23:43 | Average unit_price per year | 7/9 (Summary accuracy, Forecast reliability warn) | **MATCH** | 8 |
| 8 | SP-011 | S1 23:43 | What relationships exist between sales and inventory? | no query (declined) | **MATCH**: no inventory table exists | 0 |
| 9 | SP-012 | S1 23:44 | Products declining 2022 vs 2021 | 7/8 (Outliers warn) | **MATCH** (all 26 products) | 104 |
| 10 | SP-013 | S1 23:45 | Profit and margin % by channel | 7/8 (Null values warn) | **MATCH** (all-revenue definition, see F-1) | 12 |
| 11 | SP-014 | S2 23:50 | What were total sales by year? | 8/9 (Forecast reliability warn) | **MATCH** | 4 |
| 12 | SP-015 | S2 23:51 | Monthly sales trends by year_month | 8/8 | **MATCH** | 48 |
| 13 | SP-016 | S2 23:52 | Which 10 customers contributed the most revenue? | 7/8 (Outliers warn) | **MATCH** | 10 |
| 14 | SP-017 | S2 23:52 | Profit and margin % by channel | 7/8 (Null values warn) | **MATCH** (all-revenue definition, see F-1) | 12 |
| 15 | SP-018 | S3 00:09 | What were total sales by year? | 8/9 (Forecast reliability warn) | **MATCH** | 4 |
| 16 | SP-019 | S3 00:10 | Monthly sales trends by year_month | 7/9 (Summary accuracy, Forecast reliability warn) | **MATCH** | 48 |
| 17 | SP-020 | S3 00:10 | Which 10 customers contributed the most revenue? | 6/8 (Outliers, Summary accuracy warn) | **MATCH** | 10 |
| 18 | SP-021 | S3 00:11 | Profit and margin % by channel | 7/8 (Null values warn) | **MATCH** (costed-rows definition) | 8 |

### Derived figures in Sage's written answers

Sage's own "Summary accuracy" test warns when the text contains a number that is not in the result rows, for example a
growth % or a range it calculated. Each of these was re-derived from the source:

| Report | Figure | Sage stated | Source | Result |
|---|---|---:|---:|---|
| SP-019 | 2020 vs 2019 growth % | −7.74 | −7.7395 | MATCH |
| SP-019 | 2021 vs 2020 growth % | +6.96 | 6.9557 | MATCH |
| SP-019 | 2022 vs 2021 growth % | +18.39 | 18.3920 | MATCH |
| SP-008 | Sum of 48 monthly totals | 98,205,831.21 | 98,205,831.21 | MATCH |
| SP-008 | Lowest month (2020-04) | 1,573,272.66 | 1,573,272.66 | MATCH |
| SP-008 | Highest month (2022-12) | 2,547,042.11 | 2,547,042.11 | MATCH |
| SP-008 | Median monthly total | 2,045,630.87 | 2,045,630.87 | MATCH |
| SP-020 | Top-10 customer revenue total | 972,279.37 | 972,279.37 | MATCH |
| SP-020 | Top-10 range (max − min) | 9,768.34 | 9,768.34 | MATCH |
| SP-020 | Top-10 mean | 97,227.94 | 97,227.937 | MATCH |
| SP-010 | Avg unit price change 2020 → 2021 | 12.47 | 12.47 | MATCH |
| SP-010 | Avg unit price change 2021 → 2022 | 6.37 | 6.37 | MATCH |
| SP-010 | 2022 below 2019 by | 26.22 | 26.22 | MATCH |
| SP-010 | Costed sale rows behind the averages | 916,039 | 916,039 | MATCH |
| SP-012 | 2021 total of the 26 declining products | 12,712,338.26 | 12,712,338.26 | MATCH |
| SP-012 | 2022 total of the 26 declining products | 10,258,017.08 | 10,258,017.08 | MATCH |
| SP-013 | Total profit across channels | 20,121,994.87 | 20,121,994.87 | MATCH |

The "Summary accuracy" warnings were therefore **false alarms**: the flagged numbers are correct derivations.

### Agreement with the project's own checkpoints

| Checkpoint (`Oracle_SH_Project_Plan.md` / `reports/01_data_quality_checks.md`) | Sage Pilot answer | Agrees |
|---|---|---|
| 2019 $24.08 M · 2020 $22.22 M (−7.7%) · 2021 $23.77 M (+7.0%) · 2022 $28.14 M (+18.4%) | SP-004/014/018, SP-019 | Yes |
| Total $98,205,831.21 | SP-008 sum of months | Yes |
| Baseball $31.16 M (top category) | SP-007: 31,163,988.41 | Yes |
| Golf Caddy $15.01 M (top product) | SP-006: 15,011,642.52 | Yes |
| Direct Sales $57.88 M · Partners $26.35 M · Internet $13.71 M | SP-013/017 revenue column | Yes |
| Profit $20.12 M on 916,039 costed rows; margin 20.6% | SP-013 profit 20,121,994.87; SP-021 margins on costed rows, overall 20.57% ≈ 20.6% | Yes |
| 2,804 sales ($366,554.96) have no cost row (DQ-04) | SP-021 limitation: "profit is blank in 2,804 of 918,843 rows" | Yes |

## Findings

| # | Finding | Severity | Status |
|---|---|---|---|
| F-1 | **Margin definition.** In S1 and S2, Sage divided profit by *all* revenue, including 730 Internet sales ($89,128.70) with no cost row, so Internet margin was understated: **19.21%** instead of **19.33%**. The arithmetic was correct for the definition used. | Medium | **Corrected in S3** (SP-021) after a Sage Pilot code change made the model use costed rows only. See H-06. Use SP-021 figures. |
| F-2 | **Tele Sales profit is NULL.** None of its 2,074 sales ($277,426.26) has a cost row. Sage reported NULL and flagged it rather than inventing a value. | Info | Correct behaviour; explained by the pre-existing DQ-04 finding. |
| F-3 | **Floating-point noise.** S1/S2 answers show values like `24083914.94999838`. | Low | Cosmetic. S3 rounds to cents after the same code change. |
| F-4 | **"Unit prices fell sharply in 2020" (SP-010)** is an average of recorded `unit_price` over sales rows, so it is driven by product mix, not like-for-like price changes. Sage listed "product mix" as a caveat. | Interpretation | The numbers match. Do not report this as a price change without a per-product analysis. |
| F-5 | **Statistical projections** in SP-010 and SP-019 (e.g. "2023: 92.16") are simple trend fits that Sage itself labels "not a guarantee" (Forecast reliability warn). | Interpretation | **Not validated**: there is no 2023 data. Excluded from verified results. |
| F-6 | **Inventory question (SP-011).** Sage declined because the data has no inventory fields. The SH schema has no inventory or stock table (MANIFEST note). | Info | Correct refusal. |
| F-7 | **Sage "Outliers" warnings** on top-N lists are expected: top-N results are extreme by construction. | Info | No action. |

## What was not validated

- **Sage Pilot outputs that were never recorded:** dashboard, story, charts exported to files, forecasts, comment labels
  and the Day 4 test questions. They are all NOT VERIFIED (see `sage_activity_log.csv`, rows NV-001 to NV-013).
- **The `Sage Pilot Uploads/` folder** (`Project Oracle/Sage Pilot Uploads/`): its cube and enriched parquet files have
  different SHA-256 hashes from the files Sage Pilot loaded. There is no record that any of them was uploaded.
