# Notices, sources and licences

## Oracle Database Sample Schemas: Sales History (SH)

Files: everything in `data/oracle_sh/` and `docs/sh_README.md`.
Source: <https://github.com/oracle-samples/db-sample-schemas> (folder `sales_history`).
`products.csv`, `channels.csv` and `countries.csv` were converted to CSV from Oracle's `sh_populate.sql`
by `get_oracle_sh_data.py`. The other files are unchanged copies.

```
Copyright (c) 2023 Oracle and/or its affiliates. All rights reserved.

Permission is hereby granted, free of charge, to any person obtaining
a copy of this software and associated documentation files (the
"Software"), to deal in the Software without restriction, including
without limitation the rights to use, copy, modify, merge, publish,
distribute, sublicense, and/or sell copies of the Software, and to
permit persons to whom the Software is furnished to do so, subject to
the following conditions:

The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE
LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION
OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION
WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
```

The SH company is **fictional**. Its sales and profit figures are sample data, not Oracle Corporation's results.

## Oracle Corporation Form 10-K, fiscal year ended 31 May 2026

File: `docs/oracle_10k_fy2026.htm`, downloaded unchanged from SEC EDGAR:
<https://www.sec.gov/Archives/edgar/data/1341439/000119312526277521/orcl-20260531.htm> (filed 22 Jun 2026).
It is a public filing, included unchanged as a source document for the document Q&A component.
Oracle and the Oracle logo are trademarks of Oracle and/or its affiliates.

## Third-party Python packages

pandas, NumPy, DuckDB, matplotlib, scikit-learn, rank_bm25, BeautifulSoup and Streamlit, each under its own licence.
