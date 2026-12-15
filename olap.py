"""
olap.py
-------
Demonstrates 5 classic OLAP (Online Analytical Processing) operations on the
star-schema SQLite sales cube (sales fact + products, stores, dates dimensions):
  1. Slice      (fix one dimension: year = 2024)
  2. Dice       (filter multiple dimensions: region IN {'North', 'East'} AND quarter IN {1, 4})
  3. Roll-up    (aggregate upward along time hierarchy: Month -> Quarter -> Year)
  4. Drill-down (navigate downward into detail: Year 2025 -> Quarters -> Q4 Months)
  5. Pivot      (cross-tabulate Product x Quarter total units sold)

Uses Python standard library only (sqlite3, csv, pathlib) plus table formatting
from run_sql.py.
"""

import csv
import sqlite3
from pathlib import Path

from run_sql import format_table

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"
OUTPUT_DIR = BASE_DIR / "outputs"


def olap_slice(conn: sqlite3.Connection) -> str:
    """
    SLICE: Fix one dimension (d.year = 2024) to inspect category performance
    in that single year.
    """
    sql = """
        SELECT
            p.category,
            COUNT(s.sale_id) AS sales_records,
            SUM(s.units_sold) AS total_units,
            ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE d.year = 2024
        GROUP BY p.category
        ORDER BY total_revenue DESC
    """
    cur = conn.execute(sql)
    headers = [d[0] for d in cur.description]
    rows = cur.fetchall()

    lines = [
        "[1] OLAP SLICE (Fixed Dimension: Year = 2024)",
        "    Explanation: Slicing fixes one dimension value (year = 2024) to view",
        "    a 2D cross-section of category performance without 2025 data.",
        format_table(headers, rows),
    ]
    return "\n".join(lines)


def olap_dice(conn: sqlite3.Connection) -> str:
    """
    DICE: Select a sub-cube using multiple dimensions:
    region IN ('North', 'East') AND quarter IN (1, 4).
    """
    sql = """
        SELECT
            st.region,
            'Q' || d.quarter AS quarter,
            p.category,
            SUM(s.units_sold) AS total_units,
            ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN stores st ON s.store_id = st.store_id
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE st.region IN ('North', 'East')
          AND d.quarter IN (1, 4)
        GROUP BY st.region, d.quarter, p.category
        ORDER BY st.region, d.quarter, total_revenue DESC
    """
    cur = conn.execute(sql)
    headers = [d[0] for d in cur.description]
    rows = cur.fetchall()

    lines = [
        "",
        "[2] OLAP DICE (Sub-cube: Region in {'North', 'East'} AND Quarter in {Q1, Q4})",
        "    Explanation: Dicing restricts multiple dimensions simultaneously to",
        "    isolate cold-weather quarters (Q1 & Q4) in Northern and Eastern markets.",
        format_table(headers, rows),
    ]
    return "\n".join(lines)


def olap_rollup(conn: sqlite3.Connection) -> str:
    """
    ROLL-UP: Climb the time hierarchy from finer to coarser granularity:
    Month -> Quarter -> Year (implemented via separate GROUP BY levels since
    SQLite does not support SQL ROLLUP syntax).
    """
    # Level 1 (finest): Monthly totals (showing 2024 Q4 and 2025 Q1 as sample, or summary)
    # Show all 8 quarters and 2 years, plus first 6 and last 6 months? Let's show
    # all 12 months of 2025, all 8 quarters, and both years cleanly!
    sql_month = """
        SELECT
            d.year,
            'Q' || d.quarter AS quarter,
            d.month,
            SUM(s.units_sold) AS total_units,
            ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        GROUP BY d.year, d.quarter, d.month
        ORDER BY d.year, d.month
    """
    sql_quarter = """
        SELECT
            d.year,
            'Q' || d.quarter AS quarter,
            SUM(s.units_sold) AS total_units,
            ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        GROUP BY d.year, d.quarter
        ORDER BY d.year, d.quarter
    """
    sql_year = """
        SELECT
            d.year,
            SUM(s.units_sold) AS total_units,
            ROUND(SUM(s.revenue), 2) AS total_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        GROUP BY d.year
        ORDER BY d.year
    """

    cur_m = conn.execute(sql_month)
    m_headers = [d[0] for d in cur_m.description]
    m_rows = cur_m.fetchall()

    cur_q = conn.execute(sql_quarter)
    q_headers = [d[0] for d in cur_q.description]
    q_rows = cur_q.fetchall()

    cur_y = conn.execute(sql_year)
    y_headers = [d[0] for d in cur_y.description]
    y_rows = cur_y.fetchall()

    lines = [
        "",
        "[3] OLAP ROLL-UP (Time Hierarchy: Month -> Quarter -> Year)",
        "    Explanation: Rolling up aggregates detailed monthly facts into",
        "    quarterly subtotals and then annual totals.",
        "    -- Level 1 (Base): Monthly Totals (showing all 24 months) --",
        format_table(m_headers, m_rows),
        "    -- Level 2 (Roll-up): Quarterly Totals --",
        format_table(q_headers, q_rows),
        "    -- Level 3 (Top Roll-up): Annual Totals --",
        format_table(y_headers, y_rows),
    ]
    return "\n".join(lines)


def olap_drilldown(conn: sqlite3.Connection) -> str:
    """
    DRILL-DOWN: Start at high-level Year (2025) for the focus product
    (Winter Parka Jacket), drill down to Quarters, then drill down into
    individual Months of Q4 (Oct, Nov, Dec) and Stores in December.
    """
    sql_year = """
        SELECT
            d.year,
            SUM(s.units_sold) AS parka_units,
            ROUND(SUM(s.revenue), 2) AS parka_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE p.name = 'Winter Parka Jacket' AND d.year = 2025
        GROUP BY d.year
    """
    sql_quarters = """
        SELECT
            d.year,
            'Q' || d.quarter AS quarter,
            SUM(s.units_sold) AS parka_units,
            ROUND(SUM(s.revenue), 2) AS parka_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE p.name = 'Winter Parka Jacket' AND d.year = 2025
        GROUP BY d.year, d.quarter
        ORDER BY d.quarter
    """
    sql_q4_months = """
        SELECT
            d.date,
            d.month,
            d.season,
            SUM(s.units_sold) AS parka_units,
            ROUND(SUM(s.revenue), 2) AS parka_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        WHERE p.name = 'Winter Parka Jacket' AND d.year = 2025 AND d.quarter = 4
        GROUP BY d.date_id, d.date, d.month, d.season
        ORDER BY d.month
    """
    sql_dec_stores = """
        SELECT
            st.store_name,
            st.region,
            s.units_sold AS dec_parka_units,
            ROUND(s.revenue, 2) AS dec_parka_revenue
        FROM sales s
        JOIN dates d ON s.date_id = d.date_id
        JOIN products p ON s.product_id = p.product_id
        JOIN stores st ON s.store_id = st.store_id
        WHERE p.name = 'Winter Parka Jacket' AND d.year = 2025 AND d.month = 12
        ORDER BY s.units_sold DESC
    """

    steps = [
        ("Step A - Year Summary (2025 Winter Parka Jacket):", sql_year),
        ("Step B - Drill Down to Quarters (2025 Q1..Q4):", sql_quarters),
        ("Step C - Drill Down into Q4 Months (Oct..Dec 2025):", sql_q4_months),
        ("Step D - Drill Down into December 2025 by Store:", sql_dec_stores),
    ]

    lines = [
        "",
        "[4] OLAP DRILL-DOWN (Focus Product 2025: Year -> Quarter -> Month -> Store)",
        "    Explanation: Drilling down navigates from a yearly total into finer",
        "    operational detail to see where peak Winter Parka demand happens.",
    ]
    for label, query in steps:
        cur = conn.execute(query)
        headers = [d[0] for d in cur.description]
        rows = cur.fetchall()
        lines.append(f"    -- {label} --")
        lines.append(format_table(headers, rows))
    return "\n".join(lines)


def olap_pivot(conn: sqlite3.Connection, save_csv: bool = True) -> str:
    """
    PIVOT: Cross-tabulate Product (rows) x Quarter (columns Q1..Q4) for total
    units sold across all years and stores, built with plain Python dicts/lists.
    """
    sql = """
        SELECT
            p.name AS product_name,
            d.quarter,
            SUM(s.units_sold) AS total_units
        FROM sales s
        JOIN products p ON s.product_id = p.product_id
        JOIN dates d ON s.date_id = d.date_id
        GROUP BY p.product_id, p.name, d.quarter
        ORDER BY p.product_id, d.quarter
    """
    rows = conn.execute(sql).fetchall()

    # Build a dictionary: {product_name: {1: q1_units, 2: q2_units, 3: q3_units, 4: q4_units}}
    pivot_map: dict[str, dict[int, int]] = {}
    for product_name, quarter, units in rows:
        if product_name not in pivot_map:
            pivot_map[product_name] = {1: 0, 2: 0, 3: 0, 4: 0}
        pivot_map[product_name][quarter] = units

    headers = ["product_name", "Q1", "Q2", "Q3", "Q4", "Total"]
    pivot_rows = []
    for product_name, q_dict in pivot_map.items():
        q1 = q_dict[1]
        q2 = q_dict[2]
        q3 = q_dict[3]
        q4 = q_dict[4]
        total = q1 + q2 + q3 + q4
        pivot_rows.append((product_name, q1, q2, q3, q4, total))

    # Sort descending by Total units
    pivot_rows.sort(key=lambda r: r[5], reverse=True)

    if save_csv:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        csv_path = OUTPUT_DIR / "olap_pivot_product_quarter.csv"
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
            writer.writerows(pivot_rows)

    lines = [
        "",
        "[5] OLAP PIVOT (Product x Quarter Units Sold Matrix)",
        "    Explanation: Pivoting rotates Quarter values into separate columns so",
        "    seasonal peaks (e.g., Winter Parka in Q1/Q4 vs Cooling Fan in Q2/Q3)",
        "    can be compared side by side.",
        format_table(headers, pivot_rows),
    ]
    return "\n".join(lines)


def run_all_olap(save_outputs: bool = True) -> str:
    """Run all 5 OLAP demonstrations and optionally save report/CSV to outputs/."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Please run generate_data.py first."
        )

    conn = sqlite3.connect(DB_PATH)
    try:
        sections = [
            "=" * 78,
            "OLAP MULTIDIMENSIONAL ANALYSIS REPORT",
            "=" * 78,
            olap_slice(conn),
            olap_dice(conn),
            olap_rollup(conn),
            olap_drilldown(conn),
            olap_pivot(conn, save_csv=save_outputs),
        ]
    finally:
        conn.close()

    report_text = "\n".join(sections)
    if save_outputs:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "olap_analysis.txt").write_text(report_text, encoding="utf-8")

    return report_text


def main() -> None:
    report = run_all_olap(save_outputs=True)
    print(report)
    print(f"\nSaved OLAP report to: {OUTPUT_DIR / 'olap_analysis.txt'}")


if __name__ == "__main__":
    main()
