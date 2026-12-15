# Smart Inventory Replenishment DSS — Light 3-Person Study Plan

Designed for a **3-member team** preparing a **5–7 minute live demo** using the streamlined codebase. Each member only needs to study the core logic and demo outputs for their part.

```mermaid
flowchart LR
    M1["Member 1: Data & SQL"] --> M2["Member 2: OLAP Insights"]
    M1 --> M3["Member 3: Decision Model & What-If"]
    M2 --> M3
```

---

## Quick Role Split (3 Members)

| Member | Focus Area | Demo Buttons | Main Files |
| :--- | :--- | :--- | :--- |
| **Member 1** | Star Schema, Data & SQL | `py generate_data.py`, Options `1` & `2` | [schema.sql](file:///d:/dss_project/schema.sql), [generate_data.py](file:///d:/dss_project/generate_data.py), [analysis.sql](file:///d:/dss_project/analysis.sql) |
| **Member 2** | OLAP Multidimensional Analysis | Option `3` | [olap.py](file:///d:/dss_project/olap.py) |
| **Member 3** | Payoff Matrix, 4 Criteria & What-If | Options `4`, `5`, `6`, `7`, `0` | [decision.py](file:///d:/dss_project/decision.py), [main.py](file:///d:/dss_project/main.py) |

---

## Member 1: Data & SQL (Database + 6 Queries)

**What to explain in 90 seconds:**
1. **Star Schema ([schema.sql](file:///d:/dss_project/schema.sql))**:
   - **1 Fact table**: `sales` (`units_sold`, `revenue`) linked by foreign keys.
   - **3 Dimension tables**: `products` (9 items in 3 categories), `stores` (6 stores in `North`, `East`, `South`), `dates` (24 months: Jan 2024 – Dec 2025).
2. **Data Generation ([generate_data.py](file:///d:/dss_project/generate_data.py))**:
   - Fixed `RANDOM_SEED = 42` so the database is 100% reproducible (`1,296` rows = `24 × 6 × 9`).
   - Realistic differences: larger flagship stores (`1.40×`) vs smaller stores (`0.75×`), plus strong winter seasonality for our focus product **`Winter Parka Jacket`**.
3. **6 Core SQL Queries ([analysis.sql](file:///d:/dss_project/analysis.sql))**:
   - `Q1` / `Q2`: `Winter Parka Jacket` is #1 in revenue (`$1,373,040.00`, `11,442` units, `$50.00` unit margin).
   - `Q3`: Store totals using `GROUP BY` + `HAVING SUM(s.revenue) > 200000`.
   - `Q4`: Quarterly sales across 2024 and 2025.
   - `Q5` / `Q6`: Focus product monthly demand across 24 months ranges from **`190`** (min) to **`837`** (max), averaging **`476.80`** units/month.

**1-line Q&A prep:**
- *Why Star Schema?* Separates transactions (`sales`) from attributes (`products`, `stores`, `dates`) for fast `JOIN` and `GROUP BY` analytics.
- *`WHERE` vs `HAVING`?* `WHERE` filters raw rows before grouping; `HAVING` filters grouped totals after `GROUP BY`.

---

## Member 2: OLAP Multidimensional Analysis (4 Operations)

**What to explain in 90 seconds** *(from [olap.py](file:///d:/dss_project/olap.py))*:
1. **Slice** ([`olap_slice`](file:///d:/dss_project/olap.py#L29)): Fixes one dimension (`year = 2024`) — shows `Winter Apparel` led 2024 at `$1,028,862.00`.
2. **Dice** ([`olap_dice`](file:///d:/dss_project/olap.py#L50)): Filters two dimensions (`North`/`East` regions AND `Q1`/`Q4`) to isolate cold-weather demand.
3. **Roll-up** ([`olap_rollup`](file:///d:/dss_project/olap.py#L74)): Zooms **out** (`Month -> Quarter -> Year`) via `GROUP BY` levels: total sales grew from `33,309` units (2024) to `34,727` units (2025).
4. **Pivot** ([`olap_pivot`](file:///d:/dss_project/olap.py#L119)): `Product × Quarter` table — proves opposite seasonalities side by side:
   - `Winter Parka Jacket`: peaks in `Q1` (`4,084`) & `Q4` (`4,052`), drops in `Q3` (`1,206`).
   - `Portable Cooling Fan`: peaks in `Q2` (`2,545`) & `Q3` (`3,018`), drops in `Q1` (`899`).

**1-line Q&A prep:**
- *Why separate `GROUP BY` queries for Roll-up?* SQLite does not have a built-in `ROLLUP` keyword, so we aggregate at each hierarchy level explicitly.

---

## Member 3: Decision Model, Criteria & What-If Demo

**What to explain in 2 minutes** *(from [decision.py](file:///d:/dss_project/decision.py) and [main.py](file:///d:/dss_project/main.py))*:
1. **Inputs Derived from the Database** *(plain lists & loops, no numpy)*:
   - **3 Alternatives & 3 Demand States** = 25th, 50th, 75th percentiles of 24-month `Winter Parka Jacket` demand:
     - **Low = `210`** | **Medium = `490`** | **High = `710`** units
   - **Probabilities**: `8/24 = 33.3%` for each state (sum = `100%`).
2. **Payoff Formula** ([`calculate_payoff`](file:///d:/dss_project/decision.py#L97)):
   $$\text{Payoff}(Q, D) = \min(Q, D) \times 120 - Q \times 70 + \max(Q - D, 0) \times 20$$
   - Example `(Q=490, D=210)`: sell `210` (`$25,200`), pay for `490` (`-$34,300`), salvage `280` (`+$5,600`) = **`-$3,500.00`**.
3. **4 Decision Criteria**:
   - **Maximin** ([`solve_maximin`](file:///d:/dss_project/decision.py#L117)): Picks **`210`** (`$10,500.00` worst-case floor).
   - **Maximax** ([`solve_maximax`](file:///d:/dss_project/decision.py#L135)): Picks **`710`** (`$35,500.00` best-case upside).
   - **Minimax Regret** ([`solve_minimax_regret`](file:///d:/dss_project/decision.py#L153)): Picks **`490`** (`$14,000.00` max regret vs `$25,000.00` for extremes).
   - **EMV** ([`solve_emv`](file:///d:/dss_project/decision.py#L193)): Picks **`490`** (`$15,166.67` expected profit).
4. **Final Recommendation & What-If**:
   - **Recommend ordering `490` units (`Medium Order`)** — winner under both EMV and Minimax Regret.
   - **Live What-If (Option `7`, [`run_what_if`](file:///d:/dss_project/main.py#L52))**: Change Selling Price from `$120` to `$160` (press Enter to keep Cost `$70` and Salvage `$20`) -> `490` EMV rises to `$31,033.33` while `710` EMV jumps to `$30,300.00`; type `r` to reset defaults.

---

## 5-Minute Live Demo Flow

1. **Member 1** runs `py generate_data.py` -> runs `py main.py` -> picks **`1`** (Data Summary) and **`2`** (SQL highlights).
2. **Member 2** picks **`3`** (OLAP) -> points to Roll-up (`Month -> Quarter -> Year`) and Pivot (`Product × Quarter`).
3. **Member 3** picks **`4`** (Payoff Matrix + worked example) -> **`5`** (4 Criteria) -> **`6`** (Recommendation: `490` units) -> **`7`** (What-If price `$160`, then reset `r`) -> **`0`** (Exit).
