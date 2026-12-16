# Oracle SH Analytics + Grounded Document Q&A

**Sales analytics on Oracle's Sales History (SH) sample schema, and an assistant that answers questions from the
data *and* from documents — always with its evidence, and refusing when it has none.**

`Python` · `DuckDB` · `pandas` · `scikit-learn` · `BM25 + LSA hybrid retrieval` · `Streamlit` · built with the GitHub Copilot agent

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

## Architecture

```mermaid
flowchart LR
    Q[Question] --> R{Router}
    R -- numbers --> SQL[Template question-to-SQL<br/>read-only, locked DuckDB]
    R -- definitions / filings --> RET[Hybrid retrieval<br/>BM25 + LSA, RRF]
    SQL --> T[Table + the SQL used]
    RET --> A[Extractive answer + chunk citations<br/>or NOT FOUND]
    CSV[(data/oracle_sh)] --> L[Load + validate] --> DB[(DuckDB)] --> SQL
    DOCS[(docs/)] --> C[Chunk + index] --> RET
```

## Approach

| Stage | What it does | Acceptance criteria |
|---|---|---|
| **1. Load & validate** | Load 9 tables into DuckDB; fix types in code; automated checks for every data-quality issue (DQ-01 … DQ-10); `customers_clean` and `sales_enriched` views | 918,843 rows · $98,205,831.21 · every check passes · issue log in `reports/` |
| **2. Analysis** | Growth (window functions), category × channel margin, promotion effect, RFM segmentation, affinity-card impact; script that re-checks every headline number | All headline numbers reproduced by script; 6-KPI dashboard; management memo |
| **3. Grounded document Q&A** | Chunking; BM25 + LSA hybrid search with reciprocal rank fusion; extractive answers citing chunk ids; score threshold for refusals | Evaluation over 3 methods × 3 chunk sizes on 11 golden questions; the unanswerable question is refused |
| **4. Assistant** | Router → template question-to-SQL on a locked read-only connection, or document Q&A; Streamlit front end | ≥ 12 of 15 mixed test questions correct; response times and failure analysis logged |

**Design choice — no runtime LLM.** Retrieval, answering and SQL generation are deterministic and run fully offline:
every answer is reproducible and traceable to a query or a passage. The AI work happens at build time, with the
GitHub Copilot agent writing and refactoring the code.

**Guardrails.** Generated SQL runs only as a single `SELECT` on a read-only DuckDB connection with external access
disabled and configuration locked, capped at 200 rows. Document answers without a supporting passage return
`NOT FOUND`.

## Repository layout

```
├── data/oracle_sh/        source data (read-only)
├── docs/                  source documents for Q&A (read-only)
├── src/                   pipeline: load/validate · analysis · retrieval · assistant · app
├── eval/                  golden document questions, assistant test set, hand-labelled comments
├── reports/               data-quality log · insights memo · retrieval evaluation · dashboard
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

- [ ] **M1 · Data foundation** — DuckDB load, data-quality checks, cleaned and enriched views, issue log
- [ ] **M2 · Analysis** — SQL analyses, results checker, dashboard, management memo
- [ ] **M3 · Document Q&A** — hybrid retrieval, extractive grounded answers, evaluation report, comment labelling
- [ ] **M4 · Assistant** — router, guarded question-to-SQL, Streamlit app, 15-question evaluation

## Author

**Philip John** — Data Analyst
