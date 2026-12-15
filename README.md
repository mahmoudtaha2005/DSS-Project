# Smart Inventory Replenishment DSS

A Decision Support Systems (DSS) mini-project built with **Python 3** (standard library only) and **SQLite (`sqlite3`)**. It helps a retail chain decide how many units of a seasonal focus product (**Winter Parka Jacket**) to order before a selling period under uncertain demand.

---

## Project Structure

```text
dss_project/
├── schema.sql                  # Star-schema DDL (products, stores, dates, sales + indexes)
├── generate_data.py            # Creates dss_inventory.db with fixed seed (RANDOM_SEED = 42)
├── analysis.sql                # 8 documented SQL business queries
├── run_sql.py                  # Executes analysis.sql, prints ASCII tables, saves outputs/
├── olap.py                     # 5 OLAP operations (Slice, Dice, Roll-up, Drill-down, Pivot)
├── decision.py                 # Payoff matrix + Maximin, Maximax, Minimax Regret, EMV (plain lists/loops)
├── main.py                     # Interactive CLI menu + What-If analysis + --run-all mode
├── README.md                   # Setup, run instructions, data source & assumptions
├── outputs/                    # Saved text reports and CSV tables for screenshots/reports
└── docs/
    ├── report_outline.md       # Structured academic report draft
    ├── presentation_outline.md # 9-slide presentation outline + live demo script
    └── code_explanation.md     # File-by-file, function-by-function plain-language guide
```

---

## Requirements & Environment

- **Python 3** (`sqlite3`, `csv`, `random`, `pathlib`, `argparse` — **zero external packages required**).
- Note: On Windows systems where the `py` launcher is configured, use `py` (or `python`).

---

## Reproducible Setup & Run Steps

### 1. Set up the SQLite database (1 command)
```bash
py generate_data.py
```
Creates `dss_inventory.db` from `schema.sql` with:
- **9 products** across **3 categories** (`Winter Apparel`, `Outdoor & Sports`, `Home & Electronics`)
- **6 stores** across **3 regions** (`North`, `East`, `South`)
- **24 monthly dates** (`2024-01-01` to `2025-12-01`)
- **1,296 sales records** (`24 × 6 × 9`), totaling **68,036 units** and **$4,749,819.00** in revenue.

### 2. Run the full DSS (1 command)
Run everything non-interactively and save all reports/CSVs to `outputs/`:
```bash
py main.py --run-all
```
Or launch the interactive menu (recommended for live demos and What-If analysis):
```bash
py main.py
```

### Individual Scripts (optional)
- `py run_sql.py` — runs all 8 SQL queries in `analysis.sql` and saves `outputs/sql_analysis.txt` + `outputs/sql_q1.csv`..`sql_q8.csv`.
- `py olap.py` — runs all 5 OLAP operations and saves `outputs/olap_analysis.txt` + `outputs/olap_pivot_product_quarter.csv`.
- `py decision.py` — runs the decision model and saves `outputs/decision_analysis.txt`, `outputs/final_recommendation.txt`, `outputs/payoff_matrix.csv`, and `outputs/regret_matrix.csv`.

---

## Data Source & Modeling Assumptions

1. **Synthetic Data Source**: All records in `dss_inventory.db` are generated deterministically by `generate_data.py` with `RANDOM_SEED = 42` to simulate a 2-year multi-store retail chain.
2. **Store Size & Regional Differences**: Each store has a size multiplier ranging from `0.75` (`Metro Galleria`, Atlanta) to `1.40` (`Northgate Flagship`, Chicago). Regional climate adjustments increase Winter Parka Jacket sales in `North` (`×1.15`) and reduce them in `South` (`×0.80`).
3. **Seasonality & Noise**: Each product follows a seasonal profile (e.g., winter peak for `Winter Parka Jacket` and `Smart Space Heater`; summer peak for `Portable Cooling Fan` and `Camping Hydration Pack`; steady demand for `LED Desk Lamp`), combined with `+5%` year-over-year growth in 2025 and multiplicative Gaussian noise (`mean=1.0`, `std=0.08`, clamped to `[0.70, 1.30]`).
4. **Focus Product Economics (`Winter Parka Jacket`)**:
   - `unit_price = $120.00`
   - `unit_cost = $70.00` (selling margin = `+$50.00` per unit)
   - `salvage_value = $20.00` (overstock loss = `-$50.00` per unsold unit)
5. **Decision Alternatives & States of Nature (Derived from DB)**:
   - Historical chain-wide monthly demand for `Winter Parka Jacket` (24 observations: `190` to `837` units) is sorted and evaluated at the 25th, 50th, and 75th percentiles (`210.25`, `485.50`, `707.50`), rounded to the nearest 10 units:
     - **Low**: `210` units
     - **Medium**: `490` units
     - **High**: `710` units
   - **State Probabilities**: Each of the 24 historical months is classified into Low (`< 350.0`), Medium (`[350.0, 600.0)`), or High (`>= 600.0`) using midpoint cutoffs, yielding `8/24 = 0.3333` each (sum = `1.0000`).
6. **Payoff Formula**:
   $$\text{Payoff}(Q, D) = \min(Q, D) \cdot \text{unit\_price} - Q \cdot \text{unit\_cost} + \max(Q - D, 0) \cdot \text{salvage\_value}$$
   Lost sales are implicitly captured as missed profit relative to ordering more (shown explicitly in the Minimax Regret matrix).

---

## Summary of Key Results (Default Parameters)

| Criterion | Mindset | Recommended Order | Key Metric |
| :--- | :--- | :---: | :---: |
| **Maximin** | Pessimistic | `210` units (Low) | `$10,500.00` min payoff |
| **Maximax** | Optimistic | `710` units (High) | `$35,500.00` max payoff |
| **Minimax Regret** | Regret-averse | `490` units (Medium) | `$14,000.00` max regret |
| **EMV** | Risk-neutral | `490` units (Medium) | `$15,166.67` expected profit |

**Final Recommendation**: Order **490 units** (`Medium Order`) of `Winter Parka Jacket`, maximizing Expected Monetary Value (`$15,166.67`) while also achieving the lowest worst-case regret (`$14,000.00`).
