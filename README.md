# Oracle SH Analytics + Grounded Document Q&A

**Sales analytics on Oracle's Sales History (SH) sample schema, and an assistant that answers questions from the
data *and* from documents — always with its evidence, and refusing when it has none.**

**AI tool: Sage Pilot** (my AI data assistant on Azure OpenAI) · `Python` · `DuckDB` · `pandas` · `BM25 + LSA retrieval`

> ✅ **Status:** complete. All four milestones are done; see [Results](#results) and the
> [10-slide deck](reports/Oracle_SH_Review_2019-2022.pptx).

---

## Business problem

The SH company (Oracle's fictional sports-equipment retailer: baseball, golf, soccer, tennis and cricket, sold in
35 countries through Direct Sales, Partners, Internet and Tele Sales) needs:

1. **A trustworthy review of 2019–2022** — where revenue and profit came from, which customers matter, and whether
   promotions and the affinity-card programme work.
2. **An assistant** that answers numeric questions from the sales database and definitional / financial questions
   from documents (the SH schema description and Oracle's FY2026 Form 10-K), and **never makes things up**.

## Results

**Internet drove a record 2022; the next growth has to come from keeping customers.**

| | Finding | Evidence |
|---|---|---|
| 📈 | 2022 revenue **$28.14M (+18.4%)**. Internet added **+$4.83M (+257%)**, more than all of the growth, while Direct Sales (48% of revenue) fell 6.1% | [memo](reports/02_insights_memo.md) · [dashboard](reports/figures/dashboard.png) |
| 💰 | Margin is stable at **20.6%** (costed sales). Soccer is the best category (25.3% margin, +46%); Tennis is the weakest (14.9%, −9.5%) | [memo §2](reports/02_insights_memo.md) |
| 👥 | Buyers fell 30% (4,598 → 3,229) while revenue per buyer rose 69%. 1,327 lapsed high-value buyers account for 30% of revenue | [memo §3](reports/02_insights_memo.md) |
| 🏷️ | Promotions: 3.4% of sales and **no like-for-like ticket lift** (−0.5%) | [memo §4](reports/02_insights_memo.md) |
| 💬 | 47% of 4,295 commenting customers are negative, mostly about price and service. Sage Pilot's labels agree with all 12 hand labels | [M3 report §6](reports/03_retrieval_evaluation.md) |
| 🔮 | 2023 base case **$28.1M (flat)**, range $24.7M–$31.6M, chosen by backtest | [evaluation §4](reports/04_evaluation.md) |

| Quality gate | Result | Target |
|---|---|---|
| Data-quality checks (M1) | **46 / 46** | all pass |
| Analysis numbers re-computed from the raw CSVs (M2) | **73 / 73** match | all match |
| Sage Pilot answers independently checked | **33 / 34** correct (one wrong answer found and excluded) | every reported number re-checked |
| Document Q&A golden set (M3) | **11 / 11**, hit@5 9/10, unanswerable question refused | ≥ 9/10 retrieved, X1 refused |
| 15-question assistant test (M4) | **14 / 15** (data 7/8 via Sage Pilot, documents 7/7) | ≥ 12 / 15 |

## Dashboard

![Oracle SH 2019-2022 KPI dashboard](reports/figures/dashboard.png)

![Revenue by year](reports/figures/revenue_by_year.png)
![Growth bridge by channel, 2021 to 2022](reports/figures/growth_bridge_channel.png)
![Category revenue and margin](reports/figures/category_revenue_margin.png)
![2023 forecast with backtest range](reports/figures/forecast_2023.png)

*Built in Python from the validated DuckDB database (`src/analysis.py`, `src/forecast.py`). Sage Pilot's Visualize and Dashboard features were not available in this setup, so the charts are scripted and every number is re-checked.*

## Data model

```mermaid
erDiagram
    SALES }o--|| PRODUCTS : prod_id
    SALES }o--|| CUSTOMERS : cust_id
    SALES }o--|| TIMES : time_id
    SALES }o--|| CHANNELS : channel_id
    SALES }o--|| PROMOTIONS : promo_id
    COSTS }o--|| PRODUCTS : prod_id
    COSTS }o--|| TIMES : time_id
    COSTS }o--|| CHANNELS : channel_id
    COSTS }o--|| PROMOTIONS : promo_id
    CUSTOMERS }o--|| COUNTRIES : country_id
    CUSTOMERS ||--o| SUPPLEMENTARY_DEMOGRAPHICS : cust_id
```

`SALES` (918,843 rows, one item sold) joins five dimensions; `COSTS` joins `SALES` on **four** keys (`prod_id, time_id, promo_id, channel_id`). 2,804 sales have no cost row, so margins use costed sales only. `PROMO_ID 999` means "no promotion" (96.6% of rows). The DuckDB layer adds `customers_clean`, `profits` and `sales_enriched` views, reconciled to 918,843 rows and $98,205,831.21 after every join.

## Key insights

1. **Internet drove 2022:** +$4.83M (+257%) while Direct Sales fell 6.1%; Internet's share rose from 7.9% to 23.8%.
2. **Soccer is the best category** (25.3% margin, +46% in 2022); **Tennis is the weakest** (14.9%, -9.5%).
3. **Fewer, heavier buyers:** buyers -30%, revenue per buyer +69%; the top 20% of buyers generate about half of revenue.
4. **Promotions are marginal** (3.4% of sales) with no like-for-like ticket lift.
5. **Customers complain about price and service** (47% negative); the affinity-card effect cannot be measured (status known for 940 of 7,059 buyers).
6. **2023 base case is flat** ($28.1M, range $24.7M to $31.6M), chosen by backtest; the AI's own +21% forecast was rejected.

Full memo with sources: [`reports/02_insights_memo.md`](reports/02_insights_memo.md).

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

Sage Pilot is my AI data assistant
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

**Update (2026-12-18 evening):** with the audit log on, Sage Pilot did the M2–M4 tasks. That adds 23 more VERIFIED
activities (44 in total): 22 answers and 1 failed request, each matched to the project's evidence by report id and
prompt hash. 15 checkable answers were correct and 1 wrong (D8). Details are in the
[audit summary update](Sage_Pilot_Audit_Trail/audit_summary.md#update-2026-12-18-evening-day-24-sage-pilot-activity-recorded-by-the-audit-log).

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
├── src/                   load_and_validate · build_sage_extracts · sage_client (Sage Pilot API) · analysis
│                          check_results · retrieval · eval_retrieval · comment_labels · forecast · evaluate
│                          build_deck · viz
├── eval/                  golden document questions, assistant test set, hand-labelled comments
├── reports/               01 data quality · 02 memo + results check · 03 document Q&A · 04 evaluation · deck
│   ├── figures/           dashboard and charts       ├── data/  every reported number (JSON/CSV)
│   └── evidence/sage/     each Sage Pilot prompt, answer, SQL, checks and timing
├── Power_BI/              build_powerbi_data.py · data/ (5 CSVs, reconciled) · REPORT_GUIDE.md (model, measures, 3 pages, checks); .pbix not built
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

python src/load_and_validate.py     # M1: DuckDB + 46 checks
python src/build_sage_extracts.py   # M1: reconciled extracts for Sage Pilot
python src/sage_client.py all       # M2-M4: Sage Pilot tasks (needs Sage Pilot running locally; answers are saved)
python src/analysis.py              # M2: review numbers, charts, dashboard
python src/forecast.py              # M4: backtested 2023 forecast
python src/check_results.py         # re-check everything from the raw CSVs (exit 1 on a mismatch)
python src/comment_labels.py        # M3: score Sage Pilot's comment labels
python src/eval_retrieval.py        # M3: 3 methods x 3 chunk sizes
python src/evaluate.py              # M4: 15-question test, failure analysis
python src/build_deck.py            # the 10-slide deck
python src/retrieval.py "Where are Oracle's principal executive offices?"
```

Without Sage Pilot, everything except `sage_client.py` runs from the saved evidence in `reports/evidence/sage/`.

## Roadmap

- [x] **M1 · Data foundation** — DuckDB load, 46 data-quality checks (`reports/01_data_quality_checks.md`), cleaned and enriched views, reconciled Sage Pilot extracts (`src/build_sage_extracts.py`)
- [x] **M2 · Analysis in Sage Pilot.** Sage Pilot analyses through its API; independent results checker (73/73);
  dashboard and charts; [insights memo](reports/02_insights_memo.md); [results check](reports/02_results_check.md).
  Visualize, Dashboard and Story were not available in Sage Pilot (Power BI not configured), so they were built in Python.
- [x] **M3 · Document Q&A.** Hybrid retrieval, extractive cited answers, refusal threshold;
  [evaluation](reports/03_retrieval_evaluation.md) 11/11; Sage Pilot comment labels 12/12.
- [x] **M4 · Evaluation & demo.** [15-question test](reports/04_evaluation.md) 14/15 with timings; top-3 failure
  analysis; backtested forecast; [10-slide deck](reports/Oracle_SH_Review_2019-2022.pptx).

## Limitations

- **Fictional data:** the SH company is fictional sample data. The findings show the method, not real business facts.
- **Margins and Tele Sales:** margins cover costed sales only (2,804 sales have no cost row). Tele Sales operated only
  in 2019 and has no cost data.
- **Affinity card:** card status is known for only 940 of 7,059 buyers, so the programme's effect cannot be measured.
- **Small test sets:** the golden set (11 questions) and hand labels (12) are small. The document Q&A refusal
  threshold was tuned on the golden set, and its margin is thin.
- **Sage Pilot answers:** they depend on Azure OpenAI and are not deterministic. A rerun can phrase or plan
  differently, which is why every answer is re-checked by script.

## Tools & team

- **Tools:** Python, DuckDB, pandas, scikit-learn (BM25 + LSA retrieval), Sage Pilot (Azure OpenAI), python-pptx, Git + GitHub, VS Code with an AI coding assistant (every output re-checked by script).
- **Team:** Philip John, Data Analyst.
