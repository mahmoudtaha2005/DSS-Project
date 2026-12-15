"""
run_sql.py
----------
Reads SQL queries from analysis.sql, executes each query against
dss_inventory.db, prints clean formatted tables, and saves the results
to outputs/sql_analysis.txt (and CSV files for each query).

Standard library only (sqlite3, csv, pathlib).
"""

import csv
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"
SQL_PATH = BASE_DIR / "analysis.sql"
OUTPUT_DIR = BASE_DIR / "outputs"


def parse_sql_queries(sql_text: str) -> list[dict]:
    """
    Parse an SQL file into individual statements (splitting on ';' at the end
    of SQL lines, ignoring any ';' inside '--' comments) and extract the
    leading comment block (title + business question) for each query.
    """
    queries = []
    comments = []
    sql_lines = []

    for raw_line in sql_text.splitlines():
        stripped = raw_line.strip()
        if stripped.startswith("--"):
            text = stripped.lstrip("-").strip()
            if text and not set(text).issubset({"="}):
                comments.append(text)
        elif not stripped:
            # Blank line before any SQL resets file-level header banners
            if not sql_lines:
                comments = []
        else:
            sql_lines.append(raw_line)
            if stripped.endswith(";"):
                sql_stmt = "\n".join(sql_lines).rstrip(";").strip()
                if sql_stmt:
                    title = comments[0] if comments else f"Query {len(queries) + 1}"
                    description = " ".join(comments[1:]) if len(comments) > 1 else ""
                    queries.append(
                        {
                            "title": title,
                            "description": description,
                            "sql": sql_stmt,
                        }
                    )
                comments = []
                sql_lines = []

    return queries


def format_value(val, col_name: str = "") -> str:
    """Format cell values cleanly for ASCII table display."""
    if val is None:
        return "NULL"
    # Keep IDs and calendar integers unformatted (no thousands separator)
    no_comma_cols = {"year", "month", "quarter", "product_id", "store_id", "date_id", "sale_id"}
    if isinstance(val, int):
        if col_name.lower() in no_comma_cols:
            return str(val)
        return f"{val:,}"
    if isinstance(val, float):
        return f"{val:,.2f}"
    return str(val)


def format_table(headers: list[str], rows: list[tuple]) -> str:
    """Build an ASCII table with automatic column widths and alignment."""
    if not rows:
        return "(0 rows returned)"

    # Determine which columns are numeric for right-alignment
    is_numeric = []
    for col_idx in range(len(headers)):
        col_vals = [r[col_idx] for r in rows if r[col_idx] is not None]
        numeric = len(col_vals) > 0 and all(
            isinstance(v, (int, float)) for v in col_vals
        )
        is_numeric.append(numeric)

    str_rows = [
        [format_value(cell, headers[col_idx]) for col_idx, cell in enumerate(row)]
        for row in rows
    ]

    widths = []
    for col_idx, header in enumerate(headers):
        max_cell = max(len(r[col_idx]) for r in str_rows)
        widths.append(max(len(header), max_cell))

    def make_row(cells: list[str]) -> str:
        padded = []
        for idx, text in enumerate(cells):
            if is_numeric[idx]:
                padded.append(text.rjust(widths[idx]))
            else:
                padded.append(text.ljust(widths[idx]))
        return "| " + " | ".join(padded) + " |"

    separator = "+-" + "-+-".join("-" * w for w in widths) + "-+"
    header_line = "| " + " | ".join(
        h.ljust(widths[i]) for i, h in enumerate(headers)
    ) + " |"

    lines = [separator, header_line, separator]
    for r in str_rows:
        lines.append(make_row(r))
    lines.append(separator)
    return "\n".join(lines)


def run_all_queries(save_outputs: bool = True) -> str:
    """Execute every query in analysis.sql, return formatted report, and optionally save files."""
    if not DB_PATH.exists():
        raise FileNotFoundError(
            f"Database not found at {DB_PATH}. Please run generate_data.py first."
        )

    sql_text = SQL_PATH.read_text(encoding="utf-8")
    queries = parse_sql_queries(sql_text)

    if save_outputs:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(DB_PATH)
    output_sections = []
    output_sections.append("=" * 78)
    output_sections.append("SQL BUSINESS ANALYSIS REPORT (analysis.sql)")
    output_sections.append("=" * 78)

    try:
        cursor = conn.cursor()
        for idx, q in enumerate(queries, start=1):
            cursor.execute(q["sql"])
            headers = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()

            section_lines = [
                "",
                f"[{idx}] {q['title']}",
            ]
            if q["description"]:
                section_lines.append(f"    {q['description']}")
            section_lines.append(format_table(headers, rows))
            section_lines.append(f"    ({len(rows)} rows)")
            output_sections.append("\n".join(section_lines))

            if save_outputs:
                csv_path = OUTPUT_DIR / f"sql_q{idx}.csv"
                with csv_path.open("w", newline="", encoding="utf-8") as f:
                    writer = csv.writer(f)
                    writer.writerow(headers)
                    writer.writerows(rows)
    finally:
        conn.close()

    report_text = "\n".join(output_sections)

    if save_outputs:
        report_path = OUTPUT_DIR / "sql_analysis.txt"
        report_path.write_text(report_text, encoding="utf-8")

    return report_text


def main() -> None:
    report = run_all_queries(save_outputs=True)
    print(report)
    print(f"\nSaved SQL report to: {OUTPUT_DIR / 'sql_analysis.txt'}")


if __name__ == "__main__":
    main()
