# DSS Mini-Project Report Outline: Smart Inventory Replenishment

## 1. Problem Definition & Why a DSS is Needed
- **Decision Context**: Before a selling period, a 6-store retail chain must choose an order quantity $Q$ for its flagship seasonal item (**Winter Parka Jacket**) when future demand $D$ is uncertain.
- **Core Trade-Off**:
  - **Overstocking ($Q > D$)**: Unsold units are liquidated at salvage value (`$20.00`), losing `$50.00` per leftover unit against the `$70.00` purchase cost.
  - **Understocking ($Q < D$)**: Missed customer demand causes lost margin of `$50.00` per unmet unit (`$120.00 - $70.00`).
- **Why a DSS is Needed**: Intuition or simple averages miss seasonal regimes, store-level variance, and asymmetric risk preferences. A DSS integrates a relational data warehouse (SQLite), SQL/OLAP exploration, and a multi-criteria decision model with interactive What-If sensitivity analysis.

## 2. Data Source & Assumptions
- **Synthetic Star Schema (`dss_inventory.db`)**: Generated via `generate_data.py` with fixed `RANDOM_SEED = 42`.
  - `products` (9 items in 3 categories), `stores` (6 stores in `North`, `East`, `South`), `dates` (24 months, Jan 2024–Dec 2025), `sales` (1,296 rows).
- **Realism Assumptions**:
  - Store-size multipliers (`0.75` to `1.40`) and regional winter demand adjustments (`North ×1.15`, `South ×0.80`).
  - Distinct product seasonalities (winter peaks, summer peaks, steady year-round items) plus `+5%` YoY growth in 2025 and bounded random noise.
- **Focus Product Economics**: `unit_price = $120.00`, `unit_cost = $70.00`, `salvage_value = $20.00`.

## 3. SQL Analysis & Findings (`analysis.sql` / `run_sql.py`)
- **Product Performance (Q1–Q2)**: Total chain revenue across all 9 products is `$4,749,819.00` (`68,036` units). `Winter Parka Jacket` is #1 with `11,442` units, `$1,373,040.00` revenue, and `$572,100.00` gross profit.
- **Store Performance (Q3)**: `Northgate Flagship` (Chicago) leads at `$1,100,542.00`, followed by `Midtown Plaza` (New York) at `$982,024.00`; `Metro Galleria` (Atlanta) is smallest at `$528,459.00`.
- **Quarterly Seasonality (Q4, Q8)**: Chain demand peaks in Q1 and Q4 (e.g., Dec 2025 reaches `3,952` units / `$281,317.00`), while Q3 is lowest (`7,105` units in 2024 Q3; `7,482` in 2025 Q3).
- **Focus Product Demand Range (Q6–Q7)**: Across 24 months, `Winter Parka Jacket` monthly demand ranges from `190` units (Sep 2025) to `837` units (Dec 2025), averaging `476.80` units/month (`$57,210.00`/month).

## 4. OLAP Findings (`olap.py`)
- **Slice (`year = 2024`)**: `Winter Apparel` leads 2024 revenue (`$1,028,862.00`), ahead of `Outdoor & Sports` (`$771,586.00`) and `Home & Electronics` (`$526,810.00`).
- **Dice (`region IN {'North', 'East'} AND quarter IN {Q1, Q4}`)**: Isolates cold-weather demand in northern/eastern markets, confirming `North` Q4 `Winter Apparel` (`4,430` units) is the strongest sub-cube segment.
- **Roll-up (`Month -> Quarter -> Year`)**: Shows annual growth from `33,309` units (`$2,327,258.00`) in 2024 to `34,727` units (`$2,422,561.00`) in 2025.
- **Drill-down (`2025 -> Q4 -> Dec -> Store`)**: Pinpoints December 2025 (`837` units) as the peak month for `Winter Parka Jacket`, led by `Northgate Flagship` (`206` units) and `Midtown Plaza` (`175` units).
- **Pivot (`Product × Quarter`)**: Clearly contrasts counter-seasonal items: `Winter Parka Jacket` (`4,084` in Q1, `4,052` in Q4 vs `1,206` in Q3) versus `Portable Cooling Fan` (`3,018` in Q3 vs `899` in Q1).

## 5. Decision Model (`decision.py`)
- **Data-Driven Alternatives & States**: Computed from the 24-month historical demand distribution using the 25th (`210.25 -> 210`), 50th (`485.50 -> 490`), and 75th (`707.50 -> 710`) percentiles.
- **Empirical Probabilities**: Using midpoint cutoffs (`350.0` and `600.0`), 8 months fall into each regime: `P(Low) = 8/24 = 0.3333`, `P(Med) = 8/24 = 0.3333`, `P(High) = 8/24 = 0.3333`.
- **Payoff Matrix ($)**:
  - `Low Order (Q=210)`: `[10,500.00, 10,500.00, 10,500.00]`
  - `Medium Order (Q=490)`: `[-3,500.00, 24,500.00, 24,500.00]`
  - `High Order (Q=710)`: `[-14,500.00, 13,500.00, 35,500.00]`
- **Worked Cell Example (`Q=490, D=210`)**: `min(490,210)*120 - 490*70 + max(490-210,0)*20 = 25,200 - 34,300 + 5,600 = -$3,500.00`.

## 6. Results of Each Criterion
- **Maximin**: `Low Order (Q=210)` with worst-case payoff `$10,500.00`.
- **Maximax**: `High Order (Q=710)` with best-case payoff `$35,500.00`.
- **Minimax Regret**: `Medium Order (Q=490)` with max regret `$14,000.00` (vs `$25,000.00` for Q=210 and Q=710).
- **EMV**: `Medium Order (Q=490)` with expected profit `$15,166.67` (vs `$10,500.00` for Q=210 and `$11,500.00` for Q=710).

## 7. Comparison & Discussion
- **Pessimistic vs Optimistic**: Maximin guarantees zero overstock loss by capping order size at `210`, whereas Maximax chases peak winter demand (`710`) despite a `-$14,500.00` loss risk in slow months.
- **Balance & Sensitivity**: Because unit profit (`$50.00`) equals unit overstock loss (`$50.00`), the Newsvendor critical ratio is `50%`, explaining why both **EMV** and **Minimax Regret** converge on the median (`Q=490`). Increasing price in What-If mode (e.g., `$160.00`) increases the upside relative to overstock risk and shifts EMV toward larger stock.

## 8. Final Management Recommendation
- Order **490 units (`Medium Order`)** of `Winter Parka Jacket` per selling period under baseline economics, achieving the highest EMV (`$15,166.67`) and lowest worst-case regret (`$14,000.00`). Allocate proportionally more stock to Northern and Eastern flagship stores (`Northgate Flagship`, `Midtown Plaza`).

## 9. Limitations
- Synthetic dataset with monthly (rather than daily) granularity and no explicit lead-time or multi-echelon holding costs.
- Discrete 3-state approximation (`210 / 490 / 710`) instead of a continuous demand distribution.
- Single-period Newsvendor framing assumes unsold units are salvaged immediately rather than carried into the next month.
