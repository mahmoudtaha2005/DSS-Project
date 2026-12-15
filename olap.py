"""
olap.py
-------
Demonstrates 4 core OLAP operations on the SQLite star-schema sales cube:
  1. Slice   (fix year = 2024)
  2. Dice    (region IN {'North', 'East'} AND quarter IN {1, 4})
  3. Roll-up (Month -> Quarter -> Year using GROUP BY levels)
  4. Pivot   (Product x Quarter units sold matrix)
"""

import csv
import sqlite3
from pathlib import Path

from run_sql import format_table

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"
OUTPUT_DIR = BASE_DIR / "outputs"


def _query_table(conn: sqlite3.Connection, sql: str) -> str:
    """Run an SQL query and return its formatted ASCII table."""
    cur = conn.execute(sql)
    headers = [d[0] for d in cur.description]
    return format_table(headers, cur.fetchall())


def olap_slice(conn: sqlite3.Connection) -> str:
    """SLICE: Fix one dimension (year = 2024) to inspect category sales."""
    table = _query_table(
        conn,
        """
        SELECT p.category, SUM(s.units_sold) AS total_units, ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE d.year = 2024
        GROUP BY p.category
        ORDER BY total_revenue DESC
        """,
    )
    return "\n".join([
        "[1] OLAP SLICE (Fixed: Year = 2024)",
        "    Fixes one dimension (year = 2024) to view category performance for that year.",
        table,
    ])


def olap_dice(conn: sqlite3.Connection) -> str:
    """DICE: Filter multiple dimensions (region in North/East AND quarter in Q1/Q4)."""
    table = _query_table(
        conn,
        """
        SELECT st.region, 'Q' || d.quarter AS quarter, p.category,
               SUM(s.units_sold) AS total_units, ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN stores st ON s.store_id = st.store_id
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE st.region IN ('North', 'East') AND d.quarter IN (1, 4)
        GROUP BY st.region, d.quarter, p.category
        ORDER BY st.region, d.quarter, total_revenue DESC
        """,
    )
    return "\n".join([
        "",
        "[2] OLAP DICE (Region in {'North', 'East'} AND Quarter in {Q1, Q4})",
        "    Selects a sub-cube across two dimensions to isolate cold-season Northern/Eastern sales.",
        table,
    ])


def olap_rollup(conn: sqlite3.Connection) -> str:
    """ROLL-UP: Aggregate upward along time hierarchy (Month -> Quarter -> Year)."""
    month_tbl = _query_table(
        conn,
        """
        SELECT d.year, 'Q' || d.quarter AS quarter, d.month,
               SUM(s.units_sold) AS total_units, ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s JOIN dates d ON s.date_id = d.date_id
        WHERE d.year = 2025
        GROUP BY d.year, d.quarter, d.month
        ORDER BY d.month
        """,
    )
    quarter_tbl = _query_table(
        conn,
        """
        SELECT d.year, 'Q' || d.quarter AS quarter,
               SUM(s.units_sold) AS total_units, ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s JOIN dates d ON s.date_id = d.date_id
        GROUP BY d.year, d.quarter
        ORDER BY d.year, d.quarter
        """,
    )
    year_tbl = _query_table(
        conn,
        """
        SELECT d.year, SUM(s.units_sold) AS total_units, ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s JOIN dates d ON s.date_id = d.date_id
        GROUP BY d.year
        ORDER BY d.year
        """,
    )
    return "\n".join([
        "",
        "[3] OLAP ROLL-UP (Time Hierarchy: Month -> Quarter -> Year)",
        "    Aggregates monthly facts up to quarterly and annual totals (via GROUP BY levels).",
        "    -- Level 1 (Monthly, 2025 shown) --",
        month_tbl,
        "    -- Level 2 (Quarterly Roll-up) --",
        quarter_tbl,
        "    -- Level 3 (Annual Roll-up) --",
        year_tbl,
    ])


def olap_pivot(conn: sqlite3.Connection, save_csv: bool = True) -> str:
    """PIVOT: Cross-tabulate Product (rows) x Quarter (columns Q1..Q4) units sold."""
    rows = conn.execute(
        """
        SELECT p.name, d.quarter, SUM(s.units_sold)
        FROM sales s
        JOIN products p ON s.product_id = p.product_id
        JOIN dates d ON s.date_id = d.date_id
        GROUP BY p.product_id, p.name, d.quarter
        ORDER BY p.product_id, d.quarter
        """
    ).fetchall()

    pivot_map: dict[str, dict[int, int]] = {}
    for name, q, units in rows:
        if name not in pivot_map:
            pivot_map[name] = {1: 0, 2: 0, 3: 0, 4: 0}
        pivot_map[name][q] = units

    headers = ["product_name", "Q1", "Q2", "Q3", "Q4", "Total"]
    pivot_rows = sorted(
        [(n, q[1], q[2], q[3], q[4], q[1] + q[2] + q[3] + q[4]) for n, q in pivot_map.items()],
        key=lambda r: r[5],
        reverse=True,
    )

    if save_csv:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        with (OUTPUT_DIR / "olap_pivot_product_quarter.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(pivot_rows)

    return "\n".join([
        "",
        "[4] OLAP PIVOT (Product x Quarter Units Sold)",
        "    Rotates quarters into columns to compare winter vs. summer seasonal peaks side by side.",
        format_table(headers, pivot_rows),
    ])


def run_all_olap(save_outputs: bool = True) -> str:
    """Execute all 4 OLAP operations and optionally save report/CSV."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found at {DB_PATH}. Run generate_data.py first.")

    conn = sqlite3.connect(DB_PATH)
    try:
        report = "\n".join([
            "=" * 72,
            "OLAP MULTIDIMENSIONAL ANALYSIS REPORT",
            "=" * 72,
            olap_slice(conn),
            olap_dice(conn),
            olap_rollup(conn),
            olap_pivot(conn, save_csv=save_outputs),
        ])
    finally:
        conn.close()

    if save_outputs:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "olap_analysis.txt").write_text(report, encoding="utf-8")
    return report


if __name__ == "__main__":
    print(run_all_olap(save_outputs=True))
    print(f"\nSaved OLAP report to: {OUTPUT_DIR / 'olap_analysis.txt'}")
