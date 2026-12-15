"""
main.py
-------
Simple CLI menu for the Smart Inventory Replenishment DSS.
Supports interactive mode ('py main.py') and one-command batch mode ('py main.py --run-all').
"""

import argparse
import sqlite3
from pathlib import Path

from decision import run_decision_analysis
from olap import run_all_olap
from run_sql import format_table, run_all_queries

DB_PATH = Path(__file__).resolve().parent / "dss_inventory.db"


def show_data_summary() -> None:
    """Print table row counts, date span, and overall sales totals."""
    conn = sqlite3.connect(DB_PATH)
    try:
        counts = [(t, conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0])
                  for t in ("products", "stores", "dates", "sales")]
        d_min, d_max = conn.execute("SELECT MIN(date), MAX(date) FROM dates").fetchone()
        units, rev = conn.execute("SELECT SUM(units_sold), ROUND(SUM(revenue), 2) FROM sales").fetchone()
    finally:
        conn.close()

    print("=" * 72)
    print("DATA SUMMARY (dss_inventory.db)")
    print("=" * 72)
    print(f"Period: {d_min} to {d_max} (24 months) | Total Units: {units:,} | Revenue: ${rev:,.2f}")
    print(format_table(["table_name", "rows"], counts))


def prompt_float(label: str, current: float) -> float:
    """Read a non-negative float or keep current value on blank Enter."""
    while True:
        raw = input(f"{label} [current ${current:.2f}, Enter to keep]: ").strip()
        if raw == "":
            return current
        try:
            val = float(raw)
            if val >= 0:
                return val
        except ValueError:
            pass
        print("Please enter a valid non-negative number.")


def run_what_if(state: dict) -> None:
    """Interactive What-If sensitivity analysis for price, cost, and salvage."""
    print("\n--- WHAT-IF ANALYSIS (Winter Parka Jacket) ---")
    if input("Press Enter to edit values, or 'r' to reset to DB defaults: ").strip().lower() == "r":
        state.update({"unit_price": None, "unit_cost": None, "salvage_value": None})
        res = run_decision_analysis(save_outputs=False)
        print("Reset to DB defaults.\n" + res["criteria_text"] + "\n" + res["recommendation_text"])
        return

    info = run_decision_analysis(save_outputs=False)["product_info"]
    cur_p = state["unit_price"] if state["unit_price"] is not None else info["unit_price"]
    cur_c = state["unit_cost"] if state["unit_cost"] is not None else info["unit_cost"]
    cur_s = state["salvage_value"] if state["salvage_value"] is not None else info["salvage_value"]

    state["unit_price"] = prompt_float("Unit Selling Price ($)", cur_p)
    state["unit_cost"] = prompt_float("Unit Purchase Cost ($)", cur_c)
    state["salvage_value"] = prompt_float("Unit Salvage Value ($)", cur_s)

    updated = run_decision_analysis(
        state["unit_price"], state["unit_cost"], state["salvage_value"], save_outputs=False
    )
    print("\n--- WHAT-IF RESULTS (in memory; outputs/ unchanged) ---")
    print(updated["payoff_text"])
    print(updated["criteria_text"])
    print(updated["recommendation_text"])


def run_all() -> None:
    """Run summary, SQL, OLAP, and decision analysis and save all outputs."""
    show_data_summary()
    print("\n" + run_all_queries(save_outputs=True))
    print("\n" + run_all_olap(save_outputs=True))
    print("\n" + run_decision_analysis(save_outputs=True)["full_report"])


def interactive_menu() -> None:
    """Interactive CLI menu loop."""
    state: dict[str, float | None] = {"unit_price": None, "unit_cost": None, "salvage_value": None}

    while True:
        res = run_decision_analysis(
            state["unit_price"], state["unit_cost"], state["salvage_value"], save_outputs=False
        )
        info = res["product_info"]
        p = state["unit_price"] if state["unit_price"] is not None else info["unit_price"]
        c = state["unit_cost"] if state["unit_cost"] is not None else info["unit_cost"]
        s = state["salvage_value"] if state["salvage_value"] is not None else info["salvage_value"]
        tag = "WHAT-IF" if any(v is not None for v in state.values()) else "DB Defaults"

        print(f"\n{'=' * 60}")
        print(" SMART INVENTORY REPLENISHMENT DSS")
        print(f" {info['name']} | Price=${p:.2f} Cost=${c:.2f} Salvage=${s:.2f} [{tag}]")
        print("=" * 60)
        print(" 1) Show data summary")
        print(" 2) Run SQL analysis")
        print(" 3) Run OLAP operations")
        print(" 4) Show payoff matrix")
        print(" 5) Run all decision criteria")
        print(" 6) Final recommendation")
        print(" 7) What-if analysis (change price/cost/salvage)")
        print(" 0) Exit")
        print("=" * 60)

        choice = input("Select (0-7): ").strip()
        if choice == "1":
            show_data_summary()
        elif choice == "2":
            print(run_all_queries(save_outputs=True))
        elif choice == "3":
            print(run_all_olap(save_outputs=True))
        elif choice == "4":
            print(res["payoff_text"])
        elif choice == "5":
            print(res["criteria_text"])
        elif choice == "6":
            print(res["recommendation_text"])
        elif choice == "7":
            run_what_if(state)
        elif choice == "0":
            print("Goodbye!")
            break
        else:
            print("Invalid choice. Enter 0-7.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Smart Inventory Replenishment DSS CLI")
    parser.add_argument("--run-all", action="store_true", help="Run full pipeline non-interactively.")
    args = parser.parse_args()

    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}. Run 'py generate_data.py' first.")
        return

    if args.run_all:
        run_all()
    else:
        interactive_menu()


if __name__ == "__main__":
    main()
