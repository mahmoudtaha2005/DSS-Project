"""
decision.py
-----------
Decision Support System (DSS) Newsvendor / Payoff Matrix Analysis for the
focus product ('Winter Parka Jacket').

Design rule:
All decision logic (payoff matrix, Maximin, Maximax, Minimax Regret, EMV) uses
PLAIN Python lists / nested lists and simple for-loops -- no numpy, no clever
one-liners -- so every step is transparent and easy to explain in a live demo.
"""

import csv
import sqlite3
from pathlib import Path

from run_sql import format_table

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "dss_inventory.db"
OUTPUT_DIR = BASE_DIR / "outputs"
FOCUS_PRODUCT_NAME = "Winter Parka Jacket"


def load_focus_product_data(db_path: Path = DB_PATH) -> tuple[dict, list[int]]:
    """
    Query the SQLite database for:
      1. The focus product's unit_cost, unit_price, and salvage_value.
      2. Its historical monthly chain-wide demand (total units sold across all
         stores for each of the 24 months).
    """
    if not db_path.exists():
        raise FileNotFoundError(
            f"Database not found at {db_path}. Please run generate_data.py first."
        )

    conn = sqlite3.connect(db_path)
    try:
        prod_row = conn.execute(
            """
            SELECT product_id, name, category, unit_cost, unit_price, salvage_value
            FROM products
            WHERE name = ?
            """,
            (FOCUS_PRODUCT_NAME,),
        ).fetchone()

        if prod_row is None:
            raise ValueError(f"Focus product '{FOCUS_PRODUCT_NAME}' not found in DB.")

        product_info = {
            "product_id": prod_row[0],
            "name": prod_row[1],
            "category": prod_row[2],
            "unit_cost": float(prod_row[3]),
            "unit_price": float(prod_row[4]),
            "salvage_value": float(prod_row[5]),
        }

        demand_rows = conn.execute(
            """
            SELECT d.date, SUM(s.units_sold) AS monthly_demand
            FROM sales s
            JOIN dates d ON s.date_id = d.date_id
            WHERE s.product_id = ?
            GROUP BY d.date_id, d.date
            ORDER BY d.date
            """,
            (product_info["product_id"],),
        ).fetchall()

        monthly_demands = [int(r[1]) for r in demand_rows]
    finally:
        conn.close()

    return product_info, monthly_demands


def compute_percentile(sorted_values: list[int], pct: float) -> float:
    """
    Compute the p-th percentile (0 <= pct <= 100) from a sorted list of numbers
    using simple linear interpolation.
    """
    n = len(sorted_values)
    if n == 0:
        raise ValueError("Cannot compute percentile of an empty list.")
    if n == 1:
        return float(sorted_values[0])

    # Position in 0-indexed list
    pos = (pct / 100.0) * (n - 1)
    lower_idx = int(pos)
    upper_idx = lower_idx + 1
    fraction = pos - lower_idx

    if upper_idx >= n:
        return float(sorted_values[-1])

    lower_val = sorted_values[lower_idx]
    upper_val = sorted_values[upper_idx]
    return lower_val + fraction * (upper_val - lower_val)


def derive_model_parameters(monthly_demands: list[int]) -> dict:
    """
    Derive decision alternatives (order quantities), states of nature (demand
    levels), and historical state probabilities directly from the database.

    - Alternatives Q = [Low, Medium, High] = rounded 25th, 50th, 75th percentiles
    - States of Nature D = [Low, Medium, High] = same rounded percentile demand levels
    - Probabilities P = empirical frequency of historical months falling closest
      to Low, Medium, or High demand (using midpoint thresholds).
    """
    sorted_demands = sorted(monthly_demands)

    p25 = compute_percentile(sorted_demands, 25)
    p50 = compute_percentile(sorted_demands, 50)
    p75 = compute_percentile(sorted_demands, 75)

    # Round to nearest 10 units for clean, realistic order quantities
    q_low = int(round(p25 / 10.0) * 10)
    q_med = int(round(p50 / 10.0) * 10)
    q_high = int(round(p75 / 10.0) * 10)

    order_quantities = [q_low, q_med, q_high]
    state_demands = [q_low, q_med, q_high]

    # Classify each historical month into Low, Medium, or High using midpoints
    cutoff_low_med = (state_demands[0] + state_demands[1]) / 2.0
    cutoff_med_high = (state_demands[1] + state_demands[2]) / 2.0

    counts = [0, 0, 0]  # [Low count, Medium count, High count]
    for demand in monthly_demands:
        if demand < cutoff_low_med:
            counts[0] = counts[0] + 1
        elif demand < cutoff_med_high:
            counts[1] = counts[1] + 1
        else:
            counts[2] = counts[2] + 1

    total_months = len(monthly_demands)
    probabilities = []
    for c in counts:
        probabilities.append(c / total_months)

    return {
        "sorted_demands": sorted_demands,
        "raw_percentiles": [p25, p50, p75],
        "alt_labels": ["Low Order", "Medium Order", "High Order"],
        "state_labels": ["Low Demand", "Medium Demand", "High Demand"],
        "order_quantities": order_quantities,
        "state_demands": state_demands,
        "cutoffs": [cutoff_low_med, cutoff_med_high],
        "state_counts": counts,
        "total_months": total_months,
        "probabilities": probabilities,
    }


def calculate_payoff(
    order_qty: int,
    demand: int,
    unit_price: float,
    unit_cost: float,
    salvage_value: float,
) -> float:
    """
    Payoff formula for ordering Q units when realized demand is D units:
      Payoff = min(Q, D) * unit_price - Q * unit_cost + max(Q - D, 0) * salvage_value
    """
    units_sold = min(order_qty, demand)
    leftover_units = max(order_qty - demand, 0)

    sales_revenue = units_sold * unit_price
    purchase_cost = order_qty * unit_cost
    salvage_revenue = leftover_units * salvage_value

    payoff = sales_revenue - purchase_cost + salvage_revenue
    return round(payoff, 2)


def build_payoff_matrix(
    order_quantities: list[int],
    state_demands: list[int],
    unit_price: float,
    unit_cost: float,
    salvage_value: float,
) -> list[list[float]]:
    """
    Build the 3x3 payoff matrix as a nested list:
      matrix[row][col] = payoff for alternative row and state col.
    """
    matrix = []
    for q in order_quantities:
        row = []
        for d in state_demands:
            val = calculate_payoff(q, d, unit_price, unit_cost, salvage_value)
            row.append(val)
        matrix.append(row)
    return matrix


def solve_maximin(
    payoff_matrix: list[list[float]],
    alt_labels: list[str],
    order_quantities: list[int],
) -> dict:
    """
    Maximin (pessimistic / conservative criterion):
    Find the worst (minimum) payoff for each alternative, then choose the
    alternative whose worst payoff is the highest.
    """
    row_mins = []
    for row in payoff_matrix:
        # Find minimum in this row with a simple loop
        current_min = row[0]
        for val in row:
            if val < current_min:
                current_min = val
        row_mins.append(current_min)

    # Pick the index of the largest row minimum
    best_idx = 0
    for i in range(1, len(row_mins)):
        if row_mins[i] > row_mins[best_idx]:
            best_idx = i

    return {
        "criterion": "Maximin",
        "mindset": "Pessimistic (maximize worst-case payoff)",
        "row_mins": row_mins,
        "best_idx": best_idx,
        "best_label": alt_labels[best_idx],
        "best_qty": order_quantities[best_idx],
        "best_metric": row_mins[best_idx],
    }


def solve_maximax(
    payoff_matrix: list[list[float]],
    alt_labels: list[str],
    order_quantities: list[int],
) -> dict:
    """
    Maximax (optimistic / aggressive criterion):
    Find the best (maximum) payoff for each alternative, then choose the
    alternative whose best payoff is the highest.
    """
    row_maxs = []
    for row in payoff_matrix:
        current_max = row[0]
        for val in row:
            if val > current_max:
                current_max = val
        row_maxs.append(current_max)

    best_idx = 0
    for i in range(1, len(row_maxs)):
        if row_maxs[i] > row_maxs[best_idx]:
            best_idx = i

    return {
        "criterion": "Maximax",
        "mindset": "Optimistic (maximize best-case payoff)",
        "row_maxs": row_maxs,
        "best_idx": best_idx,
        "best_label": alt_labels[best_idx],
        "best_qty": order_quantities[best_idx],
        "best_metric": row_maxs[best_idx],
    }


def solve_minimax_regret(
    payoff_matrix: list[list[float]],
    alt_labels: list[str],
    order_quantities: list[int],
) -> dict:
    """
    Minimax Regret (opportunity-loss minimization):
    1. For each state (column), find the best possible payoff.
    2. Regret[i][j] = best_in_col[j] - payoff_matrix[i][j].
    3. For each alternative (row), find its maximum regret.
    4. Choose the alternative with the smallest maximum regret.
    """
    num_rows = len(payoff_matrix)
    num_cols = len(payoff_matrix[0])

    # Step 1: Best payoff in each state column
    col_bests = []
    for col in range(num_cols):
        best_in_col = payoff_matrix[0][col]
        for row in range(1, num_rows):
            if payoff_matrix[row][col] > best_in_col:
                best_in_col = payoff_matrix[row][col]
        col_bests.append(best_in_col)

    # Step 2: Build the regret matrix using nested loops
    regret_matrix = []
    for row in range(num_rows):
        regret_row = []
        for col in range(num_cols):
            regret_val = round(col_bests[col] - payoff_matrix[row][col], 2)
            regret_row.append(regret_val)
        regret_matrix.append(regret_row)

    # Step 3: Find maximum regret for each alternative
    row_max_regrets = []
    for row in regret_matrix:
        current_max = row[0]
        for val in row:
            if val > current_max:
                current_max = val
        row_max_regrets.append(current_max)

    # Step 4: Choose the alternative with the MINIMUM max regret
    best_idx = 0
    for i in range(1, len(row_max_regrets)):
        if row_max_regrets[i] < row_max_regrets[best_idx]:
            best_idx = i

    return {
        "criterion": "Minimax Regret",
        "mindset": "Regret-averse (minimize worst opportunity loss)",
        "col_bests": col_bests,
        "regret_matrix": regret_matrix,
        "row_max_regrets": row_max_regrets,
        "best_idx": best_idx,
        "best_label": alt_labels[best_idx],
        "best_qty": order_quantities[best_idx],
        "best_metric": row_max_regrets[best_idx],
    }


def solve_emv(
    payoff_matrix: list[list[float]],
    probabilities: list[float],
    alt_labels: list[str],
    order_quantities: list[int],
) -> dict:
    """
    Expected Monetary Value (EMV):
    Compute the probability-weighted average payoff for each alternative, then
    choose the alternative with the highest EMV.
    """
    emv_values = []
    for row in payoff_matrix:
        expected_val = 0.0
        for col in range(len(row)):
            expected_val = expected_val + (probabilities[col] * row[col])
        emv_values.append(round(expected_val, 2))

    best_idx = 0
    for i in range(1, len(emv_values)):
        if emv_values[i] > emv_values[best_idx]:
            best_idx = i

    return {
        "criterion": "EMV",
        "mindset": "Risk-neutral (maximize expected profit)",
        "emv_values": emv_values,
        "best_idx": best_idx,
        "best_label": alt_labels[best_idx],
        "best_qty": order_quantities[best_idx],
        "best_metric": emv_values[best_idx],
    }


def build_tradeoff_explanation(
    maximin: dict,
    maximax: dict,
    minimax: dict,
    emv: dict,
    params: dict,
    unit_price: float,
    unit_cost: float,
    salvage_value: float,
) -> str:
    """Generate a clear, dynamic explanation comparing the four criteria."""
    margin = unit_price - unit_cost
    overstock_loss = unit_cost - salvage_value

    lines = [
        "WHY THE CRITERIA AGREE OR DIFFER:",
        f"- Unit economics: selling 1 unit earns +${margin:,.2f} margin, while",
        f"  1 unsold unit loses -${overstock_loss:,.2f} after salvage (${salvage_value:,.2f}).",
        f"- Maximin chooses {maximin['best_label']} (Q={maximin['best_qty']}) because it is",
        f"  strictly pessimistic: it protects the worst-case floor (${maximin['best_metric']:,.2f})",
        "  if Low demand occurs, avoiding any overstock loss.",
        f"- Maximax chooses {maximax['best_label']} (Q={maximax['best_qty']}) because it is",
        f"  purely optimistic: it chases the highest possible profit (${maximax['best_metric']:,.2f})",
        "  assuming High demand occurs, ignoring downside risk.",
        f"- Minimax Regret chooses {minimax['best_label']} (Q={minimax['best_qty']}) because it",
        "  balances stockout regret (missed profit) against overstock regret (unsold units),",
        f"  capping maximum regret at ${minimax['best_metric']:,.2f}.",
        f"- EMV chooses {emv['best_label']} (Q={emv['best_qty']}) using empirical demand",
        f"  probabilities ({', '.join(f'{p:.1%}' for p in params['probabilities'])}), yielding",
        f"  the highest expected profit (${emv['best_metric']:,.2f}).",
    ]

    if emv["best_qty"] == minimax["best_qty"]:
        lines.append(
            f"- Consensus: Both EMV and Minimax Regret agree on Q={emv['best_qty']} units,"
        )
        lines.append(
            "  making it both profit-maximizing in expectation and robust against regret."
        )
    else:
        lines.append(
            f"- Trade-off: EMV favors Q={emv['best_qty']} for higher expected profit,"
        )
        lines.append(
            f"  whereas Minimax Regret favors Q={minimax['best_qty']} to cap worst-case regret."
        )
    return "\n".join(lines)


def build_final_recommendation(
    emv: dict,
    minimax: dict,
    maximin: dict,
    maximax: dict,
    params: dict,
    unit_price: float,
    unit_cost: float,
    salvage_value: float,
) -> str:
    """Create the final management recommendation paragraph."""
    rec_qty = emv["best_qty"]
    rec_label = emv["best_label"]
    rec_emv = emv["best_metric"]
    rec_idx = emv["best_idx"]
    worst_payoff = maximin["row_mins"][rec_idx]
    best_payoff = maximax["row_maxs"][rec_idx]
    max_regret = minimax["row_max_regrets"][rec_idx]

    margin = unit_price - unit_cost
    overstock_loss = unit_cost - salvage_value
    critical_ratio = margin / (margin + overstock_loss) if (margin + overstock_loss) > 0 else 0.0

    lines = [
        "=" * 78,
        "FINAL DSS MANAGEMENT RECOMMENDATION",
        "=" * 78,
        f"Focus Product:          {FOCUS_PRODUCT_NAME}",
        f"Recommended Order Qty:  {rec_qty} units ({rec_label})",
        f"Expected Profit (EMV):  ${rec_emv:,.2f}",
        f"Payoff Range (Min/Max): ${worst_payoff:,.2f} to ${best_payoff:,.2f}",
        f"Worst-Case Regret:      ${max_regret:,.2f}",
        f"Critical Ratio:         {critical_ratio:.2%} (Margin ${margin:,.2f} / (Margin + Overstock Loss ${overstock_loss:,.2f}))",
        "",
        "Justification:",
        (
            f"Based on 24 months of historical chain-wide sales in the database, "
            f"monthly demand for {FOCUS_PRODUCT_NAME} spans Low ({params['state_demands'][0]} units, "
            f"{params['probabilities'][0]:.1%} of months), Medium ({params['state_demands'][1]} units, "
            f"{params['probabilities'][1]:.1%}), and High ({params['state_demands'][2]} units, "
            f"{params['probabilities'][2]:.1%}). Ordering {rec_qty} units ({rec_label}) maximizes "
            f"Expected Monetary Value at ${rec_emv:,.2f}."
        ),
    ]

    if emv["best_qty"] == minimax["best_qty"]:
        lines.append(
            f"Furthermore, {rec_qty} units is also the Minimax Regret choice "
            f"(maximum regret ${max_regret:,.2f}), meaning it protects the chain against "
            f"severe lost-sales opportunity cost in peak months while limiting overstock exposure "
            f"compared to ordering {params['order_quantities'][2]} units."
        )
    else:
        lines.append(
            f"Note that Minimax Regret prefers {minimax['best_qty']} units (max regret "
            f"${minimax['best_metric']:,.2f}). Management should choose {rec_qty} units when "
            f"optimizing average seasonal profit under historical demand frequencies, or "
            f"consider {minimax['best_qty']} units if minimizing worst-case regret is prioritized."
        )

    return "\n".join(lines)


def run_decision_analysis(
    unit_price: float | None = None,
    unit_cost: float | None = None,
    salvage_value: float | None = None,
    save_outputs: bool = True,
) -> dict:
    """
    Execute the complete decision analysis pipeline and return structured results
    plus formatted text sections for display or saving.
    """
    product_info, monthly_demands = load_focus_product_data()

    # Allow interactive what-if overrides, otherwise use DB values
    price = float(unit_price) if unit_price is not None else product_info["unit_price"]
    cost = float(unit_cost) if unit_cost is not None else product_info["unit_cost"]
    salvage = float(salvage_value) if salvage_value is not None else product_info["salvage_value"]

    params = derive_model_parameters(monthly_demands)
    payoff_matrix = build_payoff_matrix(
        params["order_quantities"],
        params["state_demands"],
        price,
        cost,
        salvage,
    )

    maximin = solve_maximin(payoff_matrix, params["alt_labels"], params["order_quantities"])
    maximax = solve_maximax(payoff_matrix, params["alt_labels"], params["order_quantities"])
    minimax = solve_minimax_regret(payoff_matrix, params["alt_labels"], params["order_quantities"])
    emv = solve_emv(
        payoff_matrix,
        params["probabilities"],
        params["alt_labels"],
        params["order_quantities"],
    )

    # --- Format Section 1: Model Setup & Payoff Matrix ---
    setup_lines = [
        "=" * 78,
        "DECISION ANALYSIS: PAYOFF MATRIX & MODEL PARAMETERS",
        "=" * 78,
        f"Focus Product: {product_info['name']} ({product_info['category']})",
        f"Economics:     Unit Price = ${price:,.2f} | Unit Cost = ${cost:,.2f} | Salvage Value = ${salvage:,.2f}",
        f"Historical 24-Month Demand (sorted): {params['sorted_demands']}",
        (
            f"Percentiles (25th / 50th / 75th): "
            f"{params['raw_percentiles'][0]:.2f} -> {params['order_quantities'][0]} | "
            f"{params['raw_percentiles'][1]:.2f} -> {params['order_quantities'][1]} | "
            f"{params['raw_percentiles'][2]:.2f} -> {params['order_quantities'][2]}"
        ),
        (
            f"State Classification Cutoffs: Low < {params['cutoffs'][0]:.1f}, "
            f"Medium [{params['cutoffs'][0]:.1f}, {params['cutoffs'][1]:.1f}), "
            f"High >= {params['cutoffs'][1]:.1f}"
        ),
        (
            f"Empirical Probabilities: "
            f"Low ({params['state_counts'][0]}/{params['total_months']} = {params['probabilities'][0]:.4f}), "
            f"Medium ({params['state_counts'][1]}/{params['total_months']} = {params['probabilities'][1]:.4f}), "
            f"High ({params['state_counts'][2]}/{params['total_months']} = {params['probabilities'][2]:.4f}) "
            f"[Sum = {sum(params['probabilities']):.4f}]"
        ),
        "",
        "PAYOFF MATRIX (Net Profit in $):",
    ]

    payoff_headers = [
        "Alternative (Order Q)",
        f"Low D={params['state_demands'][0]} (P={params['probabilities'][0]:.2f})",
        f"Med D={params['state_demands'][1]} (P={params['probabilities'][1]:.2f})",
        f"High D={params['state_demands'][2]} (P={params['probabilities'][2]:.2f})",
    ]
    payoff_table_rows = []
    for i, label in enumerate(params["alt_labels"]):
        q = params["order_quantities"][i]
        payoff_table_rows.append(
            (
                f"{label} (Q={q})",
                payoff_matrix[i][0],
                payoff_matrix[i][1],
                payoff_matrix[i][2],
            )
        )
    setup_lines.append(format_table(payoff_headers, payoff_table_rows))

    # Worked example for Medium Order (row 1) under Low Demand (col 0)
    ex_q = params["order_quantities"][1]
    ex_d = params["state_demands"][0]
    ex_sold = min(ex_q, ex_d)
    ex_leftover = max(ex_q - ex_d, 0)
    ex_rev = ex_sold * price
    ex_cost = ex_q * cost
    ex_salv = ex_leftover * salvage
    ex_net = payoff_matrix[1][0]

    setup_lines.extend(
        [
            "",
            f"WORKED CELL EXAMPLE ({params['alt_labels'][1]} Q={ex_q}, {params['state_labels'][0]} D={ex_d}):",
            f"  1. Units sold      = min(Q, D) = min({ex_q}, {ex_d}) = {ex_sold} units",
            f"  2. Leftover units  = max(Q - D, 0) = max({ex_q} - {ex_d}, 0) = {ex_leftover} units",
            f"  3. Sales revenue   = {ex_sold} * ${price:,.2f} = ${ex_rev:,.2f}",
            f"  4. Purchase cost   = {ex_q} * ${cost:,.2f} = ${ex_cost:,.2f}",
            f"  5. Salvage income  = {ex_leftover} * ${salvage:,.2f} = ${ex_salv:,.2f}",
            f"  6. Net Payoff      = ${ex_rev:,.2f} - ${ex_cost:,.2f} + ${ex_salv:,.2f} = ${ex_net:,.2f}",
        ]
    )
    payoff_text = "\n".join(setup_lines)

    # --- Format Section 2: Criteria Intermediate Steps & Comparison ---
    criteria_lines = [
        "",
        "=" * 78,
        "DECISION CRITERIA ANALYSIS (INTERMEDIATE STEPS)",
        "=" * 78,
        "",
        "1) MAXIMIN CRITERION (Row Minimums -> Pick Maximum):",
    ]
    for i, label in enumerate(params["alt_labels"]):
        marker = "  <-- BEST" if i == maximin["best_idx"] else ""
        criteria_lines.append(
            f"   {label:12s} (Q={params['order_quantities'][i]}): "
            f"Row Min = ${maximin['row_mins'][i]:,.2f}{marker}"
        )

    criteria_lines.extend(
        [
            "",
            "2) MAXIMAX CRITERION (Row Maximums -> Pick Maximum):",
        ]
    )
    for i, label in enumerate(params["alt_labels"]):
        marker = "  <-- BEST" if i == maximax["best_idx"] else ""
        criteria_lines.append(
            f"   {label:12s} (Q={params['order_quantities'][i]}): "
            f"Row Max = ${maximax['row_maxs'][i]:,.2f}{marker}"
        )

    criteria_lines.extend(
        [
            "",
            "3) MINIMAX REGRET CRITERION:",
            (
                f"   Best Payoff per State: "
                f"Low=${minimax['col_bests'][0]:,.2f}, "
                f"Med=${minimax['col_bests'][1]:,.2f}, "
                f"High=${minimax['col_bests'][2]:,.2f}"
            ),
            "   Regret Matrix (Best in State - Cell Payoff):",
        ]
    )
    regret_headers = [
        "Alternative (Order Q)",
        f"Low D={params['state_demands'][0]}",
        f"Med D={params['state_demands'][1]}",
        f"High D={params['state_demands'][2]}",
        "Max Regret",
    ]
    regret_table_rows = []
    for i, label in enumerate(params["alt_labels"]):
        q = params["order_quantities"][i]
        regret_table_rows.append(
            (
                f"{label} (Q={q})",
                minimax["regret_matrix"][i][0],
                minimax["regret_matrix"][i][1],
                minimax["regret_matrix"][i][2],
                minimax["row_max_regrets"][i],
            )
        )
    criteria_lines.append(format_table(regret_headers, regret_table_rows))
    criteria_lines.append(
        f"   --> Smallest Max Regret: {minimax['best_label']} (Q={minimax['best_qty']}) "
        f"with Max Regret = ${minimax['best_metric']:,.2f}"
    )

    criteria_lines.extend(
        [
            "",
            "4) EXPECTED MONETARY VALUE (EMV = Sum of P(state) * Payoff):",
        ]
    )
    for i, label in enumerate(params["alt_labels"]):
        terms = " + ".join(
            f"({params['probabilities'][j]:.3f} * {payoff_matrix[i][j]:,.2f})"
            for j in range(3)
        )
        marker = "  <-- BEST" if i == emv["best_idx"] else ""
        criteria_lines.append(
            f"   {label:12s} (Q={params['order_quantities'][i]}): "
            f"{terms} = ${emv['emv_values'][i]:,.2f}{marker}"
        )

    criteria_lines.extend(
        [
            "",
            "CRITERIA COMPARISON SUMMARY:",
        ]
    )
    comp_headers = ["Criterion", "Decision Mindset", "Recommended Alt", "Order Qty", "Metric Value ($)"]
    comp_rows = [
        (maximin["criterion"], maximin["mindset"], maximin["best_label"], maximin["best_qty"], maximin["best_metric"]),
        (maximax["criterion"], maximax["mindset"], maximax["best_label"], maximax["best_qty"], maximax["best_metric"]),
        (minimax["criterion"], minimax["mindset"], minimax["best_label"], minimax["best_qty"], minimax["best_metric"]),
        (emv["criterion"], emv["mindset"], emv["best_label"], emv["best_qty"], emv["best_metric"]),
    ]
    criteria_lines.append(format_table(comp_headers, comp_rows))
    criteria_lines.append("")
    criteria_lines.append(
        build_tradeoff_explanation(
            maximin, maximax, minimax, emv, params, price, cost, salvage
        )
    )
    criteria_text = "\n".join(criteria_lines)

    recommendation_text = build_final_recommendation(
        emv, minimax, maximin, maximax, params, price, cost, salvage
    )

    full_report = "\n".join([payoff_text, criteria_text, "", recommendation_text])

    if save_outputs:
        OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
        (OUTPUT_DIR / "decision_analysis.txt").write_text(full_report, encoding="utf-8")
        (OUTPUT_DIR / "final_recommendation.txt").write_text(
            recommendation_text, encoding="utf-8"
        )

        # Save payoff and regret matrices as CSVs for screenshots/reports
        with (OUTPUT_DIR / "payoff_matrix.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(payoff_headers)
            writer.writerows(payoff_table_rows)

        with (OUTPUT_DIR / "regret_matrix.csv").open("w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(regret_headers)
            writer.writerows(regret_table_rows)

    return {
        "product_info": product_info,
        "params": params,
        "payoff_matrix": payoff_matrix,
        "maximin": maximin,
        "maximax": maximax,
        "minimax": minimax,
        "emv": emv,
        "payoff_text": payoff_text,
        "criteria_text": criteria_text,
        "recommendation_text": recommendation_text,
        "full_report": full_report,
    }


def main() -> None:
    results = run_decision_analysis(save_outputs=True)
    print(results["full_report"])
    print(f"\nSaved decision report to: {OUTPUT_DIR / 'decision_analysis.txt'}")


if __name__ == "__main__":
    main()
