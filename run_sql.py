"""
run_sql.py
----------
Runs all queries in analysis.sql against dss_inventory.db,
prints formatted ASCII tables, and saves outputs/sql_analysis.txt + CSVs.
"""

import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"
SQL_PATH = BASE_DIR / "analysis.sql"
OUTPUT_DIR = BASE_DIR / "outputs"


def parse_sql_queries(sql_text: str) -> list[dict]:
    """Split analysis.sql into individual queries with their leading comments."""
    queries = []
    comments = []
    sql_lines = []

    for line in sql_text.splitlines():
        s = line.strip()
        if s.startswith("--"):
            text = s.lstrip("-").strip()
            if text and not set(text).issubset({"="}):
                comments.append(text)
        elif not s:
            if not sql_lines:
                comments = []
        else:
            sql_lines.append(line)
            if s.endswith(";"):
                stmt = "\n".join(sql_lines).rstrip(";").strip()
                if stmt:
                    queries.append({
                        "title": comments[0] if comments else f"Query {len(queries) + 1}",
                        "description": " ".join(comments[1:]),
                        "sql": stmt,
                    })
                comments, sql_lines = [], []
    return queries


def format_value(val, col_name: str = "") -> str:
    """Format values cleanly (no commas on IDs or calendar integers)."""
    if val is None:
        return "NULL"
    no_comma = {"year", "month", "quarter", "product_id", "store_id", "date_id"}
    if isinstance(val, int):
        return str(val) if col_name.lower() in no_comma else f"{val:,}"
    if isinstance(val, float):
        return f"{val:,.2f}"
    return str(val)


def format_table(headers: list[str], rows: list[tuple]) -> str:
    """Return a clean aligned ASCII table."""
    if not rows:
        return "(0 rows)"

    is_num = [
        any(r[i] is not None for r in rows)
        and all(isinstance(r[i], (int, float)) for r in rows if r[i] is not None)
        for i in range(len(headers))
    ]
    str_rows = [[format_value(r[i], headers[i]) for i in range(len(headers))] for r in rows]
    widths = [max(len(headers[i]), max(len(r[i]) for r in str_rows)) for i in range(len(headers))]

    sep = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    head = "| " + " | ".join(headers[i].ljust(widths[i]) for i in range(len(headers))) + " |"
    lines = [sep, head, sep]
    for r in str_rows:
        cells = [r[i].rjust(widths[i]) if is_num[i] else r[i].ljust(widths[i]) for i in range(len(headers))]
        lines.append("| " + " | ".join(cells) + " |")
    lines.append(sep)
    return "\n".join(lines)


def run_all_queries(save_outputs: bool = True) -> str:
    """Execute all queries in analysis.sql and optionally save outputs."""
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Database not found at {DB_PATH}. Run generate_data.py first.")

    queries = parse_sql_queries(SQL_PATH.read_text(encoding="utf-8"))
    if save_outputs:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    sections = ["=" * 72, "SQL BUSINESS ANALYSIS REPORT (analysis.sql)", "=" * 72]
    try:
        cur = conn.cursor()
        for idx, q in enumerate(queries, start=1):
            cur.execute(q["sql"])
            headers = [d[0] for d in cur.description]
            rows = cur.fetchall()

            block = ["", f"[{idx}] {q['title']}"]
            if q["description"]:
                block.append(f"    {q['description']}")
            block.append(format_table(headers, rows))
            sections.append("\n".join(block))

            if save_outputs:
                with (OUTPUT_DIR / f"sql_q{idx}.csv").open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(rows)
    finally:
        conn.close()

    report = "\n".join(sections)
    if save_outputs:
        (OUTPUT_DIR / "sql_analysis.txt").write_text(report, encoding="utf-8")
    return report


if __name__ == "__main__":
    print(run_all_queries(save_outputs=True))
    print(f"\nSaved SQL report to: {OUTPUT_DIR / 'sql_analysis.txt'}")
