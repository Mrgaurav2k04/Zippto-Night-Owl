
import duckdb
import pandas as pd
import numpy as np
import shutil

from pathlib import Path


# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

DASHBOARD_DATA = ROOT / "dashboard" / "data"

DASHBOARD_DATA.mkdir(
    parents=True,
    exist_ok=True
)

DB_PATH = PROCESSED_DIR / "zippto.duckdb"

con = duckdb.connect(str(DB_PATH))


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# =====================================================
# 2. EXTRACT DASHBOARD FACT TABLE
# =====================================================

section("EXTRACTING DASHBOARD DATA")

facts = con.execute("""
    SELECT

        customer_id,

        city,

        store_id,

        CAST(order_date AS DATE)
            AS order_date,

        launch_week,

        hour,

        hour_band,

        experiment_group,

        COUNT(*) AS total_orders,

        SUM(gmv) AS gross_gmv,

        SUM(refund_amount) AS refunds,

        SUM(net_gmv) AS net_gmv,

        SUM(discount) AS discounts,

        SUM(delivery_fee) AS delivery_revenue,

        SUM(net_revenue) AS net_revenue,

        SUM(rider_cost) AS rider_cost,

        SUM(packaging_cost) AS packaging_cost,

        SUM(allocated_fixed_cost)
            AS fixed_store_cost,

        SUM(variable_cm)
            AS variable_cm,

        SUM(fully_loaded_cm)
            AS contribution_margin,

        SUM(refund_adjusted_fully_loaded_cm)
            AS refund_adjusted_cm,

        SUM(CAST(on_time AS INTEGER))
            AS on_time_orders

    FROM order_economics_allocated

    GROUP BY

        customer_id,
        city,
        store_id,
        order_date,
        launch_week,
        hour,
        hour_band,
        experiment_group

""").df()

con.close()

print("Dashboard fact rows:", len(facts))
print("Dashboard columns:", len(facts.columns))


# =====================================================
# 3. PSEUDONYMISE CUSTOMER IDENTIFIERS
# =====================================================

section("PROCESSING CUSTOMER IDENTIFIERS")

facts["customer_key"] = (
    pd.factorize(facts["customer_id"])[0] + 1
)

facts = facts.drop(columns=["customer_id"])

print("Original customer IDs removed")
print("Internal customer keys created")


# =====================================================
# 4. VALIDATE OVERALL FINANCIAL TOTALS
# =====================================================

section("VALIDATING OVERALL FINANCIAL TOTALS")

assert facts["total_orders"].sum() == 173726

assert np.isclose(
    facts["gross_gmv"].sum(),
    97003805.44,
    atol=0.02,
    rtol=0
)

assert np.isclose(
    facts["net_gmv"].sum(),
    95121024.41,
    atol=0.02,
    rtol=0
)

assert np.isclose(
    facts["contribution_margin"].sum(),
    13398800.33,
    atol=0.02,
    rtol=0
)

assert np.isclose(
    facts["fixed_store_cost"].sum(),
    2060800,
    atol=0.02,
    rtol=0
)

print("Total orders:",
      facts["total_orders"].sum())

print("Gross GMV:",
      round(facts["gross_gmv"].sum(), 2))

print("Net GMV:",
      round(facts["net_gmv"].sum(), 2))

print("Total contribution margin:",
      round(facts["contribution_margin"].sum(), 2))

print("Total fixed store cost:",
      round(facts["fixed_store_cost"].sum(), 2))

print("Financial validation passed")


# =====================================================
# 5. VALIDATE NIGHT DELIVERY KPIs
# =====================================================

section("VALIDATING NIGHT DELIVERY KPIs")

night = facts.loc[
    facts["hour_band"] == "Night"
]

night_orders = night["total_orders"].sum()

night_gmv = night["gross_gmv"].sum()

night_cm = night["contribution_margin"].sum()

night_aov = night_gmv / night_orders

night_cm_per_order = night_cm / night_orders

night_on_time = (
    100 * night["on_time_orders"].sum()
    / night_orders
)

night_refund_rate = (
    100 * night["refunds"].sum()
    / night_gmv
)

customer_orders = (
    night.groupby("customer_key")["total_orders"]
    .sum()
)

unique_customers = len(customer_orders)

repeat_customers = (
    customer_orders >= 2
).sum()

repeat_rate = (
    100 * repeat_customers
    / unique_customers
)

assert night_orders == 29343

assert unique_customers == 8968

assert repeat_customers == 7687

assert np.isclose(
    night_cm,
    -631513.43,
    atol=0.02,
    rtol=0
)

print("Night orders:", night_orders)

print("Night GMV:",
      round(night_gmv, 2))

print("Night AOV:",
      round(night_aov, 2))

print("Night margin per order:",
      round(night_cm_per_order, 2))

print("Night on-time rate (%):",
      round(night_on_time, 2))

print("Night refund rate (%):",
      round(night_refund_rate, 2))

print("Unique night customers:",
      unique_customers)

print("Repeat night customers:",
      repeat_customers)

print("Night repeat rate (%):",
      round(repeat_rate, 2))

print("Night KPI validation passed")


# =====================================================
# 6. EXPORT DASHBOARD FACT TABLE
# =====================================================

section("EXPORTING DASHBOARD DATA")

facts.to_parquet(

    DASHBOARD_DATA / "dashboard_facts.parquet",

    index=False,

    compression="snappy"
)

print("Dashboard fact table exported successfully")


# =====================================================
# 7. COPY AGGREGATED EXPERIMENT RESULTS
# =====================================================

section("COPYING ANALYTICAL RESULTS")

dashboard_files = [

    "experiment_group_metrics.csv",

    "experiment_significance_tests.csv",

    "experiment_adjusted_effects.csv",

    "experiment_weekly_performance.csv",

    "experiment_novelty_effect.csv",

    "experiment_policy_scenarios.csv",

    "experiment_allocated_margins.csv",

    "experiment_financial_impact.csv",

    "experiment_frequency_lift_ci.csv",

    "experiment_daytime_spillover.csv",

    "break_even_analysis.csv",

    "city_unit_economics.csv",

    "overall_unit_economics.csv",

    "weekly_unit_economics.csv",

    "data_quality_report.csv",

    "cleaning_summary.json",

    "business_answers.csv"

]

for filename in dashboard_files:

    source = OUTPUT_DIR / filename

    destination = DASHBOARD_DATA / filename

    if not source.exists():

        raise FileNotFoundError(
            f"Required analytical file missing: {source}"
        )

    shutil.copy2(source, destination)

    print("Copied:", filename)


# =====================================================
# 8. DISPLAY GENERATED FILES
# =====================================================

section("DASHBOARD DATA FILES")

total_size = 0

for file in sorted(DASHBOARD_DATA.iterdir()):

    if file.is_file():

        size_kb = file.stat().st_size / 1024

        total_size += size_kb

        print(
            f"{file.name:45s} "
            f"{size_kb:10.2f} KB"
        )

print(
    "\nTotal dashboard data size:",
    round(total_size / 1024, 2),
    "MB"
)

print("\nAll dashboard validation checks passed.")

section("DASHBOARD DATA PREPARATION COMPLETED")
