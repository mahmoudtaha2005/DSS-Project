# Plain-Language Code Explanation (Demo Q&A Guide)

Use this guide during your live demo to explain what each file and function does without needing to read code line by line from scratch.

---

## 1. `schema.sql` — Database Blueprint
Defines a **star schema** in SQLite:
- **Dimension tables**:
  - `products`: stores product ID, name, category, `unit_cost`, `unit_price`, and `salvage_value`.
  - `stores`: stores store ID, name, city, and region (`North`, `East`, `South`).
  - `dates`: stores 24 monthly dates (`2024-01-01` to `2025-12-01`) with `month`, `quarter`, `year`, and `season`.
- **Fact table**:
  - `sales`: links `date_id`, `store_id`, and `product_id` via foreign keys and records `units_sold` and `revenue`.
- **Indexes**: `idx_sales_date`, `idx_sales_store`, `idx_sales_product`, `idx_dates_yqm`, `idx_products_cat`, `idx_stores_region` speed up `JOIN` and `GROUP BY` queries.

---

## 2. `generate_data.py` — Reproducible Data Generator
Builds `dss_inventory.db` from `schema.sql` using `RANDOM_SEED = 42`:
- `get_season(month)`: maps month numbers `1..12` to `Winter`, `Spring`, `Summer`, or `Fall`.
- `create_database(conn)`: executes `schema.sql` to create clean tables.
- `populate_products(conn)`, `populate_stores(conn)`, `populate_dates(conn)`: insert the 9 products, 6 stores (with store-size multipliers `0.75..1.40`), and 24 months.
- `seasonal_multiplier(seasonality_type, month, region)`: adjusts demand by month and region (e.g., `Winter Parka Jacket` peaks in Nov–Feb, drops in Jun–Sep, and sells more in `North` than `South`).
- `populate_sales(conn, ...)`: loops over `24 dates × 6 stores × 9 products = 1,296` combinations, applies `+5%` 2025 growth and Gaussian noise, and inserts `units_sold` and `revenue`.

---

## 3. `analysis.sql` & `run_sql.py` — SQL Business Analysis
- `analysis.sql` contains **8 SQL queries** (`Q1`–`Q8`) covering `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`, `LIMIT`, and aggregates (`SUM`, `AVG`, `COUNT`, `MIN`, `MAX`).
- `run_sql.py`:
  - `parse_sql_queries(sql_text)`: reads `analysis.sql`, separates each statement on `;`, and pairs each query with its leading `--` title and business question comment.
  - `format_table(headers, rows)`: builds aligned ASCII tables (left-aligned text, right-aligned numbers, no commas on IDs/years).
  - `run_all_queries(save_outputs=True)`: runs every query, prints formatted output, and writes `outputs/sql_analysis.txt` plus `outputs/sql_q1.csv`..`sql_q8.csv`.

---

## 4. `olap.py` — Multidimensional OLAP Operations
Implements 5 OLAP operations on the star schema:
- `olap_slice(conn)`: fixes `year = 2024` to view category totals for that year only.
- `olap_dice(conn)`: filters `region IN ('North', 'East') AND quarter IN (1, 4)` to inspect cold-weather sub-cubes.
- `olap_rollup(conn)`: runs three `GROUP BY` queries at `Month`, `Quarter`, and `Year` levels to show upward aggregation (since SQLite has no built-in `ROLLUP` keyword).
- `olap_drilldown(conn)`: starts at 2025 total for `Winter Parka Jacket` -> `Q1..Q4` -> `Q4 months (Oct..Dec)` -> `December by store`.
- `olap_pivot(conn)`: queries `product × quarter` totals and builds a cross-tabulated dictionary (`pivot_map[product][quarter]`) with Q1–Q4 columns and `Total`, saving `outputs/olap_pivot_product_quarter.csv`.

---

## 5. `decision.py` — Payoff Matrix & Decision Criteria
All core decision calculations use **plain Python lists, nested lists, and simple `for` loops**:
- `load_focus_product_data()`: reads `Winter Parka Jacket` price/cost/salvage and its 24 monthly chain-wide demand totals from SQLite.
- `compute_percentile(sorted_values, pct)`: linear-interpolation percentile helper.
- `derive_model_parameters(monthly_demands)`: computes the 25th, 50th, and 75th percentiles (`210`, `490`, `710` rounded to nearest 10) for alternatives and states, then counts how many of the 24 months fall in each interval (`8/24 = 0.3333` each).
- `calculate_payoff(Q, D, price, cost, salvage)`: computes `min(Q, D)*price - Q*cost + max(Q - D, 0)*salvage`.
- `build_payoff_matrix(...)`: nested `for` loop building the `3 × 3` list of lists.
- `solve_maximin(...)`: loops over each row to find `row_mins`, then loops to pick the highest minimum.
- `solve_maximax(...)`: loops over each row to find `row_maxs`, then loops to pick the highest maximum.
- `solve_minimax_regret(...)`: loops over columns to find `col_bests`, builds the `3 × 3` `regret_matrix` (`col_bests[col] - payoff[row][col]`), finds each row's max regret, and picks the smallest max regret.
- `solve_emv(...)`: loops over each row summing `probabilities[col] * payoff[row][col]`, and picks the highest EMV.
- `run_decision_analysis(...)`: ties everything together, prints the worked cell example, criteria comparison, dynamic explanation, and final recommendation, and saves reports/CSVs to `outputs/`.

---

## 6. `main.py` — CLI Menu & What-If Analysis
- `show_data_summary()`: queries table counts, date span, regions, categories, and overall totals.
- `run_what_if(state)`: prompts for custom `unit_price`, `unit_cost`, and `salvage_value` (or `'r'` to reset) and re-runs `run_decision_analysis(..., save_outputs=False)` in memory so saved baseline files stay intact.
- `interactive_menu()`: loops options `0`–`8`, showing active price/cost/salvage in the banner.
- `main()`: parses `--run-all` for one-command execution or launches `interactive_menu()`.
