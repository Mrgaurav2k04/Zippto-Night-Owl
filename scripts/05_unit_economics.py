
import duckdb
import pandas as pd
import numpy as np
import json
from pathlib import Path

# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

RAW_DIR = ROOT / "data" / "raw"
PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

DB_PATH = PROCESSED_DIR / "zippto.duckdb"

con = duckdb.connect(str(DB_PATH))

with open(RAW_DIR / "cost_sheet.json") as file:
    costs = json.load(file)

GROSS_MARGIN = costs["gross_margin_on_goods"]

PACKAGING_COST = costs[
    "packaging_cost_per_order"
]

NIGHT_STORE_COST = costs[
    "night_store_cost_per_store_per_night_inr"
]


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# =====================================================
# 2. ORDER-LEVEL UNIT ECONOMICS
# =====================================================

section("CREATING ORDER-LEVEL UNIT ECONOMICS")

con.execute(f"""
    CREATE OR REPLACE TABLE order_economics AS

    WITH revenue_calculation AS (

        SELECT
            o.*,

            r.rider_cost_per_order AS rider_cost,

            {PACKAGING_COST} AS packaging_cost,

            {GROSS_MARGIN} * (o.gmv - o.discount)
                AS goods_revenue,

            {GROSS_MARGIN} * (o.gmv - o.discount)
                + o.delivery_fee AS net_revenue,

            {GROSS_MARGIN} *
                (o.net_gmv - o.discount)
                + o.delivery_fee
                AS refund_adjusted_revenue

        FROM post_launch_orders o

        JOIN rider_costs r
            ON o.hour = r.hour

    )

    SELECT
        *,

        net_revenue
            - rider_cost
            - packaging_cost
            AS variable_cm,

        refund_adjusted_revenue
            - rider_cost
            - packaging_cost
            AS refund_adjusted_variable_cm

    FROM revenue_calculation
""")

print("Order economics table created")

economics_count = con.execute("""
    SELECT COUNT(*) FROM order_economics
""").fetchone()[0]

assert economics_count == con.execute("""
    SELECT COUNT(*) FROM post_launch_orders
""").fetchone()[0]

print("Order economics rows:", economics_count)


# =====================================================
# 3. COMPLETE STORE-NIGHT COST LEDGER
# =====================================================

section("CREATING STORE-NIGHT COST LEDGER")

con.execute(f"""
    CREATE OR REPLACE TABLE store_night_ledger AS

    WITH calendar AS (

        SELECT CAST(night_date AS DATE) AS night_date

        FROM generate_series(
            DATE '2026-09-28',
            DATE '2026-11-22',
            INTERVAL 1 DAY
        ) AS t(night_date)

    ),

    store_calendar AS (

        SELECT
            s.store_id,
            s.city,
            c.night_date

        FROM stores s

        CROSS JOIN calendar c

        WHERE s.night_enabled = TRUE

    ),

    night_activity AS (

        SELECT
            store_id,
            CAST(order_date AS DATE) AS night_date,

            COUNT(*) AS total_orders,

            SUM(gmv) AS gross_gmv,

            SUM(net_revenue) AS net_revenue,

            SUM(variable_cm) AS variable_cm,

            SUM(refund_adjusted_variable_cm)
                AS refund_adjusted_variable_cm

        FROM order_economics

        WHERE is_night = TRUE

        GROUP BY store_id, night_date

    )

    SELECT
        sc.store_id,
        sc.city,
        sc.night_date,

        COALESCE(na.total_orders, 0)
            AS total_orders,

        COALESCE(na.gross_gmv, 0)
            AS gross_gmv,

        COALESCE(na.net_revenue, 0)
            AS net_revenue,

        COALESCE(na.variable_cm, 0)
            AS variable_cm,

        {NIGHT_STORE_COST}
            AS fixed_store_cost,

        COALESCE(na.variable_cm, 0)
            - {NIGHT_STORE_COST}
            AS contribution_margin,

        COALESCE(
            na.refund_adjusted_variable_cm, 0
        ) - {NIGHT_STORE_COST}
            AS refund_adjusted_cm

    FROM store_calendar sc

    LEFT JOIN night_activity na
        ON sc.store_id = na.store_id
        AND sc.night_date = na.night_date
""")

ledger = con.execute("""
    SELECT *
    FROM store_night_ledger
    ORDER BY night_date, city, store_id
""").df()

print("Total store-night combinations:", len(ledger))

print(
    "Store-nights with zero orders:",
    (ledger["total_orders"] == 0).sum()
)

print(
    "Total fixed night operating cost:",
    ledger["fixed_store_cost"].sum()
)

assert len(ledger) == 896

assert ledger["fixed_store_cost"].sum() == 2060800

assert ledger["total_orders"].sum() == con.execute("""
    SELECT COUNT(*)
    FROM order_economics
    WHERE is_night = TRUE
""").fetchone()[0]

ledger.to_csv(
    OUTPUT_DIR / "store_night_ledger.csv",
    index=False
)


# =====================================================
# 4. CITY AND HOUR-BAND ECONOMICS
# =====================================================

section("CITY AND HOUR-BAND PROFITABILITY")

con.execute("""
    CREATE OR REPLACE TABLE city_unit_economics AS

    WITH order_summary AS (

        SELECT
            city,
            hour_band,

            COUNT(*) AS total_orders,

            SUM(gmv) AS gross_gmv,

            SUM(refund_amount) AS total_refunds,

            SUM(net_gmv) AS net_gmv,

            SUM(discount) AS total_discounts,

            SUM(delivery_fee) AS delivery_revenue,

            SUM(net_revenue) AS net_revenue,

            SUM(rider_cost) AS total_rider_cost,

            SUM(packaging_cost)
                AS total_packaging_cost,

            SUM(variable_cm) AS variable_cm,

            SUM(refund_adjusted_variable_cm)
                AS refund_adjusted_variable_cm,

            AVG(gmv) AS aov,

            100.0 * AVG(CAST(on_time AS INTEGER))
                AS on_time_pct

        FROM order_economics

        GROUP BY city, hour_band

    ),

    fixed_cost_summary AS (

        SELECT
            city,

            SUM(fixed_store_cost)
                AS fixed_store_cost

        FROM store_night_ledger

        GROUP BY city

    ),

    combined AS (

        SELECT
            o.*,

            CASE
                WHEN o.hour_band = 'Night'
                THEN COALESCE(f.fixed_store_cost, 0)
                ELSE 0
            END AS fixed_store_cost

        FROM order_summary o

        LEFT JOIN fixed_cost_summary f
            ON o.city = f.city

    )

    SELECT
        *,

        variable_cm - fixed_store_cost
            AS contribution_margin,

        (variable_cm - fixed_store_cost)
            / total_orders AS cm_per_order,

        (refund_adjusted_variable_cm
            - fixed_store_cost)
            AS refund_adjusted_cm,

        (refund_adjusted_variable_cm
            - fixed_store_cost)
            / total_orders
            AS refund_adjusted_cm_per_order,

        100.0 * total_refunds / gross_gmv
            AS refund_rate_pct

    FROM combined
""")

city_summary = con.execute("""
    SELECT *
    FROM city_unit_economics
    ORDER BY city, hour_band
""").df()

city_summary.round(2).to_csv(
    OUTPUT_DIR / "city_unit_economics.csv",
    index=False
)

print(
    city_summary[[
        "city",
        "hour_band",
        "total_orders",
        "net_revenue",
        "fixed_store_cost",
        "contribution_margin",
        "cm_per_order"
    ]].round(2).to_string(index=False)
)


# =====================================================
# 5. OVERALL NIGHT VS DAY ECONOMICS
# =====================================================

section("OVERALL NIGHT VS DAY PROFITABILITY")

overall = con.execute("""
    SELECT
        hour_band,

        SUM(total_orders) AS total_orders,

        SUM(gross_gmv) AS gross_gmv,

        SUM(total_refunds) AS total_refunds,

        SUM(net_gmv) AS net_gmv,

        SUM(net_revenue) AS net_revenue,

        SUM(total_rider_cost) AS rider_cost,

        SUM(total_packaging_cost) AS packaging_cost,

        SUM(fixed_store_cost) AS fixed_store_cost,

        SUM(variable_cm) AS variable_cm,

        SUM(contribution_margin)
            AS contribution_margin,

        SUM(contribution_margin)
            / SUM(total_orders)
            AS cm_per_order,

        SUM(refund_adjusted_cm)
            / SUM(total_orders)
            AS refund_adjusted_cm_per_order,

        SUM(gross_gmv) / SUM(total_orders)
            AS aov,

        100.0 * SUM(total_refunds)
            / SUM(gross_gmv)
            AS refund_rate_pct

    FROM city_unit_economics

    GROUP BY hour_band

    ORDER BY hour_band
""").df()

print(overall.round(2).to_string(index=False))

overall.round(2).to_csv(
    OUTPUT_DIR / "overall_unit_economics.csv",
    index=False
)


# =====================================================
# 6. WORST-PERFORMING NIGHT CITY
# =====================================================

section("NIGHT CITY PROFITABILITY RANKING")

night_ranking = con.execute("""
    SELECT
        city,
        total_orders,

        ROUND(contribution_margin, 2)
            AS contribution_margin,

        ROUND(cm_per_order, 2)
            AS cm_per_order

    FROM city_unit_economics

    WHERE hour_band = 'Night'

    ORDER BY cm_per_order ASC
""").df()

print(night_ranking.to_string(index=False))

print(
    "\nLowest-margin night city:",
    night_ranking.iloc[0]["city"]
)

night_ranking.to_csv(
    OUTPUT_DIR / "night_city_ranking.csv",
    index=False
)


# =====================================================
# 7. BREAK-EVEN ANALYSIS
# =====================================================

section("NIGHT STORE BREAK-EVEN ANALYSIS")

break_even = con.execute("""
    SELECT
        city,

        SUM(total_orders) AS total_orders,

        COUNT(*) AS store_nights,

        SUM(total_orders) * 1.0
            / COUNT(*)
            AS avg_orders_per_store_night,

        SUM(variable_cm)
            / NULLIF(SUM(total_orders), 0)
            AS variable_cm_per_order,

        AVG(fixed_store_cost)
            AS fixed_cost_per_store_night

    FROM store_night_ledger

    GROUP BY city
""").df()

break_even["break_even_orders"] = np.nan

positive = break_even["variable_cm_per_order"] > 0

break_even.loc[positive, "break_even_orders"] = (
    np.ceil(
        break_even.loc[
            positive, "fixed_cost_per_store_night"
        ]
        /
        break_even.loc[
            positive, "variable_cm_per_order"
        ]
    )
)

break_even["order_volume_gap"] = (
    break_even["break_even_orders"]
    - break_even["avg_orders_per_store_night"]
)

print(break_even.round(2).to_string(index=False))

break_even.round(2).to_csv(
    OUTPUT_DIR / "break_even_analysis.csv",
    index=False
)


# =====================================================
# 8. WEEKLY UNIT ECONOMICS
# =====================================================

section("WEEKLY UNIT ECONOMICS")

weekly = con.execute("""
    WITH weekly_orders AS (

        SELECT
            launch_week,
            hour_band,

            COUNT(*) AS total_orders,

            SUM(gmv) AS gross_gmv,

            SUM(net_revenue) AS net_revenue,

            SUM(variable_cm) AS variable_cm

        FROM order_economics

        GROUP BY launch_week, hour_band

    ),

    weekly_fixed_cost AS (

        SELECT

            CAST(
                FLOOR(
                    DATE_DIFF(
                        'day',
                        DATE '2026-09-28',
                        night_date
                    ) / 7.0
                ) + 1 AS INTEGER
            ) AS launch_week,

            SUM(fixed_store_cost)
                AS fixed_store_cost

        FROM store_night_ledger

        GROUP BY launch_week

    ),

    combined AS (

        SELECT
            w.*,

            CASE
                WHEN w.hour_band = 'Night'
                THEN COALESCE(f.fixed_store_cost, 0)
                ELSE 0
            END AS fixed_store_cost

        FROM weekly_orders w

        LEFT JOIN weekly_fixed_cost f
            ON w.launch_week = f.launch_week

    )

    SELECT
        *,

        variable_cm - fixed_store_cost
            AS contribution_margin,

        (variable_cm - fixed_store_cost)
            / total_orders AS cm_per_order

    FROM combined

    ORDER BY launch_week, hour_band
""").df()

print(weekly.round(2).to_string(index=False))

weekly.round(2).to_csv(
    OUTPUT_DIR / "weekly_unit_economics.csv",
    index=False
)


# =====================================================
# 9. FINAL VALIDATION
# =====================================================

section("VALIDATING FINANCIAL CALCULATIONS")

assert overall["total_orders"].sum() == economics_count

assert overall["fixed_store_cost"].sum() == 2060800

assert np.isclose(
    overall["contribution_margin"].sum(),
    overall["net_revenue"].sum()
    - overall["rider_cost"].sum()
    - overall["packaging_cost"].sum()
    - overall["fixed_store_cost"].sum(),
    atol=0.01,
    rtol=0
)

night_cm = overall.loc[
    overall["hour_band"] == "Night",
    "contribution_margin"
].iloc[0]

assert np.isclose(
    night_cm,
    ledger["contribution_margin"].sum(),
    atol=0.01,
    rtol=0
)

assert np.isclose(
    weekly["contribution_margin"].sum(),
    overall["contribution_margin"].sum(),
    atol=0.01,
    rtol=0
)

print("Order counts reconciled successfully")
print("Fixed operating costs reconciled successfully")
print("Contribution margins reconciled successfully")
print("Weekly financial totals reconciled successfully")

con.close()

print("\nUNIT ECONOMICS ANALYSIS COMPLETED")
