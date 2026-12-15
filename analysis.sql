-- ============================================================================
-- Smart Inventory Replenishment DSS - SQL Business Analysis (6 Core Queries)
-- ============================================================================

-- Q1: Product Sales, Revenue, and Profit Margin
-- Business Question: How much volume, revenue, and unit profit margin does each product generate?
SELECT
    p.product_id,
    p.name AS product_name,
    p.category,
    ROUND(p.unit_price - p.unit_cost, 2) AS unit_margin,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue,
    ROUND(AVG(s.units_sold), 1) AS avg_units_per_store_month
FROM sales s
JOIN products p ON s.product_id = p.product_id
GROUP BY p.product_id, p.name, p.category, p.unit_price, p.unit_cost
ORDER BY total_revenue DESC;

-- Q2: Top 5 Products by Revenue
-- Business Question: Which 5 products contribute the highest total revenue?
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

-- Q3: Store & Regional Performance (HAVING Clause)
-- Business Question: Which stores exceed $200,000 in 2-year revenue, and how do regions compare?
SELECT
    st.store_name,
    st.city,
    st.region,
    COUNT(s.sale_id) AS record_count,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue
FROM sales s
JOIN stores st ON s.store_id = st.store_id
GROUP BY st.store_id, st.store_name, st.city, st.region
HAVING SUM(s.revenue) > 200000
ORDER BY total_revenue DESC;

-- Q4: Sales & Revenue by Year and Quarter
-- Business Question: How do sales volume and revenue vary across quarters and years?
SELECT
    d.year,
    'Q' || d.quarter AS quarter,
    SUM(s.units_sold) AS total_units,
    ROUND(SUM(s.revenue), 2) AS total_revenue
FROM sales s
JOIN dates d ON s.date_id = d.date_id
GROUP BY d.year, d.quarter
ORDER BY d.year, d.quarter;

-- Q5: Focus Product (Winter Parka Jacket) Demand Summary
-- Business Question: Across 24 months, what are the min, average, max, and total monthly demand?
SELECT
    COUNT(*) AS total_months,
    MIN(monthly_units) AS min_monthly_demand,
    ROUND(AVG(monthly_units), 1) AS avg_monthly_demand,
    MAX(monthly_units) AS max_monthly_demand,
    SUM(monthly_units) AS total_2yr_demand
FROM (
    SELECT d.date_id, SUM(s.units_sold) AS monthly_units
    FROM sales s
    JOIN dates d ON s.date_id = d.date_id
    JOIN products p ON s.product_id = p.product_id
    WHERE p.name = 'Winter Parka Jacket'
    GROUP BY d.date_id
) AS monthly_totals;

-- Q6: Focus Product Monthly Demand History (2024-2025)
-- Business Question: How does Winter Parka Jacket demand change month by month across seasons?
SELECT
    d.date,
    'Q' || d.quarter AS quarter,
    d.season,
    SUM(s.units_sold) AS chain_units_sold,
    ROUND(SUM(s.revenue), 2) AS chain_revenue
FROM sales s
JOIN dates d ON s.date_id = d.date_id
JOIN products p ON s.product_id = p.product_id
WHERE p.name = 'Winter Parka Jacket'
GROUP BY d.date_id, d.date, d.quarter, d.season
ORDER BY d.date;
