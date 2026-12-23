"""
Phase 3: Execute Analytical SQL Queries & Export Results
-------------------------------------------------------
Runs all 8 queries from sql/02_analytical_queries.sql against water_quality.db,
prints formatted tables, and exports CSVs for Excel cross-checking & reporting.
"""

from pathlib import Path
import sqlite3
import pandas as pd

BASE_DIR = Path("water-quality-compliance-analytics")
DB_PATH = BASE_DIR / "data/processed/water_quality.db"
SQL_PATH = BASE_DIR / "sql/02_analytical_queries.sql"
OUT_DIR = BASE_DIR / "data/processed/sql_outputs"
OUT_DIR.mkdir(parents=True, exist_ok=True)


def main() -> None:
    raw_sql = SQL_PATH.read_text(encoding="utf-8")
    # Split on semicolon followed by newline
    statements = [s.strip() for s in raw_sql.split(";") if s.strip() and not s.strip().startswith("--") or "SELECT" in s.upper() or "WITH" in s.upper()]
    queries = []
    for stmt in raw_sql.split(";"):
        lines = [ln for ln in stmt.splitlines() if ln.strip()]
        if not lines:
            continue
        sql_body = "\n".join(lines)
        if "SELECT" in sql_body.upper():
            queries.append(sql_body)

    names = [
        "q1_executive_kpi",
        "q2_annual_trend",
        "q3_top15_states",
        "q4_pop_size_tiers",
        "q5_source_and_ownership",
        "q6_top15_contaminants",
        "q7_svi_vulnerability_tiers",
        "q8_top25_priority_systems",
    ]

    with sqlite3.connect(DB_PATH) as conn:
        for name, q in zip(names, queries):
            df = pd.read_sql_query(q, conn)
            df.to_csv(OUT_DIR / f"{name}.csv", index=False)
            print(f"\n=== {name} ===")
            print(df.to_string(index=False))


if __name__ == "__main__":
    main()
