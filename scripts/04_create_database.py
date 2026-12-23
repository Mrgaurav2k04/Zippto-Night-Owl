
import duckdb
from pathlib import Path

# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"

DB_PATH = PROCESSED_DIR / "zippto.duckdb"

con = duckdb.connect(str(DB_PATH))

print("Database connected successfully")
print("Database location:", DB_PATH)


# =====================================================
# 2. IMPORT CLEANED ORDERS
# =====================================================

con.execute("""
    CREATE OR REPLACE TABLE orders AS
    SELECT *
    FROM read_parquet(?)
""", [str(PROCESSED_DIR / "cleaned_orders.parquet")])

print("Orders table created")


# =====================================================
# 3. IMPORT DIMENSION TABLES
# =====================================================

tables = {
    "customers": "customers.csv",
    "stores": "stores.csv",
    "riders": "riders.csv",
    "experiment_assignment": "experiment_assignment.csv",
    "rider_costs": "cost_rider_by_hour.csv"
}

for table, filename in tables.items():

    con.execute(f"""
        CREATE OR REPLACE TABLE {table} AS
        SELECT *
        FROM read_csv_auto(?)
    """, [str(RAW_DIR / filename)])

    print(f"{table} table created")


# =====================================================
# 4. CREATE ANALYTICAL VIEWS
# =====================================================

con.execute("""
    CREATE OR REPLACE VIEW post_launch_orders AS
    SELECT *
    FROM orders
    WHERE since_launch = TRUE
""")

con.execute("""
    CREATE OR REPLACE VIEW night_orders AS
    SELECT *
    FROM post_launch_orders
    WHERE is_night = TRUE
""")

con.execute("""
    CREATE OR REPLACE VIEW day_orders AS
    SELECT *
    FROM post_launch_orders
    WHERE is_night = FALSE
""")

print("Analytical views created")


# =====================================================
# 5. VERIFY DATABASE TABLES
# =====================================================

print("\n" + "=" * 60)
print("DATABASE TABLES AND VIEWS")
print("=" * 60)

print(con.execute("SHOW TABLES").df().to_string(index=False))


# =====================================================
# 6. VALIDATE ROW COUNTS
# =====================================================

print("\n" + "=" * 60)
print("TABLE ROW COUNTS")
print("=" * 60)

all_tables = [
    "orders",
    "customers",
    "stores",
    "riders",
    "experiment_assignment",
    "rider_costs",
    "post_launch_orders",
    "night_orders",
    "day_orders"
]

for table in all_tables:

    count = con.execute(f"""
        SELECT COUNT(*) FROM {table}
    """).fetchone()[0]

    print(f"{table:25s}: {count:,}")


# =====================================================
# 7. VALIDATE ORDER UNIQUENESS
# =====================================================

duplicates = con.execute("""
    SELECT COUNT(*) - COUNT(DISTINCT order_id)
    FROM orders
""").fetchone()[0]

assert duplicates == 0

print("\nDuplicate order IDs:", duplicates)


# =====================================================
# 8. VALIDATE RIDER COST COVERAGE
# =====================================================

missing_costs = con.execute("""
    SELECT COUNT(*)
    FROM orders o
    LEFT JOIN rider_costs r
        ON o.hour = r.hour
    WHERE r.rider_cost_per_order IS NULL
""").fetchone()[0]

assert missing_costs == 0

print("Orders without rider cost:", missing_costs)


# =====================================================
# 9. BASIC BUSINESS ANALYSIS
# =====================================================

print("\n" + "=" * 60)
print("POST-LAUNCH CITY AND HOUR BAND SUMMARY")
print("=" * 60)

result = con.execute("""
    SELECT
        city,
        hour_band,
        COUNT(*) AS total_orders,
        ROUND(SUM(gmv), 2) AS gross_gmv,
        ROUND(SUM(refund_amount), 2) AS refunds,
        ROUND(SUM(net_gmv), 2) AS net_gmv,
        ROUND(AVG(gmv), 2) AS aov,
        ROUND(
            100.0 * AVG(CAST(on_time AS INTEGER)),
            2
        ) AS on_time_pct
    FROM post_launch_orders
    GROUP BY city, hour_band
    ORDER BY city, hour_band
""").df()

print(result.to_string(index=False))


# =====================================================
# 10. VALIDATE NIGHT STORE OPERATIONS
# =====================================================

print("\n" + "=" * 60)
print("NIGHT STORE VALIDATION")
print("=" * 60)

print(con.execute("""
    SELECT
        city,
        COUNT(*) AS night_enabled_stores
    FROM stores
    WHERE night_enabled = TRUE
    GROUP BY city
    ORDER BY city
""").df().to_string(index=False))

unexpected_night_orders = con.execute("""
    SELECT COUNT(*)
    FROM night_orders
    WHERE night_enabled = FALSE
""").fetchone()[0]

print(
    "Night orders from non-enabled stores:",
    unexpected_night_orders
)

print("\nAll database validation checks passed.")

con.close()

print("\nDATABASE CREATED SUCCESSFULLY")
