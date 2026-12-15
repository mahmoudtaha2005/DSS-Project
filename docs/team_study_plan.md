# Smart Inventory Replenishment DSS — Team Study & Phase Plan

This plan divides the completed **Smart Inventory Replenishment DSS** into **5 self-contained phases** so each team member can study, own, and present one part of the system during your live demo.

```mermaid
flowchart LR
    P1["Phase 1: Star Schema & Data Generation"] --> P2["Phase 2: SQL Business Analysis"]
    P1 --> P3["Phase 3: OLAP Multidimensional Cube"]
    P2 --> P4["Phase 4: Decision Model & Criteria"]
    P3 --> P4
    P4 --> P5["Phase 5: CLI, What-If & Integration"]
```

---

## Team Size Mapping Guide

| Team Size | How to Split Phases |
| :--- | :--- |
| **5 Members** | 1 person per phase (`Phase 1` through `Phase 5`). |
| **4 Members** | Member A: `Phase 1`, Member B: `Phase 2`, Member C: `Phase 3`, Member D: `Phase 4 + Phase 5` (or split `Phase 4` payoff/criteria and `Phase 5` CLI/What-If between two people and combine `Phase 2 + 3`). |
| **3 Members** | Member A: `Phase 1 + Phase 2`, Member B: `Phase 3 + Phase 5`, Member C: `Phase 4`. |

---

## Phase 1: Data Warehouse Design & Synthetic Data Generation

**Owner Role:** Data Engineer  
**Goal:** Explain how the star schema models retail sales and how realistic, reproducible data is generated from a fixed seed.

### Files to Study
- [schema.sql](file:///d:/dss_project/schema.sql)
- [generate_data.py](file:///d:/dss_project/generate_data.py)
- [dss_inventory.db](file:///d:/dss_project/dss_inventory.db) (generated SQLite output)

### Key Functions & Concepts to Master
- **Star Schema ([schema.sql](file:///d:/dss_project/schema.sql))**:
  - **Dimension tables**: `products` (`product_id`, `name`, `category`, `unit_cost`, `unit_price`, `salvage_value`), `stores` (`store_id`, `store_name`, `city`, `region`), `dates` (`date_id`, `date`, `month`, `quarter`, `year`, `season`).
  - **Fact table**: `sales` (`sale_id`, `date_id`, `store_id`, `product_id`, `units_sold`, `revenue`) with foreign keys and `CHECK` constraints.
  - **6 Indexes**: `idx_sales_date`, `idx_sales_store`, `idx_sales_product`, `idx_dates_yqm`, `idx_products_cat`, `idx_stores_region`.
- **Reproducible Generator ([generate_data.py](file:///d:/dss_project/generate_data.py))**:
  - `RANDOM_SEED = 42` ensures identical data on every run.
  - [`get_season`](file:///d:/dss_project/generate_data.py#L28) maps calendar months (`1..12`) to `Winter`, `Spring`, `Summer`, `Fall`.
  - [`populate_products`](file:///d:/dss_project/generate_data.py#L45), [`populate_stores`](file:///d:/dss_project/generate_data.py#L84), [`populate_dates`](file:///d:/dss_project/generate_data.py#L116) load 9 products (3 categories), 6 stores (3 regions with store-size multipliers `0.75`–`1.40`), and 24 months (`2024-01-01` to `2025-12-01`).
  - [`seasonal_multiplier`](file:///d:/dss_project/generate_data.py#L149) models seasonal curves and regional climate effects (`North ×1.15`, `South ×0.80` for `Winter Parka Jacket`).
  - [`populate_sales`](file:///d:/dss_project/generate_data.py#L211) loops over `24 × 6 × 9 = 1,296` rows, applying `+5%` YoY growth in 2025 and bounded Gaussian noise (`gauss(1.0, 0.08)` clamped to `[0.70, 1.30]`).

### Demo Checkpoints & Q&A
- *Run command:* `py generate_data.py`
- *Key numbers:* `9` products, `6` stores, `24` months, `1,296` sales rows (`68,036` total units, `$4,749,819.00` total revenue).
- *Likely question:* **"Why use a star schema instead of one flat table?"** — Separates facts (`sales`) from descriptive attributes (`products`, `stores`, `dates`), avoids data duplication, and enables fast `JOIN`/`GROUP BY` OLAP queries.

---

## Phase 2: SQL Business Analysis & Reporting

**Owner Role:** Business Intelligence (SQL) Analyst  
**Goal:** Explain the 8 SQL queries, what business questions they answer, and how `run_sql.py` executes and formats them.

### Files to Study
- [analysis.sql](file:///d:/dss_project/analysis.sql)
- [run_sql.py](file:///d:/dss_project/run_sql.py)
- [sql_analysis.txt](file:///d:/dss_project/outputs/sql_analysis.txt) and `outputs/sql_q1.csv`–`sql_q8.csv`

### Key Functions & Queries to Master
- **8 SQL Queries ([analysis.sql](file:///d:/dss_project/analysis.sql))**:
  - `Q1`: Total units, revenue, gross profit, and avg units/store-month by product (`JOIN`, `GROUP BY`, `ORDER BY`).
  - `Q2`: Top 5 products by revenue (`LIMIT 5`).
  - `Q3`: Store & regional performance with `HAVING SUM(s.revenue) > 200000`.
  - `Q4`: Quarterly sales trend across 2024 and 2025 (`COUNT(DISTINCT d.month)`).
  - `Q5`: Unit margin, margin %, and overstock loss (`unit_cost - salvage_value`) per product.
  - `Q6`: Focus product (`Winter Parka Jacket`) chain-wide demand summary via subquery (`COUNT`, `MIN`, `AVG`, `MAX`, `SUM`).
  - `Q7`: 24-month demand history of `Winter Parka Jacket`.
  - `Q8`: Peak store-wide months (`HAVING SUM(s.units_sold) >= 2600` — 13 months match).
- **Query Runner ([run_sql.py](file:///d:/dss_project/run_sql.py))**:
  - [`parse_sql_queries`](file:///d:/dss_project/run_sql.py#L21) splits statements on `;` while attaching leading `--` comment titles/descriptions.
  - [`format_value`](file:///d:/dss_project/run_sql.py#L61) and [`format_table`](file:///d:/dss_project/run_sql.py#L76) build clean ASCII tables (keeping calendar/ID integers like `year` unformatted without commas).
  - [`run_all_queries`](file:///d:/dss_project/run_sql.py#L121) runs all 8 queries and writes `sql_analysis.txt` plus 8 CSV files.

### Demo Checkpoints & Q&A
- *Run command:* `py run_sql.py` (or Menu Option `2`)
- *Key numbers:* `Winter Parka Jacket` leads with `11,442` units (`$1,373,040.00` revenue, `$572,100.00` gross profit); monthly chain demand spans `190` to `837` units (avg `476.80`).
- *Likely question:* **"What is the difference between `WHERE` and `HAVING` in your queries?"** — `WHERE` filters individual rows before grouping (e.g., `WHERE p.name = 'Winter Parka Jacket'` in `Q6`/`Q7`), whereas `HAVING` filters aggregated groups after `GROUP BY` (e.g., `HAVING SUM(s.revenue) > 200000` in `Q3`).

---

## Phase 3: OLAP Multidimensional Analysis

**Owner Role:** OLAP / Cube Analyst  
**Goal:** Explain the 5 OLAP operations on the sales cube and how they reveal seasonal and regional patterns.

### Files to Study
- [olap.py](file:///d:/dss_project/olap.py)
- [olap_analysis.txt](file:///d:/dss_project/outputs/olap_analysis.txt)
- [olap_pivot_product_quarter.csv](file:///d:/dss_project/outputs/olap_pivot_product_quarter.csv)

### Key Functions & Operations to Master
- [`olap_slice`](file:///d:/dss_project/olap.py#L27): Fixes one dimension (`d.year = 2024`) to inspect 2024 category totals (`Winter Apparel` leads at `$1,028,862.00`).
- [`olap_dice`](file:///d:/dss_project/olap.py#L58): Filters two dimensions simultaneously (`region IN ('North', 'East') AND quarter IN (1, 4)`), isolating cold-weather markets (`North` Q4 `Winter Apparel` = `4,430` units).
- [`olap_rollup`](file:///d:/dss_project/olap.py#L93): Aggregates upward (`Month -> Quarter -> Year`) via three `GROUP BY` queries because SQLite has no built-in `ROLLUP` keyword (`2024`: `33,309` units / `$2,327,258.00`; `2025`: `34,727` units / `$2,422,561.00`).
- [`olap_drilldown`](file:///d:/dss_project/olap.py#L163): Navigates downward for `Winter Parka Jacket` (`2025` `5,807` units -> `Q1..Q4` -> `Q4` months `Oct/Nov/Dec` -> `Dec 2025` by store, topped by `Northgate Flagship` with `206` units).
- [`olap_pivot`](file:///d:/dss_project/olap.py#L243): Uses a plain Python dictionary (`pivot_map[product_name][quarter]`) to cross-tabulate `Product × Quarter` (`Winter Parka Jacket` peaks in Q1/Q4 at `4,084`/`4,052`, while `Portable Cooling Fan` peaks in Q2/Q3 at `2,545`/`3,018`).

### Demo Checkpoints & Q&A
- *Run command:* `py olap.py` (or Menu Option `3`)
- *Likely question:* **"Why didn't you use SQL `ROLLUP` or `pandas.pivot_table`?"** — SQLite does not support `GROUP BY ROLLUP(...)`, so running explicit `GROUP BY` levels is standard SQLite practice; building the pivot with a plain Python dictionary keeps the project 100% dependency-free (standard library only).

---

## Phase 4: Decision Model, Payoff Matrix & Criteria

**Owner Role:** Decision Scientist  
**Goal:** Explain every line of the Newsvendor payoff formula, percentile/probability derivation from the DB, and all 4 decision criteria implemented with plain lists and loops.

### Files to Study
- [decision.py](file:///d:/dss_project/decision.py)
- [decision_analysis.txt](file:///d:/dss_project/outputs/decision_analysis.txt)
- [final_recommendation.txt](file:///d:/dss_project/outputs/final_recommendation.txt)
- [payoff_matrix.csv](file:///d:/dss_project/outputs/payoff_matrix.csv) & [regret_matrix.csv](file:///d:/dss_project/outputs/regret_matrix.csv)

### Key Functions & Logic to Master
- **Data-Driven Setup**:
  - [`load_focus_product_data`](file:///d:/dss_project/decision.py#L25): Queries DB for `Winter Parka Jacket` (`price=$120`, `cost=$70`, `salvage=$20`) and its 24 monthly demand totals.
  - [`compute_percentile`](file:///d:/dss_project/decision.py#L79) & [`derive_model_parameters`](file:///d:/dss_project/decision.py#L104): Computes 25th, 50th, 75th percentiles (`210.25 -> 210`, `485.50 -> 490`, `707.50 -> 710`) for both alternatives `Q` and demand states `D`. Counts historical months below midpoint cutoffs (`350.0` and `600.0`) -> `8/24 = 0.3333` each (`sum = 1.0000`).
- **Payoff Matrix**:
  - [`calculate_payoff`](file:///d:/dss_project/decision.py#L160): $\min(Q, D)\cdot 120 - Q\cdot 70 + \max(Q-D, 0)\cdot 20$.
  - [`build_payoff_matrix`](file:///d:/dss_project/decision.py#L182): Nested `for` loops building the `3×3` nested list.
  - Worked example: `(Q=490, D=210)` -> `210*120 - 490*70 + 280*20 = 25,200 - 34,300 + 5,600 = -$3,500.00`.
- **Four Decision Criteria (Plain Lists & Loops)**:
  - [`solve_maximin`](file:///d:/dss_project/decision.py#L203): Row minimums `[10,500, -3,500, -14,500]` -> picks `Q=210` (`$10,500.00`).
  - [`solve_maximax`](file:///d:/dss_project/decision.py#L239): Row maximums `[10,500, 24,500, 35,500]` -> picks `Q=710` (`$35,500.00`).
  - [`solve_minimax_regret`](file:///d:/dss_project/decision.py#L273): Column bests `[10,500, 24,500, 35,500]` -> builds `3×3` `regret_matrix` -> row max regrets `[25,000, 14,000, 25,000]` -> picks `Q=490` (`$14,000.00` max regret).
  - [`solve_emv`](file:///d:/dss_project/decision.py#L334): Probability-weighted sums `[10,500.00, 15,166.67, 11,500.00]` -> picks `Q=490` (`$15,166.67`).
- **Interpretation & Recommendation**:
  - [`build_tradeoff_explanation`](file:///d:/dss_project/decision.py#L368) & [`build_final_recommendation`](file:///d:/dss_project/decision.py#L417): Recommends **490 units (`Medium Order`)**, noting the `50.00%` critical ratio (`$50` margin vs `$50` overstock loss) and consensus between EMV and Minimax Regret.

### Demo Checkpoints & Q&A
- *Run command:* `py decision.py` (or Menu Options `4`, `5`, `6`)
- *Likely question:* **"Why do Maximin and Maximax disagree with EMV?"** — Maximin is purely pessimistic (assumes worst case `D=210` and avoids all leftover stock), Maximax is purely optimistic (assumes best case `D=710`), whereas EMV weights all three demand regimes by their historical probabilities (`1/3` each), and Minimax Regret balances stockout vs. overstock opportunity loss.

---

## Phase 5: CLI Integration, What-If Analysis & Presentation Lead

**Owner Role:** System Integrator / Product Lead  
**Goal:** Own the end-to-end user experience in `main.py`, interactive What-If sensitivity analysis, documentation, and live demo flow.

### Files to Study
- [main.py](file:///d:/dss_project/main.py)
- [README.md](file:///d:/dss_project/README.md)
- [report_outline.md](file:///d:/dss_project/docs/report_outline.md)
- [presentation_outline.md](file:///d:/dss_project/docs/presentation_outline.md)
- [code_explanation.md](file:///d:/dss_project/docs/code_explanation.md)

### Key Functions & Features to Master
- [`show_data_summary`](file:///d:/dss_project/main.py#L42): Displays DB coverage (`2024-01-01` to `2025-12-01`), regions, categories, total volume/revenue, and row counts.
- [`run_what_if`](file:///d:/dss_project/main.py#L107) & [`prompt_float`](file:///d:/dss_project/main.py#L91): Lets the user override `unit_price`, `unit_cost`, and `salvage_value` in memory (without overwriting `outputs/`), or reset (`r`) to DB defaults.
- [`interactive_menu`](file:///d:/dss_project/main.py#L176): Menu loop (`0`–`8`) displaying active parameters (`[DB Defaults]` vs `[WHAT-IF ACTIVE]`).
- [`run_all_pipeline`](file:///d:/dss_project/main.py#L163) & [`main`](file:///d:/dss_project/main.py#L260): Supports `--run-all` for one-command execution.

### Demo Checkpoints & Q&A
- *Run command:* `py main.py` (interactive) or `py main.py --run-all` (batch)
- *Live What-If test:* Select Option `7`, change Selling Price from `$120` to `$160` (keep Cost `$70`, Salvage `$20`) -> observe how higher profit margin raises EMV for larger stock (`Q=490` EMV jumps to `$31,033.33`, `Q=710` EMV jumps to `$30,300.00`, etc.) and discuss critical-ratio sensitivity; then press `7` -> `r` to reset.
- *Likely question:* **"Does What-If analysis permanently modify the database?"** — No; `what_if_state` is held in memory and passed to `run_decision_analysis(..., save_outputs=False)` so `dss_inventory.db` and the baseline `outputs/` files stay intact.

---

## Verification Checklist Before Your Demo

Run these two commands from `d:\dss_project` to verify a clean state before presenting:

```powershell
py generate_data.py
py main.py --run-all
```
