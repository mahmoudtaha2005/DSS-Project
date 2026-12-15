"""
main.py
-------
Interactive Command-Line Menu for the Smart Inventory Replenishment DSS.

Menu options:
  1) Show data summary
  2) Run SQL analysis
  3) Run OLAP operations
  4) Show payoff matrix (and worked cell example)
  5) Run all decision criteria (Maximin, Maximax, Minimax Regret, EMV)
  6) Show final DSS recommendation
  7) What-if analysis (change unit_price / unit_cost / salvage_value)
  8) Run everything and save all reports to outputs/
  0) Exit

You can also run everything non-interactively with:
  py main.py --run-all
"""

import argparse
import sqlite3
from pathlib import Path

from decision import run_decision_analysis
from olap import run_all_olap
from run_sql import format_table, run_all_queries

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"


def ensure_database_exists() -> bool:
    """Verify dss_inventory.db exists before running queries."""
    if not DB_PATH.exists():
        print(f"ERROR: Database not found at {DB_PATH}")
        print("Please run 'py generate_data.py' first to create and populate it.")
        return False
    return True


def show_data_summary() -> str:
    """Print an overview of tables, date span, stores, products, and totals."""
    conn = sqlite3.connect(DB_PATH)
    try:
        counts = []
        for table in ("products", "stores", "dates", "sales"):
            n = conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            counts.append((table, n))

        date_span = conn.execute(
            "SELECT MIN(date), MAX(date), COUNT(DISTINCT year) FROM dates"
        ).fetchone()

        totals = conn.execute(
            "SELECT SUM(units_sold), ROUND(SUM(revenue), 2) FROM sales"
        ).fetchone()

        regions = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT region FROM stores ORDER BY region"
            ).fetchall()
        ]
        categories = [
            r[0]
            for r in conn.execute(
                "SELECT DISTINCT category FROM products ORDER BY category"
            ).fetchall()
        ]
    finally:
        conn.close()

    lines = [
        "=" * 78,
        "DATABASE SUMMARY (dss_inventory.db)",
        "=" * 78,
        f"Date Coverage: {date_span[0]} to {date_span[1]} ({date_span[2]} years, 24 months)",
        f"Regions (3):   {', '.join(regions)}",
        f"Categories (3): {', '.join(categories)}",
        f"Total Volume:  {totals[0]:,} units sold | Total Revenue: ${totals[1]:,.2f}",
        "",
        "Table Row Counts:",
        format_table(["table_name", "row_count"], counts),
    ]
    report = "\n".join(lines)
    print(report)
    return report


def prompt_float(prompt_text: str, current_val: float) -> float:
    """Read a positive float from user input, keeping current_val on blank input."""
    while True:
        raw = input(f"{prompt_text} [current ${current_val:.2f}, Enter to keep]: ").strip()
        if raw == "":
            return current_val
        try:
            val = float(raw)
            if val < 0:
                print("Value must be non-negative.")
                continue
            return val
        except ValueError:
            print("Invalid number. Please enter a numeric value (e.g., 125.50).")


def run_what_if(state: dict) -> None:
    """Allow interactive editing of price, cost, and salvage value."""
    print("\n--- WHAT-IF SENSITIVITY ANALYSIS ---")
    print("Adjust economic parameters for Winter Parka Jacket (or type 'r' to reset).")
    choice = input("Press Enter to edit values, or 'r' to reset to DB defaults: ").strip().lower()
    if choice == "r":
        state["unit_price"] = None
        state["unit_cost"] = None
        state["salvage_value"] = None
        print("Parameters reset to database defaults.")
        res = run_decision_analysis(save_outputs=False)
        print(res["criteria_text"])
        print()
        print(res["recommendation_text"])
        return

    # Load current effective values
    current = run_decision_analysis(
        unit_price=state["unit_price"],
        unit_cost=state["unit_cost"],
        salvage_value=state["salvage_value"],
        save_outputs=False,
    )
    info = current["product_info"]
    cur_price = state["unit_price"] if state["unit_price"] is not None else info["unit_price"]
    cur_cost = state["unit_cost"] if state["unit_cost"] is not None else info["unit_cost"]
    cur_salvage = (
        state["salvage_value"] if state["salvage_value"] is not None else info["salvage_value"]
    )

    new_price = prompt_float("Enter Unit Selling Price ($)", cur_price)
    new_cost = prompt_float("Enter Unit Purchase Cost ($)", cur_cost)
    new_salvage = prompt_float("Enter Unit Salvage Value ($)", cur_salvage)

    if new_salvage > new_cost:
        print("Warning: Salvage value exceeds unit cost; risk-free overstock assumed.")
    if new_cost >= new_price:
        print("Warning: Unit cost >= unit price; every unit sold yields zero or negative margin.")

    state["unit_price"] = new_price
    state["unit_cost"] = new_cost
    state["salvage_value"] = new_salvage

    updated = run_decision_analysis(
        unit_price=new_price,
        unit_cost=new_cost,
        salvage_value=new_salvage,
        save_outputs=False,
    )
    print("\n--- UPDATED WHAT-IF RESULTS (in memory; outputs/ untouched) ---")
    print(updated["payoff_text"])
    print(updated["criteria_text"])
    print()
    print(updated["recommendation_text"])


def run_all_pipeline() -> None:
    """Run summary, SQL, OLAP, and decision analysis and save all outputs."""
    show_data_summary()
    print()
    print(run_all_queries(save_outputs=True))
    print()
    print(run_all_olap(save_outputs=True))
    print()
    res = run_decision_analysis(save_outputs=True)
    print(res["full_report"])
    print("\nAll reports and CSVs saved to: " + str(BASE_DIR / "outputs"))


def interactive_menu() -> None:
    """Display the interactive DSS menu loop."""
    if not ensure_database_exists():
        return

    # Holds optional what-if overrides during the interactive session
    what_if_state: dict[str, float | None] = {
        "unit_price": None,
        "unit_cost": None,
        "salvage_value": None,
    }

    while True:
        default_res = run_decision_analysis(
            unit_price=what_if_state["unit_price"],
            unit_cost=what_if_state["unit_cost"],
            salvage_value=what_if_state["salvage_value"],
            save_outputs=False,
        )
        p_info = default_res["product_info"]
        eff_price = (
            what_if_state["unit_price"]
            if what_if_state["unit_price"] is not None
            else p_info["unit_price"]
        )
        eff_cost = (
            what_if_state["unit_cost"]
            if what_if_state["unit_cost"] is not None
            else p_info["unit_cost"]
        )
        eff_salv = (
            what_if_state["salvage_value"]
            if what_if_state["salvage_value"] is not None
            else p_info["salvage_value"]
        )
        mode_tag = (
            "WHAT-IF ACTIVE"
            if any(v is not None for v in what_if_state.values())
            else "DB Defaults"
        )

        print("\n" + "=" * 64)
        print(" SMART INVENTORY REPLENISHMENT DSS - MAIN MENU")
        print(
            f" Focus: {p_info['name']} | Price=${eff_price:.2f}, "
            f"Cost=${eff_cost:.2f}, Salvage=${eff_salv:.2f} [{mode_tag}]"
        )
        print("=" * 64)
        print(" 1) Show data summary")
        print(" 2) Run SQL analysis")
        print(" 3) Run OLAP operations")
        print(" 4) Show payoff matrix (and worked example)")
        print(" 5) Run all decision criteria (Maximin, Maximax, Minimax Regret, EMV)")
        print(" 6) Final DSS recommendation")
        print(" 7) What-if analysis (change price / cost / salvage)")
        print(" 8) Run full pipeline & save all outputs")
        print(" 0) Exit")
        print("=" * 64)

        choice = input("Select an option (0-8): ").strip()

        if choice == "1":
            show_data_summary()
        elif choice == "2":
            print(run_all_queries(save_outputs=True))
        elif choice == "3":
            print(run_all_olap(save_outputs=True))
        elif choice == "4":
            print(default_res["payoff_text"])
        elif choice == "5":
            print(default_res["criteria_text"])
        elif choice == "6":
            print(default_res["recommendation_text"])
        elif choice == "7":
            run_what_if(what_if_state)
        elif choice == "8":
            run_all_pipeline()
        elif choice == "0":
            print("Exiting Smart Inventory Replenishment DSS. Goodbye!")
            break
        else:
            print("Invalid choice. Please enter a number between 0 and 8.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Smart Inventory Replenishment DSS Command-Line Interface"
    )
    parser.add_argument(
        "--run-all",
        action="store_true",
        help="Run summary, SQL, OLAP, and decision analysis non-interactively and exit.",
    )
    args = parser.parse_args()

    if not ensure_database_exists():
        return

    if args.run_all:
        run_all_pipeline()
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
