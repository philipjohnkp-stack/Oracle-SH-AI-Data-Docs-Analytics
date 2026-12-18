# Oracle SH Analytics + Grounded Document Q&A

**Sales analytics on Oracle's Sales History (SH) sample schema, and an assistant that answers questions from the
data *and* from documents — always with its evidence, and refusing when it has none.**

**AI tool: [Sage Pilot](https://sage-ai.jollywave-2db11c20.canadacentral.azurecontainerapps.io/)** (my AI data assistant on Azure OpenAI) · `Python` · `DuckDB` · `pandas` · `BM25 + LSA retrieval`

> 🚧 **Status:** in progress — see [Roadmap](#roadmap).

---

## Business problem

The SH company (Oracle's fictional sports-equipment retailer: baseball, golf, soccer, tennis and cricket, sold in
35 countries through Direct Sales, Partners, Internet and Tele Sales) needs:

1. **A trustworthy review of 2019–2022** — where revenue and profit came from, which customers matter, and whether
   promotions and the affinity-card programme work.
2. **An assistant** that answers numeric questions from the sales database and definitional / financial questions
   from documents (the SH schema description and Oracle's FY2026 Form 10-K), and **never makes things up**.

## Data

| Source | Rows | Notes |
|---|---:|---|
| `sales` (fact) | 918,843 | one item sold: product, customer, day, channel, promotion, amount (US$) |
| `costs` (fact) | 82,112 | unit cost and price by product, day, promotion, channel |
| `customers` | 55,500 | demographics, income band, credit limit, country |
| `supplementary_demographics` | 4,500 | survey answers, affinity card, free-text comments |
| `products` · `channels` · `promotions` · `countries` · `times` | 72 · 5 · 503 · 35 · 1,826 | dimensions |
| `docs/sh_README.md` | ~17k chars | Oracle's description of the SH schema |
| `docs/oracle_10k_fy2026.htm` | ~419k chars | Oracle Corporation Form 10-K, fiscal year ended 31 May 2026 |

Oracle Database Sample Schemas, MIT licence; the 10-K is a public SEC filing. The SH company is fictional — its
figures are not Oracle Corporation's results. Details in [NOTICE.md](NOTICE.md).

## AI tool: Sage Pilot

[Sage Pilot](https://sage-ai.jollywave-2db11c20.canadacentral.azurecontainerapps.io/) is my AI data assistant
(Azure Container Apps + Azure OpenAI). It does the analysis in this project:

| Sage Pilot feature | Used for |
|---|---|
| 🧹 Prepare | cleaning checks on the uploaded extracts |
| 📊 Analyze · 🗄 SQL Assistant | totals, trends, comparisons; writing and reviewing the SQL |
| 📈 Visualize · 📋 Dashboard | charts and the executive KPI dashboard |
| 📖 Story | insights and recommendations for leadership |
| 🔮 Predict | forward-looking sales analysis |

Sage Pilot accepts `.csv` / `.xlsx` / `.xls` uploads up to **50 MB**. `sales.csv` alone is 71 MB, so the Python layer
builds upload-ready extracts, and every number Sage Pilot reports is **re-checked by script** against the control
totals before it goes into `reports/`. Only Oracle's public sample data is uploaded.

## Sage Pilot AI Audit Trail

**[→ Sage_Pilot_Audit_Trail/](Sage_Pilot_Audit_Trail/)** is an evidence-based record of what Sage Pilot actually did,
when, what it produced and how it was validated. Each activity is **VERIFIED** from Sage Pilot's own records or marked
**NOT VERIFIED**; nothing is reconstructed.

| | Summary (audit of 2026-12-18) |
|---|---|
| **Verified Sage Pilot activities** | **21**, all on 2026-12-17 23:36 to 2026-12-18 00:11: 3 extracts loaded (SHA-256 identical to `outputs/sage_pilot/`) and 18 questions answered in 3 sessions. 17 had Sage-generated SQL; 1 (inventory) was correctly declined. 13 planned activities are **NOT VERIFIED**. |
| **Project stages supported** | M1 data foundation: loading extracts, yearly-total check. M2 analysis: growth, products, categories, customers, unit prices, declines, margin by channel. M3 and M4: none recorded. |
| **AI-generated recommendations** | 56 actions in 15 answers: 22 validation/definition, 21 further analysis, 13 business actions |
| **Implemented recommendations** | Margin definition corrected in Sage Pilot before session 3 (Internet 19.21% → 19.33%). The 22 validation requests were answered by the audit re-computation. No analysis or business recommendation has been implemented, and no Sage output is in `reports/` yet. |
| **Human validation** | Python checks 46/46 and extract reconciliation (M1). **Independent re-computation of every Sage number from the raw data: 18/18 reports (356 values) and 17/17 derived figures match.** No Sage answer approved yet. |
| **Evidence** | [activity log (CSV)](Sage_Pilot_Audit_Trail/sage_activity_log.csv) · [prompts & responses](Sage_Pilot_Audit_Trail/prompts_and_responses.md) · [validation](Sage_Pilot_Audit_Trail/validation_results.md) · [data lineage](Sage_Pilot_Audit_Trail/data_processing_evidence.md) · [human interventions](Sage_Pilot_Audit_Trail/human_intervention_log.md) · [summary](Sage_Pilot_Audit_Trail/audit_summary.md) · [raw evidence](Sage_Pilot_Audit_Trail/evidence/) |

Future Sage Pilot activity can be recorded with Sage Pilot's opt-in, hash-chained audit log (`SAGE_AUDIT_LOG=true`):
see [Recording future activity](Sage_Pilot_Audit_Trail/README.md#recording-future-activity).

## Architecture

```mermaid
flowchart LR
    CSV[(data/oracle_sh)] --> L[Python: load + validate<br/>DuckDB, 10 quality checks] --> X[Upload-ready extracts<br/>&lt; 50 MB each]
    X --> SP[Sage Pilot<br/>Azure OpenAI: analyse, chart, story, predict]
    SP --> V{Python re-check<br/>vs control totals}
    V -- match --> R[reports/]
    DOCS[(docs/)] --> RET[Document Q&A<br/>BM25 + LSA retrieval, cited answers or NOT FOUND] --> R
```

## Approach

| Stage | What it does | Acceptance criteria |
|---|---|---|
| **1. Load & validate** | Load 9 tables into DuckDB; fix types in code; automated checks for every data-quality issue (DQ-01 … DQ-10); `customers_clean` and `sales_enriched` views; upload-ready extracts for Sage Pilot (< 50 MB each) | 918,843 rows · $98,205,831.21 · every check passes · issue log in `reports/` |
| **2. Analysis (Sage Pilot)** | Growth, category × channel margin, promotion effect, customer segments, affinity-card impact — run in Sage Pilot on the extracts; a script re-checks every headline number | Every Sage Pilot number matches the script; KPI dashboard; management memo |
| **3. Grounded document Q&A** | Chunking; BM25 + LSA hybrid search with reciprocal rank fusion; extractive answers citing chunk ids; score threshold for refusals | Evaluation over 3 methods × 3 chunk sizes on 11 golden questions; the unanswerable question is refused |
| **4. Evaluation & demo** | Data questions answered in Sage Pilot, document questions by the retrieval component; 15-question test set | ≥ 12 of 15 correct; response times and failure analysis logged |

**Design choice — AI analysis, deterministic verification.** Sage Pilot does the exploratory and narrative work;
Python + DuckDB is the source of truth. A number is reported only when the script reproduces it.

**Guardrails.** Only public sample data goes to Sage Pilot. Any SQL is run as a single `SELECT` on a read-only DuckDB
connection with external access disabled and configuration locked. Document answers without a supporting passage
return `NOT FOUND`.

## Repository layout

```
├── data/oracle_sh/        source data (read-only)
├── docs/                  source documents for Q&A (read-only)
├── src/                   pipeline: load/validate · Sage Pilot extracts · results checker · retrieval
├── eval/                  golden document questions, assistant test set, hand-labelled comments
├── reports/               data-quality log · Sage Pilot analyses + dashboard · memo · evaluations
├── Sage_Pilot_Audit_Trail/  evidence of what Sage Pilot did, when, and how it was validated
├── outputs/               generated database, indexes and charts (git-ignored)
├── check_environment.py   environment + data integrity check
└── get_oracle_sh_data.py  re-download data and documents if needed
```

## Getting started

```bash
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
python check_environment.py
```

## Roadmap

- [x] **M1 · Data foundation** — DuckDB load, 46 data-quality checks (`reports/01_data_quality_checks.md`), cleaned and enriched views, reconciled Sage Pilot extracts (`src/build_sage_extracts.py`)
- [ ] **M2 · Analysis in Sage Pilot** — analyses, charts, dashboard and story; results checker; management memo
- [ ] **M3 · Document Q&A** — hybrid retrieval, extractive grounded answers, evaluation report, comment labelling
- [ ] **M4 · Evaluation & demo** — 15-question test (Sage Pilot + document Q&A), timings, failure analysis

## Author

**Philip John** — Data Analyst
