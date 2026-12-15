# Presentation Outline & Live Demo Script (9 Slides)

## Slide-by-Slide Outline

### Slide 1: Title & Project Overview
- **Title**: Smart Inventory Replenishment Decision Support System (DSS)
- **Focus**: Determining optimal seasonal order quantities under uncertain demand.
- **Tech Stack**: Python 3 (standard library) + SQLite star-schema warehouse.

### Slide 2: Business Problem & Trade-Off
- Retail chain ordering **Winter Parka Jacket** (`Price = $120`, `Cost = $70`, `Salvage = $20`).
- **Overstock risk**: Every unsold unit loses `$50` (`$70 - $20`).
- **Understock risk**: Every missed sale forfeits `$50` margin (`$120 - $70`).
- Goal: Balance stockout vs. overstock using historical data and formal decision criteria.

### Slide 3: Star Schema & Dataset Design (`schema.sql`, `generate_data.py`)
- **Fact Table**: `sales` (`1,296` rows).
- **Dimension Tables**: `products` (`9`), `stores` (`6` across `3` regions), `dates` (`24` months, 2024–2025).
- Fixed seed (`RANDOM_SEED = 42`), store-size multipliers (`0.75–1.40`), regional climate effects, and seasonal curves.

### Slide 4: SQL Business Analysis (`analysis.sql`)
- 8 queries using `JOIN`, `GROUP BY`, `HAVING`, `ORDER BY`, `SUM`, `AVG`, `MIN`, `MAX`, `COUNT`.
- Key insight: `Winter Parka Jacket` is #1 in revenue (`$1,373,040.00`, `11,442` units); monthly chain demand spans `190` to `837` units (avg `476.80`).

### Slide 5: OLAP Multidimensional Analysis (`olap.py`)
- **Slice** (`year = 2024`), **Dice** (`North/East` × `Q1/Q4`), **Roll-up** (`Month → Quarter → Year`), **Drill-down** (`2025 → Q4 → Dec → Store`), **Pivot** (`Product × Quarter`).
- Pivot immediately reveals opposing seasonalities: Winter Parka peaks in Q1/Q4 (`4,084` / `4,052`), while Cooling Fan peaks in Q2/Q3 (`2,545` / `3,018`).

### Slide 6: Decision Model Formulation (`decision.py`)
- Alternatives & States derived from DB percentiles (25th / 50th / 75th rounded to nearest 10): **Low = 210**, **Medium = 490**, **High = 710**.
- Historical probabilities from 24-month frequencies: **33.33% each** (`8/24`).
- Payoff formula + worked example for `(Q=490, D=210)` = `-$3,500.00`.

### Slide 7: Decision Criteria Results (Plain Lists & Loops)
- **Maximin**: `210` units (`$10,500.00` guaranteed floor).
- **Maximax**: `710` units (`$35,500.00` upside).
- **Minimax Regret**: `490` units (`$14,000.00` max regret vs `$25,000.00` for extremes).
- **EMV**: `490` units (`$15,166.67` expected profit).

### Slide 8: What-If Sensitivity & Management Recommendation
- Recommendation: Order **490 units (`Medium Order`)** — consensus winner of both EMV and Minimax Regret.
- Interactive What-If demo shows how raising selling price or salvage shifts optimal order upward toward `710`.

### Slide 9: Limitations & Future Work
- Monthly granularity, discrete 3-state demand model, single-period salvage assumption.
- Future extensions: store-level allocation, multi-period carry-over, continuous Newsvendor demand fit.

---

## Live Demo Script (Step-by-Step)

1. **Setup Verification (Terminal)**:
   ```bash
   py generate_data.py
   ```
   Point out: 9 products, 6 stores, 24 months, 1,296 sales rows created deterministically.

2. **Launch Interactive DSS Menu**:
   ```bash
   py main.py
   ```
   Run the menu options in this order:
   - **Option `1` (Data Summary)**: Show 24-month coverage, `$4,749,819.00` total revenue, and star-schema row counts.
   - **Option `2` (SQL Analysis)**: Scroll briefly to Q1 (product totals), Q6 (focus product min/avg/max), and Q7 (24-month demand history).
   - **Option `3` (OLAP Operations)**: Highlight Drill-down (Step D: December 2025 by store) and the Product × Quarter Pivot table.
   - **Option `4` (Payoff Matrix)**: Explain the 3×3 payoff table and walk through the worked cell calculation (`Q=490, D=210 -> -$3,500.00`).
   - **Option `5` (Decision Criteria)**: Show intermediate steps (row mins, row maxs, full regret matrix with `0.00` diagonal, EMV weighted sum) and the comparison table.
   - **Option `6` (Final Recommendation)**: Present the `490`-unit recommendation and critical ratio (`50.00%`).
   - **Option `7` (What-If Analysis)**: Enter a higher selling price (e.g., `160`, press Enter to keep cost `70` and salvage `20`) to show how EMV responds live, then run Option `7` -> `r` to reset.
   - **Option `0` (Exit)**: Clean exit.
