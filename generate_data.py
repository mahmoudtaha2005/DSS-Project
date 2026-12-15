"""
generate_data.py
----------------
Creates the SQLite database (dss_inventory.db) from schema.sql and populates it
with realistic synthetic retail sales data across 24 months (2024-2025),
6 stores in 3 regions, and 9 products in 3 categories.

Uses a fixed random seed so every run produces the exact same database.
Standard library only (sqlite3, random, pathlib).
"""

import random
import sqlite3
from pathlib import Path

# Fixed random seed for full reproducibility
RANDOM_SEED = 42

# File paths relative to this script's folder
BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
DB_PATH = BASE_DIR / "dss_inventory.db"

# Focus product used later in decision.py
FOCUS_PRODUCT_NAME = "Winter Parka Jacket"


def get_season(month: int) -> str:
    """Map calendar month (1..12) to meteorological retail season."""
    if month in (12, 1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Spring"
    if month in (6, 7, 8):
        return "Summer"
    return "Fall"


def create_database(conn: sqlite3.Connection) -> None:
    """Execute schema.sql to drop/recreate all tables and indexes."""
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn.executescript(schema_sql)


def populate_products(conn: sqlite3.Connection) -> list[dict]:
    """Insert 9 products across 3 categories and return product metadata."""
    products = [
        # (product_id, name, category, unit_cost, unit_price, salvage_value, seasonality_type, base_monthly_store_units)
        (1, "Winter Parka Jacket", "Winter Apparel", 70.00, 120.00, 20.00, "winter_focus", 70.0),
        (2, "Thermal Fleece Hoodie", "Winter Apparel", 28.00, 58.00, 12.00, "winter", 55.0),
        (3, "Wool Knit Scarf", "Winter Apparel", 12.00, 28.00, 5.00, "winter", 65.0),
        (4, "Insulated Hiking Boots", "Outdoor & Sports", 55.00, 110.00, 25.00, "fall_winter", 35.0),
        (5, "Trail Running Shoes", "Outdoor & Sports", 45.00, 95.00, 22.00, "spring_summer", 45.0),
        (6, "Camping Hydration Pack", "Outdoor & Sports", 22.00, 48.00, 10.00, "summer", 40.0),
        (7, "Smart Space Heater", "Home & Electronics", 40.00, 85.00, 18.00, "winter", 38.0),
        (8, "Portable Cooling Fan", "Home & Electronics", 20.00, 45.00, 9.00, "summer", 50.0),
        (9, "LED Desk Lamp", "Home & Electronics", 15.00, 35.00, 8.00, "steady", 48.0),
    ]

    conn.executemany(
        """
        INSERT INTO products (product_id, name, category, unit_cost, unit_price, salvage_value)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        [(p[0], p[1], p[2], p[3], p[4], p[5]) for p in products],
    )

    # Return full product dicts so sales generator knows seasonality & base volume
    return [
        {
            "product_id": p[0],
            "name": p[1],
            "category": p[2],
            "unit_cost": p[3],
            "unit_price": p[4],
            "salvage_value": p[5],
            "seasonality_type": p[6],
            "base_units": p[7],
        }
        for p in products
    ]


def populate_stores(conn: sqlite3.Connection) -> list[dict]:
    """Insert 6 stores across 3 regions with realistic store-size multipliers."""
    stores = [
        # (store_id, store_name, city, region, size_multiplier)
        (1, "Northgate Flagship", "Chicago", "North", 1.40),
        (2, "Lakeside Mall", "Minneapolis", "North", 1.05),
        (3, "Midtown Plaza", "New York", "East", 1.30),
        (4, "Harbor View", "Boston", "East", 0.85),
        (5, "Sunbelt Center", "Austin", "South", 0.95),
        (6, "Metro Galleria", "Atlanta", "South", 0.75),
    ]

    conn.executemany(
        """
        INSERT INTO stores (store_id, store_name, city, region)
        VALUES (?, ?, ?, ?)
        """,
        [(s[0], s[1], s[2], s[3]) for s in stores],
    )

    return [
        {
            "store_id": s[0],
            "store_name": s[1],
            "city": s[2],
            "region": s[3],
            "size_multiplier": s[4],
        }
        for s in stores
    ]


def populate_dates(conn: sqlite3.Connection) -> list[dict]:
    """Insert 24 monthly date rows covering Jan 2024 through Dec 2025."""
    dates = []
    date_id = 1
    for year in (2024, 2025):
        for month in range(1, 13):
            quarter = (month - 1) // 3 + 1
            season = get_season(month)
            iso_date = f"{year}-{month:02d}-01"
            dates.append((date_id, iso_date, month, quarter, year, season))
            date_id += 1

    conn.executemany(
        """
        INSERT INTO dates (date_id, date, month, quarter, year, season)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        dates,
    )

    return [
        {
            "date_id": d[0],
            "date": d[1],
            "month": d[2],
            "quarter": d[3],
            "year": d[4],
            "season": d[5],
        }
        for d in dates
    ]


def seasonal_multiplier(seasonality_type: str, month: int, region: str) -> float:
    """
    Return a demand multiplier based on product seasonality, calendar month,
    and mild regional climate effects.
    """
    if seasonality_type == "winter_focus":
        # Distinct 3-regime seasonal pattern for the focus product:
        # High demand in Nov-Feb, Medium in Mar-May & Oct, Low in Jun-Sep
        if month in (12, 1):
            factor = 1.80
        elif month in (11, 2):
            factor = 1.60
        elif month in (3, 10):
            factor = 1.12
        elif month in (4, 5):
            factor = 0.95
        else:  # Jun, Jul, Aug, Sep (off-season clearance/early look)
            factor = 0.44

        # Northern and Eastern stores sell more heavy winter parkas than Southern stores
        if region == "North":
            factor *= 1.15
        elif region == "South":
            factor *= 0.80
        return factor

    if seasonality_type == "winter":
        table = {
            1: 1.65, 2: 1.45, 3: 1.00, 4: 0.70, 5: 0.45, 6: 0.30,
            7: 0.28, 8: 0.35, 9: 0.65, 10: 1.10, 11: 1.50, 12: 1.85,
        }
        return table[month]

    if seasonality_type == "fall_winter":
        table = {
            1: 1.30, 2: 1.15, 3: 0.95, 4: 0.80, 5: 0.65, 6: 0.55,
            7: 0.55, 8: 0.70, 9: 1.15, 10: 1.40, 11: 1.50, 12: 1.45,
        }
        return table[month]

    if seasonality_type == "spring_summer":
        table = {
            1: 0.55, 2: 0.65, 3: 1.05, 4: 1.30, 5: 1.50, 6: 1.55,
            7: 1.45, 8: 1.35, 9: 1.10, 10: 0.85, 11: 0.65, 12: 0.60,
        }
        return table[month]

    if seasonality_type == "summer":
        table = {
            1: 0.35, 2: 0.40, 3: 0.65, 4: 0.95, 5: 1.35, 6: 1.70,
            7: 1.85, 8: 1.65, 9: 1.10, 10: 0.65, 11: 0.40, 12: 0.35,
        }
        return table[month]

    # "steady" (e.g., LED Desk Lamp with slight back-to-school & Q4 bump)
    table = {
        1: 0.95, 2: 0.90, 3: 0.95, 4: 0.92, 5: 0.90, 6: 0.88,
        7: 0.95, 8: 1.15, 9: 1.20, 10: 1.05, 11: 1.15, 12: 1.25,
    }
    return table[month]


def populate_sales(
    conn: sqlite3.Connection,
    products: list[dict],
    stores: list[dict],
    dates: list[dict],
    rng: random.Random,
) -> int:
    """Generate synthetic monthly sales rows for every date x store x product."""
    sales_rows = []
    sale_id = 1

    for d in dates:
        # Mild year-over-year retail growth (+5% in 2025 vs 2024)
        year_growth = 1.00 if d["year"] == 2024 else 1.05

        for s in stores:
            for p in products:
                season_mult = seasonal_multiplier(
                    p["seasonality_type"], d["month"], s["region"]
                )
                # Random multiplicative noise (~ +/- 12%)
                noise = rng.gauss(1.0, 0.08)
                noise = max(0.70, min(1.30, noise))

                expected_units = (
                    p["base_units"]
                    * s["size_multiplier"]
                    * season_mult
                    * year_growth
                    * noise
                )
                units_sold = max(1, int(round(expected_units)))
                revenue = round(units_sold * p["unit_price"], 2)

                sales_rows.append(
                    (sale_id, d["date_id"], s["store_id"], p["product_id"], units_sold, revenue)
                )
                sale_id += 1

    conn.executemany(
        """
        INSERT INTO sales (sale_id, date_id, store_id, product_id, units_sold, revenue)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        sales_rows,
    )
    return len(sales_rows)


def main() -> None:
    """Build and populate the SQLite database from scratch."""
    rng = random.Random(RANDOM_SEED)

    if DB_PATH.exists():
        DB_PATH.unlink()

    conn = sqlite3.connect(DB_PATH)
    try:
        create_database(conn)
        products = populate_products(conn)
        stores = populate_stores(conn)
        dates = populate_dates(conn)
        total_sales = populate_sales(conn, products, stores, dates, rng)
        conn.commit()
    finally:
        conn.close()

    print(f"Database created successfully: {DB_PATH}")
    print(
        f"Inserted: {len(products)} products, {len(stores)} stores, "
        f"{len(dates)} monthly dates, {total_sales} sales records."
    )


if __name__ == "__main__":
    main()
