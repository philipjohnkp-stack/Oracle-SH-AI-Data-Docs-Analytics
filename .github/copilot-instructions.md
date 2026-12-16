# Copilot agent instructions: Oracle SH Analytics + Document Q&A

Use this context for every suggestion, edit and chat answer in this repository.

## Project
- Analytics on Oracle's Sales History (SH) sample schema (`data/oracle_sh/*.csv`): a fictional sports-equipment
  company, sales 2019-2022 in US$. Plus grounded question answering over `docs/sh_README.md` (SH schema description)
  and `docs/oracle_10k_fy2026.htm` (Oracle's FY2026 Form 10-K).
- Code lives in `src/`; generated artefacts in `outputs/` (git-ignored); written results in `reports/`;
  evaluation sets and scripts in `eval/`.
- `_reference/` and `solutions/` are local reference material: never copy from them and never commit them.

## Data rules
- `data/` and `docs/` are read-only. Fix problems in code and tag the fix with its issue ID, e.g. `# DQ-04`.
- Control totals: 918,843 sales rows and $98,205,831.21 total `AMOUNT_SOLD`. Add a check after every join.
- `PROMO_ID` 999 means "no promotion" (placeholder dates 9999-01-01). `QUANTITY_SOLD` is always 1.
  `COSTS` joins `SALES` on 4 columns: `prod_id, time_id, promo_id, channel_id`.
- In DuckDB, `AMOUNT_SOLD` loads as text (trailing spaces): use `CAST(TRIM(amount_sold) AS DECIMAL(10,2))`.

## Engineering conventions
- Find the project root with `next(p for p in Path(__file__).resolve().parents if (p / "data" / "oracle_sh").is_dir())`.
- DuckDB: use `con.execute(sql).fetchall()` or `con.sql(sql).df()`. Do not combine `QUALIFY` with `GROUP BY ALL`.
  Add a tie-breaker column to `NTILE`/`RANK` ordering so results are reproducible.
- No runtime LLM: do not call a local or hosted model API. Retrieval is BM25 + LSA (TF-IDF + TruncatedSVD) fused with
  reciprocal rank fusion; answers are extractive and cite chunk ids; below the score threshold reply `NOT FOUND`.
- Question-to-SQL uses parameterised templates and runs only on a read-only DuckDB connection with
  `enable_external_access=False` and `lock_configuration=True`, as a single SELECT with a 200-row cap.
- Every reported number must be reproducible by a script; keep `reports/` in sync with what the code prints.

## Answer style
- Explain *why* the code works in 2-3 lines and name one check that proves the result (row count, control total,
  a golden question).
- Document answers: no source, no answer.
