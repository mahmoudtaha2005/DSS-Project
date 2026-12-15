-- ============================================================================
-- Smart Inventory Replenishment DSS - SQL Business Analysis Queries
-- ============================================================================
-- Each query below is separated by a semicolon (;) and begins with comments
-- explaining the business question it answers.
-- ============================================================================

-- Q1: Total Sales, Revenue, and Estimated Gross Profit by Product
-- Business Question: How much volume, revenue, and gross profit does each
-- product generate across the entire 24-month period?
SELECT
    p.product_id,
    p.name AS product_name,
    p.category,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue,
    ROUND(SUM(s.units_sold * (p.unit_price - p.unit_cost)), 2) AS gross_profit,
    ROUND(AVG(s.units_sold), 1) AS avg_units_per_store_month
FROM sales s
JOIN products p ON s.product_id = p.product_id
GROUP BY p.product_id, p.name, p.category
ORDER BY total_revenue DESC;

-- Q2: Top 5 Revenue-Generating Products
-- Business Question: Which 5 products contribute the most revenue to the chain?
SELECT
    p.name AS product_name,
    p.category,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue
FROM sales s
JOIN products p ON s.product_id = p.product_id
GROUP BY p.product_id, p.name, p.category
ORDER BY total_revenue DESC
LIMIT 5;

-- Q3: Store and Regional Sales Performance (with HAVING filter)
-- Business Question: How do stores compare in sales volume and revenue,
-- and which stores exceed $200,000 in total 2-year sales?
SELECT
    st.store_id,
    st.store_name,
    st.city,
    st.region,
    COUNT(s.sale_id) AS record_count,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue,
    ROUND(AVG(s.revenue), 2) AS avg_monthly_product_rev
FROM sales s
JOIN stores st ON s.store_id = st.store_id
GROUP BY st.store_id, st.store_name, st.city, st.region
HAVING SUM(s.revenue) > 200000
ORDER BY total_revenue DESC;

-- Q4: Sales and Revenue by Year and Quarter
-- Business Question: How do total chain sales vary across quarters and years,
-- revealing seasonal peaks and year-over-year growth?
SELECT
    d.year,
    'Q' || d.quarter AS quarter,
    COUNT(DISTINCT d.month) AS months_count,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue,
    ROUND(AVG(s.units_sold), 1) AS avg_units_per_record
FROM sales s
JOIN dates d ON s.date_id = d.date_id
GROUP BY d.year, d.quarter
ORDER BY d.year, d.quarter;

-- Q5: Product Unit Margin and Overstock Risk Profile
-- Business Question: What is each product's profit per unit sold versus its
-- loss per unsold unit (unit_cost - salvage_value)?
SELECT
    product_id,
    name AS product_name,
    category,
    ROUND(unit_cost, 2) AS unit_cost,
    ROUND(unit_price, 2) AS unit_price,
    ROUND(salvage_value, 2) AS salvage_value,
    ROUND(unit_price - unit_cost, 2) AS unit_margin,
    ROUND(((unit_price - unit_cost) / unit_price) * 100.0, 1) AS margin_pct,
    ROUND(unit_cost - salvage_value, 2) AS overstock_loss_per_unit
FROM products
ORDER BY unit_margin DESC;

-- Q6: Focus Product (Winter Parka Jacket) Chain-Wide Monthly Demand Summary
-- Business Question: Across the 24 historical months, what are the minimum,
-- average, maximum, and total monthly chain-wide demand for the focus product?
SELECT
    COUNT(*) AS total_months,
    MIN(monthly_units) AS min_monthly_demand,
    ROUND(AVG(monthly_units), 1) AS avg_monthly_demand,
    MAX(monthly_units) AS max_monthly_demand,
    SUM(monthly_units) AS total_2yr_demand,
    ROUND(AVG(monthly_revenue), 2) AS avg_monthly_revenue
FROM (
    SELECT
        d.date_id,
        SUM(s.units_sold) AS monthly_units,
        SUM(s.revenue) AS monthly_revenue
    FROM sales s
    JOIN dates d ON s.date_id = d.date_id
    JOIN products p ON s.product_id = p.product_id
    WHERE p.name = 'Winter Parka Jacket'
    GROUP BY d.date_id
) AS monthly_totals;

-- Q7: Focus Product Monthly Demand History (2024-2025)
-- Business Question: What does the month-by-month chain-wide demand history
-- look like for Winter Parka Jacket across seasons?
SELECT
    d.date,
    d.year,
    'Q' || d.quarter AS quarter,
    d.season,
    SUM(s.units_sold) AS chain_units_sold,
    ROUND(AVG(s.units_sold), 1) AS avg_units_per_store,
    ROUND(SUM(s.revenue), 2) AS chain_revenue
FROM sales s
JOIN dates d ON s.date_id = d.date_id
JOIN products p ON s.product_id = p.product_id
WHERE p.name = 'Winter Parka Jacket'
GROUP BY d.date_id, d.date, d.year, d.quarter, d.season
ORDER BY d.date;

-- Q8: Peak Store-Wide Months (HAVING Clause Filter)
-- Business Question: Which calendar months had total chain-wide unit sales
-- across all products of at least 2,600 units?
SELECT
    d.date,
    d.season,
    'Q' || d.quarter AS quarter,
    SUM(s.units_sold) AS total_chain_units,
    ROUND(SUM(s.revenue), 2) AS total_chain_revenue
FROM sales s
JOIN dates d ON s.date_id = d.date_id
GROUP BY d.date_id, d.date, d.season, d.quarter
HAVING SUM(s.units_sold) >= 2600
ORDER BY total_chain_units DESC;
