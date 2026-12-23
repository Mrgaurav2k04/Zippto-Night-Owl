from pathlib import Path
import json

import duckdb
import pandas as pd
import numpy as np


ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"

DB = ROOT / "data" / "processed" / "zippto.duckdb"

DASHBOARD = ROOT / "dashboard" / "data"

OUTPUT = ROOT / "outputs" / "validation"

OUTPUT.mkdir(parents=True, exist_ok=True)


def section(title):

    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# ==========================================================
# 1. DUPLICATE AUDIT
# ==========================================================

section("AUDITING DUPLICATE ORDER IDS")

raw = pd.read_csv(
    RAW / "orders.csv"
)

exact_duplicates = int(
    raw.duplicated().sum()
)

unique_rows = raw.drop_duplicates().copy()

additional_duplicates = int(

    unique_rows.duplicated(
        subset=["order_id"]
    ).sum()

)

duplicate_groups = unique_rows[

    unique_rows.duplicated(
        subset=["order_id"],
        keep=False
    )

].copy()

print(f"Raw rows: {len(raw):,}")

print(
    f"Exact duplicates: {exact_duplicates:,}"
)

print(
    f"Additional duplicate rows: "
    f"{additional_duplicates:,}"
)

print(
    f"Total duplicates removed: "
    f"{exact_duplicates + additional_duplicates:,}"
)

print(
    f"Repeated order ID groups: "
    f"{duplicate_groups['order_id'].nunique():,}"
)

conflicts = []

for column in raw.columns:

    if column == "order_id":

        continue

    conflicting_groups = (

        duplicate_groups.groupby("order_id")[
            column
        ]

        .nunique(dropna=False)

        .gt(1)

        .sum()

    )

    conflicts.append({

        "column": column,

        "conflicting_order_ids": int(
            conflicting_groups
        )

    })

conflict_report = pd.DataFrame(
    conflicts
)

print("\nColumns with conflicting duplicate values:")

print(

    conflict_report.to_string(
        index=False
    )

)

conflict_report.to_csv(

    OUTPUT / "duplicate_conflict_audit.csv",

    index=False

)

# City aliases can differ without changing the order itself.
# Compare timestamps after converting them into IST.

utc_mask = duplicate_groups[
    "created_at"
].str.endswith("Z", na=False)

duplicate_groups["normalized_timestamp"] = (
    pd.NaT
)

duplicate_groups.loc[

    utc_mask,

    "normalized_timestamp"

] = (

    pd.to_datetime(

        duplicate_groups.loc[
            utc_mask,
            "created_at"
        ],

        utc=True,

        errors="coerce"

    )

    .dt.tz_convert("Asia/Kolkata")

    .dt.tz_localize(None)

)

duplicate_groups.loc[

    ~utc_mask,

    "normalized_timestamp"

] = pd.to_datetime(

    duplicate_groups.loc[
        ~utc_mask,
        "created_at"
    ],

    errors="coerce"

)

timestamp_conflicts = int(

    duplicate_groups.groupby("order_id")[
        "normalized_timestamp"
    ]

    .nunique(dropna=False)

    .gt(1)

    .sum()

)

invalid_duplicate_timestamps = int(

    duplicate_groups[
        "normalized_timestamp"
    ].isna().sum()

)

print(

    "\nConflicting timestamps after IST conversion:",

    timestamp_conflicts

)

print(

    "Invalid duplicate timestamps:",

    invalid_duplicate_timestamps

)


# ==========================================================
# 2. DATABASE INTEGRITY
# ==========================================================

section("DATABASE INTEGRITY CHECKS")

con = duckdb.connect(

    str(DB),

    read_only=True

)

cleaned_orders = con.execute(

    "SELECT COUNT(*) FROM orders"

).fetchone()[0]

duplicate_ids = con.execute(

    """

    SELECT COUNT(*) - COUNT(DISTINCT order_id)

    FROM orders

    """

).fetchone()[0]

print(
    f"Cleaned orders: {cleaned_orders:,}"
)

print(
    f"Duplicate cleaned order IDs: {duplicate_ids:,}"
)

con.close()


# ==========================================================
# 3. DASHBOARD FINANCIAL VALIDATION
# ==========================================================

section("DASHBOARD FINANCIAL VALIDATION")

facts = pd.read_parquet(

    DASHBOARD / "dashboard_facts.parquet"

)

night = facts[

    facts["hour_band"] == "Night"

]

day = facts[

    facts["hour_band"] == "Day"

]

night_orders = night["total_orders"].sum()

day_orders = day["total_orders"].sum()

night_cm = night[
    "contribution_margin"
].sum()

day_cm = day[
    "contribution_margin"
].sum()

night_aov = (

    night["gross_gmv"].sum()

    / night_orders

)

day_aov = (

    day["gross_gmv"].sum()

    / day_orders

)

night_on_time = (

    night["on_time_orders"].sum()

    / night_orders

    * 100

)

day_on_time = (

    day["on_time_orders"].sum()

    / day_orders

    * 100

)

night_refund_rate = (

    night["refunds"].sum()

    / night["gross_gmv"].sum()

    * 100

)

day_refund_rate = (

    day["refunds"].sum()

    / day["gross_gmv"].sum()

    * 100

)

customer_night_orders = (

    night.groupby("customer_key")[
        "total_orders"
    ].sum()

)

customer_night_orders = customer_night_orders[
    customer_night_orders > 0
]

night_repeat_rate = (

    (customer_night_orders >= 2).sum()

    / len(customer_night_orders)

    * 100

)

raw_utc_rows = int(

    raw["created_at"]

    .str.endswith("Z", na=False)

    .sum()

)


# ==========================================================
# 4. CROSS-LAYER RECONCILIATION
# ==========================================================

section("CROSS-LAYER ANSWER RECONCILIATION")

checks = [

    ("Raw rows", len(raw), 340249),

    ("Cleaned orders", cleaned_orders, 316981),

    ("Remaining duplicate IDs", duplicate_ids, 0),

    ("Exact duplicates removed", exact_duplicates, 1133),

    ("Additional duplicate rows", additional_duplicates, 2569),

    ("Raw UTC rows", raw_utc_rows, 102224),

    ("Post-launch orders", facts["total_orders"].sum(), 173726),

    ("Night orders", night_orders, 29343),

    ("Day orders", day_orders, 144383),

    ("Night AOV", night_aov, 475.08),

    ("Day AOV", day_aov, 575.30),

    ("Night on-time rate", night_on_time, 80.31),

    ("Day on-time rate", day_on_time, 66.58),

    ("Night refund rate", night_refund_rate, 2.72),

    ("Day refund rate", day_refund_rate, 1.81),

    ("Night repeat rate", night_repeat_rate, 85.72),

    ("Night contribution margin", night_cm, -631513.43),

    ("Day contribution margin", day_cm, 14030313.76),

    ("Night margin per order", night_cm / night_orders, -21.52),

    ("Day margin per order", day_cm / day_orders, 97.17),

    (

        "Fixed night operating cost",

        night["fixed_store_cost"].sum(),

        2060800

    ),

    (

        "Night order share",

        night_orders / (night_orders + day_orders) * 100,

        16.89

    )

]

results = []

for metric, actual, expected in checks:

    passed = np.isclose(

        actual,

        expected,

        atol=0.01,

        rtol=0

    )

    results.append({

        "metric": metric,

        "actual": float(actual),

        "expected": float(expected),

        "status": "PASS" if passed else "FAIL"

    })

    print(

        f"{'PASS' if passed else 'FAIL'} | "

        f"{metric}: {actual:,.4f}"

    )

results = pd.DataFrame(
    results
)


# ==========================================================
# 5. VALIDATE FORECAST OUTPUTS
# ==========================================================

section("FORECAST RECONCILIATION")

forecast = pd.read_csv(

    DASHBOARD / "forecast_financial_projections.csv"

)

overall_forecast = forecast[

    forecast["city"] == "All cities"

]

forecast_orders = overall_forecast[
    "projected_orders"
].sum()

forecast_margin = overall_forecast[
    "projected_contribution_margin"
].sum()

print(

    f"Projected night orders: "

    f"{forecast_orders:,.0f}"

)

print(

    f"Projected contribution margin: "

    f"₹{forecast_margin:,.2f}"

)

forecast_passed = (

    np.isclose(
        forecast_orders,
        14152,
        rtol=0,
        atol=0.01
    )

    and

    np.isclose(
        forecast_margin,
        -341162.24,
        rtol=0,
        atol=0.01
    )

)

forecast_results = pd.DataFrame([

    {

        "metric": "Forecast orders",

        "actual": forecast_orders,

        "expected": 14152,

        "status": "PASS" if np.isclose(

            forecast_orders,
            14152,
            rtol=0,
            atol=0.01

        ) else "FAIL"

    },

    {

        "metric": "Forecast contribution margin",

        "actual": forecast_margin,

        "expected": -341162.24,

        "status": "PASS" if np.isclose(

            forecast_margin,
            -341162.24,
            rtol=0,
            atol=0.01

        ) else "FAIL"

    }

])

results = pd.concat(

    [results, forecast_results],

    ignore_index=True

)


# ==========================================================
# 6. FINAL VALIDATION SUMMARY
# ==========================================================

section("FINAL VALIDATION SUMMARY")

passed = int(

    (results["status"] == "PASS").sum()

)

failed = int(

    (results["status"] == "FAIL").sum()

)

material_columns = [

    "customer_id",

    "store_id",

    "rider_id",

    "status",

    "gmv",

    "discount",

    "delivery_fee",

    "promised_minutes",

    "delivered_minutes",

    "is_test"

]

material_conflicts = conflict_report[

    conflict_report["column"].isin(material_columns)

    &

    (conflict_report["conflicting_order_ids"] > 0)

]

audit_requires_review = bool(

    len(material_conflicts) > 0

    or timestamp_conflicts > 0

    or invalid_duplicate_timestamps > 0

)

summary = {

    "validation_checks": len(results),

    "passed": passed,

    "failed": failed,

    "duplicate_timestamp_conflicts": timestamp_conflicts,

    "duplicate_material_conflict_columns": (

        material_conflicts["column"].tolist()

    ),

    "duplicate_audit_requires_review": audit_requires_review,

    "forecast_validation_passed": bool(
        forecast_passed
    ),

    "validation_status": (

        "FAILED" if failed > 0

        else "REVIEW REQUIRED" if audit_requires_review

        else "PASSED"

    )

}

results.to_csv(

    OUTPUT / "final_validation_checks.csv",

    index=False

)

with open(

    OUTPUT / "final_validation_summary.json",

    "w",

    encoding="utf-8"

) as file:

    json.dump(

        summary,

        file,

        indent=4

    )

print(

    json.dumps(

        summary,

        indent=4

    )

)

if audit_requires_review:

    print(

        "\nSome duplicate conflicts require "

        "additional investigation."

    )

elif failed == 0:

    print(

        "\nAll reconciliation checks passed. "

        "No material duplicate conflicts flagged."

    )

section("FINAL VALIDATION COMPLETED")