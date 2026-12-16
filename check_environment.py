"""Check the Python environment and the integrity of the source data and documents.

    python check_environment.py
"""
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
problems = 0


def report(ok, message):
    global problems
    problems += not ok
    print(f"[{'OK ' if ok else 'BAD'}] {message}")


report(sys.version_info >= (3, 11), f"Python {sys.version.split()[0]} (need 3.11+)")
for name in ["pandas", "numpy", "duckdb", "matplotlib", "sklearn", "rank_bm25", "bs4", "streamlit"]:
    report(importlib.util.find_spec(name) is not None, f"package {name}")

EXPECTED_ROWS = {"sales": 918843, "costs": 82112, "customers": 55500, "supplementary_demographics": 4500,
                 "times": 1826, "promotions": 503, "products": 72, "countries": 35, "channels": 5}
for table, rows in EXPECTED_ROWS.items():
    path = ROOT / "data" / "oracle_sh" / f"{table}.csv"
    if not path.exists():
        report(False, f"missing {path.relative_to(ROOT)} -> run: python get_oracle_sh_data.py")
        continue
    with open(path, encoding="utf-8") as f:
        found = sum(1 for _ in f) - 1
    report(found == rows, f"{table}.csv: {found:,} rows (expected {rows:,})")

for doc in ["sh_README.md", "oracle_10k_fy2026.htm"]:
    report((ROOT / "docs" / doc).exists(), f"docs/{doc}")

print("\nEnvironment ready." if problems == 0 else f"\n{problems} problem(s) to fix.")
sys.exit(1 if problems else 0)
