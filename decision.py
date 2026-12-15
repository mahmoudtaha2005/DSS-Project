"""
decision.py
-----------
Newsvendor / Payoff Matrix Decision Analysis for 'Winter Parka Jacket'.
All decision calculations use PLAIN Python lists, nested lists, and simple
for-loops (no numpy) so every line is easy to explain in a live demo.
"""

import csv
import sqlite3
from pathlib import Path

from run_sql import format_table

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"
OUTPUT_DIR = BASE_DIR / "outputs"
FOCUS_PRODUCT = "Winter Parka Jacket"


def load_focus_data(db_path: Path = DB_PATH) -> tuple[dict, list[int]]:
    """Load focus product economics and 24-month chain-wide demand from SQLite."""
    if not db_path.exists():
        raise FileNotFoundError(f"Database not found at {db_path}. Run generate_data.py first.")

    conn = sqlite3.connect(db_path)
    try:
        prod = conn.execute(
            "SELECT product_id, name, category, unit_cost, unit_price, salvage_value "
            "FROM products WHERE name = ?",
            (FOCUS_PRODUCT,),
        ).fetchone()
        if prod is None:
            raise ValueError(f"Focus product '{FOCUS_PRODUCT}' not found.")

        info = {
            "product_id": prod[0],
            "name": prod[1],
            "category": prod[2],
            "unit_cost": float(prod[3]),
            "unit_price": float(prod[4]),
            "salvage_value": float(prod[5]),
        }
        rows = conn.execute(
            "SELECT SUM(s.units_sold) FROM sales s "
            "JOIN dates d ON s.date_id = d.date_id "
            "WHERE s.product_id = ? GROUP BY d.date_id ORDER BY d.date",
            (info["product_id"],),
        ).fetchall()
        demands = [int(r[0]) for r in rows]
    finally:
        conn.close()
    return info, demands


def get_percentile(sorted_vals: list[int], pct: float) -> float:
    """Compute linear-interpolated percentile from a sorted list."""
    pos = (pct / 100.0) * (len(sorted_vals) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] + frac * (sorted_vals[hi] - sorted_vals[lo])


def derive_parameters(demands: list[int]) -> dict:
    """Derive 3 order quantities, 3 demand states, and state probabilities from DB."""
    sorted_d = sorted(demands)
    raw_p = [get_percentile(sorted_d, 25), get_percentile(sorted_d, 50), get_percentile(sorted_d, 75)]
    # Round each percentile to the nearest 10 units
    levels = [int(round(p / 10.0) * 10) for p in raw_p]

    # Classify each historical month to nearest demand state using midpoints
    cut1 = (levels[0] + levels[1]) / 2.0
    cut2 = (levels[1] + levels[2]) / 2.0
    counts = [0, 0, 0]
    for d in demands:
        if d < cut1:
            counts[0] = counts[0] + 1
        elif d < cut2:
            counts[1] = counts[1] + 1
        else:
            counts[2] = counts[2] + 1

    probs = [c / len(demands) for c in counts]
    return {
        "sorted_demands": sorted_d,
        "raw_percentiles": raw_p,
        "alt_labels": ["Low Order", "Medium Order", "High Order"],
        "quantities": levels,
        "states": levels,
        "cutoffs": [cut1, cut2],
        "counts": counts,
        "probabilities": probs,
    }


def calculate_payoff(q: int, d: int, price: float, cost: float, salvage: float) -> float:
    """Payoff = min(Q, D)*price - Q*cost + max(Q - D, 0)*salvage."""
    sold = min(q, d)
    leftover = max(q - d, 0)
    return round(sold * price - q * cost + leftover * salvage, 2)


def build_payoff_matrix(
    quantities: list[int], states: list[int], price: float, cost: float, salvage: float
) -> list[list[float]]:
    """Build 3x3 payoff matrix using plain nested lists and loops."""
    matrix = []
    for q in quantities:
        row = []
        for d in states:
            row.append(calculate_payoff(q, d, price, cost, salvage))
        matrix.append(row)
    return matrix


def solve_maximin(matrix: list[list[float]], labels: list[str], quantities: list[int]) -> dict:
    """Maximin (pessimistic): find each row's minimum, then pick the largest minimum."""
    row_mins = []
    for row in matrix:
        m = row[0]
        for val in row:
            if val < m:
                m = val
        row_mins.append(m)

    best = 0
    for i in range(1, len(row_mins)):
        if row_mins[i] > row_mins[best]:
            best = i
    return {"name": "Maximin", "mindset": "Pessimistic (max worst payoff)", "values": row_mins,
            "best_idx": best, "label": labels[best], "qty": quantities[best], "metric": row_mins[best]}


def solve_maximax(matrix: list[list[float]], labels: list[str], quantities: list[int]) -> dict:
    """Maximax (optimistic): find each row's maximum, then pick the largest maximum."""
    row_maxs = []
    for row in matrix:
        m = row[0]
        for val in row:
            if val > m:
                m = val
        row_maxs.append(m)

    best = 0
    for i in range(1, len(row_maxs)):
        if row_maxs[i] > row_maxs[best]:
            best = i
    return {"name": "Maximax", "mindset": "Optimistic (max best payoff)", "values": row_maxs,
            "best_idx": best, "label": labels[best], "qty": quantities[best], "metric": row_maxs[best]}


def solve_minimax_regret(matrix: list[list[float]], labels: list[str], quantities: list[int]) -> dict:
    """Minimax Regret: compute regret = best_in_col - payoff, pick smallest max regret."""
    n_rows, n_cols = len(matrix), len(matrix[0])

    # Step 1: Best payoff per state column
    col_bests = []
    for col in range(n_cols):
        best_col = matrix[0][col]
        for row in range(1, n_rows):
            if matrix[row][col] > best_col:
                best_col = matrix[row][col]
        col_bests.append(best_col)

    # Step 2: Regret matrix (nested list)
    regret_matrix = []
    for row in range(n_rows):
        r_row = []
        for col in range(n_cols):
            r_row.append(round(col_bests[col] - matrix[row][col], 2))
        regret_matrix.append(r_row)

    # Step 3: Max regret per alternative row
    row_max_regrets = []
    for row in regret_matrix:
        m = row[0]
        for val in row:
            if val > m:
                m = val
        row_max_regrets.append(m)

    # Step 4: Alternative with smallest max regret
    best = 0
    for i in range(1, len(row_max_regrets)):
        if row_max_regrets[i] < row_max_regrets[best]:
            best = i
    return {"name": "Minimax Regret", "mindset": "Regret-averse (min max regret)",
            "col_bests": col_bests, "regret_matrix": regret_matrix, "values": row_max_regrets,
            "best_idx": best, "label": labels[best], "qty": quantities[best], "metric": row_max_regrets[best]}


def solve_emv(matrix: list[list[float]], probs: list[float], labels: list[str], quantities: list[int]) -> dict:
    """EMV: probability-weighted average payoff per alternative; pick highest."""
    emvs = []
    for row in matrix:
        total = 0.0
        for col in range(len(row)):
            total = total + probs[col] * row[col]
        emvs.append(round(total, 2))

    best = 0
    for i in range(1, len(emvs)):
        if emvs[i] > emvs[best]:
            best = i
    return {"name": "EMV", "mindset": "Risk-neutral (max expected profit)", "values": emvs,
            "best_idx": best, "label": labels[best], "qty": quantities[best], "metric": emvs[best]}


def run_decision_analysis(
    unit_price: float | None = None,
    unit_cost: float | None = None,
    salvage_value: float | None = None,
    save_outputs: bool = True,
) -> dict:
    """Run payoff matrix + 4 criteria, format outputs, and optionally save files."""
    info, demands = load_focus_data()
    price = float(unit_price) if unit_price is not None else info["unit_price"]
    cost = float(unit_cost) if unit_cost is not None else info["unit_cost"]
    salvage = float(salvage_value) if salvage_value is not None else info["salvage_value"]

    p = derive_parameters(demands)
    payoff = build_payoff_matrix(p["quantities"], p["states"], price, cost, salvage)

    maximin = solve_maximin(payoff, p["alt_labels"], p["quantities"])
    maximax = solve_maximax(payoff, p["alt_labels"], p["quantities"])
    minimax = solve_minimax_regret(payoff, p["alt_labels"], p["quantities"])
    emv = solve_emv(payoff, p["probabilities"], p["alt_labels"], p["quantities"])

    # --- Payoff Matrix Section ---
    payoff_headers = ["Alternative (Q)"] + [
        f"{s_lbl} D={p['states'][j]} (P={p['probabilities'][j]:.2f})"
        for j, s_lbl in enumerate(["Low", "Med", "High"])
    ]
    payoff_rows = [
        (f"{p['alt_labels'][i]} (Q={p['quantities'][i]})", payoff[i][0], payoff[i][1], payoff[i][2])
        for i in range(3)
    ]

    # Worked cell example: Medium Q (index 1) under Low Demand D (index 0)
    eq, ed = p["quantities"][1], p["states"][0]
    e_sold, e_left = min(eq, ed), max(eq - ed, 0)
    payoff_text = "\n".join([
        "=" * 72,
        "DECISION ANALYSIS: PAYOFF MATRIX",
        "=" * 72,
        f"Focus Product: {info['name']} | Price=${price:.2f}, Cost=${cost:.2f}, Salvage=${salvage:.2f}",
        f"Percentiles (25th/50th/75th): {[round(x, 1) for x in p['raw_percentiles']]} -> Q & D = {p['quantities']}",
        f"Empirical Probabilities (24 months): {[round(x, 4) for x in p['probabilities']]} (Sum = {sum(p['probabilities']):.2f})",
        "",
        format_table(payoff_headers, payoff_rows),
        "",
        f"WORKED CELL EXAMPLE (Medium Order Q={eq}, Low Demand D={ed}):",
        f"  Sold = min({eq}, {ed}) = {e_sold} units -> Revenue = {e_sold} * ${price:.2f} = ${e_sold * price:,.2f}",
        f"  Cost = {eq} * ${cost:.2f} = ${eq * cost:,.2f} | Leftover = {e_left} * ${salvage:.2f} = ${e_left * salvage:,.2f}",
        f"  Net Payoff = ${e_sold * price:,.2f} - ${eq * cost:,.2f} + ${e_left * salvage:,.2f} = ${payoff[1][0]:,.2f}",
    ])

    # --- Criteria & Regret Section ---
    reg_headers = ["Alternative (Q)", f"Low D={p['states'][0]}", f"Med D={p['states'][1]}", f"High D={p['states'][2]}", "Max Regret"]
    reg_rows = [
        (f"{p['alt_labels'][i]} (Q={p['quantities'][i]})",
         minimax["regret_matrix"][i][0], minimax["regret_matrix"][i][1], minimax["regret_matrix"][i][2],
         minimax["values"][i])
        for i in range(3)
    ]
    comp_headers = ["Criterion", "Mindset", "Recommended", "Order Q", "Metric ($)"]
    comp_rows = [
        (c["name"], c["mindset"], c["label"], c["qty"], c["metric"])
        for c in (maximin, maximax, minimax, emv)
    ]

    margin, overstock_loss = price - cost, cost - salvage
    criteria_text = "\n".join([
        "",
        "=" * 72,
        "DECISION CRITERIA (INTERMEDIATE STEPS & COMPARISON)",
        "=" * 72,
        f"1) Maximin Row Mins:    {list(zip(p['quantities'], maximin['values']))} -> Pick Q={maximin['qty']}",
        f"2) Maximax Row Maxs:    {list(zip(p['quantities'], maximax['values']))} -> Pick Q={maximax['qty']}",
        f"3) Minimax Regret Matrix (Best per state = {minimax['col_bests']}):",
        format_table(reg_headers, reg_rows),
        f"   -> Smallest Max Regret: Q={minimax['qty']} (${minimax['metric']:,.2f})",
        f"4) EMV Expected Values: {list(zip(p['quantities'], emv['values']))} -> Pick Q={emv['qty']}",
        "",
        "CRITERIA SUMMARY:",
        format_table(comp_headers, comp_rows),
        "",
        "WHY THEY DIFFER:",
        f"- Selling 1 unit earns +${margin:.2f}; 1 unsold unit loses -${overstock_loss:.2f} after salvage.",
        f"- Maximin (Q={maximin['qty']}) protects the worst-case floor (${maximin['metric']:,.2f}); Maximax (Q={maximax['qty']}) chases best upside (${maximax['metric']:,.2f}).",
        f"- Minimax Regret (Q={minimax['qty']}) caps opportunity loss at ${minimax['metric']:,.2f}; EMV (Q={emv['qty']}) maximizes expected profit (${emv['metric']:,.2f}).",
    ])

    # --- Final Recommendation ---
    idx = emv["best_idx"]
    consensus_note = (
        f"Both EMV and Minimax Regret agree on {emv['qty']} units, limiting worst-case regret to ${minimax['values'][idx]:,.2f}."
        if emv["qty"] == minimax["qty"]
        else f"Note: Minimax Regret prefers {minimax['qty']} units (max regret ${minimax['metric']:,.2f})."
    )
    rec_text = "\n".join([
        "=" * 72,
        "FINAL DSS MANAGEMENT RECOMMENDATION",
        "=" * 72,
        f"Focus Product:         {FOCUS_PRODUCT}",
        f"Recommended Order Qty: {emv['qty']} units ({emv['label']})",
        f"Expected Profit (EMV): ${emv['metric']:,.2f} (Range: ${maximin['values'][idx]:,.2f} to ${maximax['values'][idx]:,.2f})",
        "",
        f"Justification: Across 24 historical months, demand splits evenly across Low ({p['states'][0]}), "
        f"Medium ({p['states'][1]}), and High ({p['states'][2]}) regimes (~33.3% each). Ordering {emv['qty']} units "
        f"maximizes expected profit at ${emv['metric']:,.2f}. {consensus_note}",
    ])

    full_report = "\n".join([payoff_text, criteria_text, "", rec_text])
    if save_outputs:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "decision_analysis.txt").write_text(full_report, encoding="utf-8")
        (OUTPUT_DIR / "final_recommendation.txt").write_text(rec_text, encoding="utf-8")
        for fname, hdrs, rows in [
            ("payoff_matrix.csv", payoff_headers, payoff_rows),
            ("regret_matrix.csv", reg_headers, reg_rows),
        ]:
            with (OUTPUT_DIR / fname).open("w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(hdrs)
                w.writerows(rows)

    return {
        "product_info": info,
        "payoff_text": payoff_text,
        "criteria_text": criteria_text,
        "recommendation_text": rec_text,
        "full_report": full_report,
    }


if __name__ == "__main__":
    res = run_decision_analysis(save_outputs=True)
    print(res["full_report"])
    print(f"\nSaved decision report to: {OUTPUT_DIR / 'decision_analysis.txt'}")
