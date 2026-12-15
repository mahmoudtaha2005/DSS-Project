-- ============================================================================
-- Smart Inventory Replenishment DSS - Star Schema Database Definition
-- ============================================================================
-- Fact table:   sales
-- Dimension tables: products, stores, dates
-- ============================================================================

PRAGMA foreign_keys = ON;

DROP TABLE IF EXISTS sales;
DROP TABLE IF EXISTS products;
DROP TABLE IF EXISTS stores;
DROP TABLE IF EXISTS dates;

-- Product dimension table
CREATE TABLE products (
    product_id    INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    category      TEXT NOT NULL,
    unit_cost     REAL NOT NULL CHECK (unit_cost > 0),
    unit_price    REAL NOT NULL CHECK (unit_price > 0),
    salvage_value REAL NOT NULL CHECK (salvage_value >= 0)
);

-- Store dimension table
CREATE TABLE stores (
    store_id   INTEGER PRIMARY KEY,
    store_name TEXT NOT NULL,
    city       TEXT NOT NULL,
    region     TEXT NOT NULL
);

-- Date dimension table (monthly granularity across 24 months: 2024-2025)
CREATE TABLE dates (
    date_id INTEGER PRIMARY KEY,
    date    TEXT NOT NULL UNIQUE,   -- ISO format YYYY-MM-DD
    month   INTEGER NOT NULL CHECK (month BETWEEN 1 AND 12),
    quarter INTEGER NOT NULL CHECK (quarter BETWEEN 1 AND 4),
    year    INTEGER NOT NULL,
    season  TEXT NOT NULL           -- Winter, Spring, Summer, Fall
);

-- Sales fact table
CREATE TABLE sales (
    sale_id    INTEGER PRIMARY KEY,
    date_id    INTEGER NOT NULL,
    store_id   INTEGER NOT NULL,
    product_id INTEGER NOT NULL,
    units_sold INTEGER NOT NULL CHECK (units_sold >= 0),
    revenue    REAL NOT NULL CHECK (revenue >= 0),
    FOREIGN KEY (date_id)    REFERENCES dates(date_id),
    FOREIGN KEY (store_id)   REFERENCES stores(store_id),
    FOREIGN KEY (product_id) REFERENCES products(product_id)
);

-- Indexes to speed up analytical joins, filtering, and OLAP aggregations
CREATE INDEX idx_sales_date    ON sales(date_id);
CREATE INDEX idx_sales_store   ON sales(store_id);
CREATE INDEX idx_sales_product ON sales(product_id);
CREATE INDEX idx_dates_yqm     ON dates(year, quarter, month);
CREATE INDEX idx_products_cat  ON products(category);
CREATE INDEX idx_stores_region ON stores(region);
