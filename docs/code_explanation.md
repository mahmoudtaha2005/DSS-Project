# Plain-Language Code Explanation (Demo Q&A Guide)

---

## 1. `schema.sql` — Database Blueprint
Defines a **star schema** in SQLite:
- **Dimension tables**: `products`, `stores`, `dates` (24 monthly dates, 2024–2025).
- **Fact table**: `sales` (`units_sold`, `revenue`) linked via foreign keys.
- **Indexes**: 6 indexes speed up `JOIN` and `GROUP BY` queries.

## 2. `generate_data.py` — Reproducible Data Generator
Builds `dss_inventory.db` from `schema.sql` using `RANDOM_SEED = 42`:
- `populate_products`, `populate_stores`, `populate_dates`: insert 9 products (3 categories), 6 stores (3 regions, multipliers `0.75`–`1.40`), and 24 months.
- `seasonal_multiplier` & `populate_sales`: generate `1,296` rows (`24 × 6 × 9`) with clear winter demand peaks for `Winter Parka Jacket`, `+5%` 2025 growth, and bounded Gaussian noise.

## 3. `analysis.sql` & `run_sql.py` — SQL Business Analysis
- `analysis.sql`: **6 core SQL queries** (`Q1`–`Q6`) using `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, and `SUM`/`AVG`/`COUNT`/`MIN`/`MAX`.
- `run_sql.py`: `parse_sql_queries` splits statements, `format_table` builds aligned ASCII tables, and `run_all_queries` saves `outputs/sql_analysis.txt` + `sql_q1.csv`..`sql_q6.csv`.

## 4. `olap.py` — Multidimensional OLAP Operations
Implements **4 OLAP operations**:
- `olap_slice`: fixes `year = 2024` to show category totals for 2024.
- `olap_dice`: filters `region IN ('North', 'East') AND quarter IN (1, 4)`.
- `olap_rollup`: aggregates `Month (2025) -> Quarter -> Year` via separate `GROUP BY` levels.
- `olap_pivot`: builds a `Product × Quarter` (`Q1..Q4`, `Total`) cross-tabulation using a plain Python dictionary.

## 5. `decision.py` — Payoff Matrix & Decision Criteria
Uses **plain Python lists, nested lists, and simple `for` loops**:
- `load_focus_data` & `derive_parameters`: reads 24-month `Winter Parka Jacket` demand, computes 25th/50th/75th percentiles (`210`, `490`, `710`), and computes empirical probabilities (`8/24 = 0.3333` each).
- `calculate_payoff` & `build_payoff_matrix`: computes `min(Q, D)*price - Q*cost + max(Q - D, 0)*salvage` in a `3 × 3` nested list.
- `solve_maximin`, `solve_maximax`, `solve_minimax_regret`, `solve_emv`: compute all 4 criteria step by step with loops.
- `run_decision_analysis`: formats the payoff matrix, worked cell example (`Q=490, D=210`), regret matrix, comparison table, and recommendation, saving reports/CSVs to `outputs/`.

## 6. `main.py` — CLI Menu & What-If Analysis
- `show_data_summary`: displays table row counts and totals.
- `run_what_if`: overrides `unit_price`, `unit_cost`, and `salvage_value` in memory (or resets with `'r'`).
- `interactive_menu` & `main`: runs menu options `0`–`7` or `--run-all`.
