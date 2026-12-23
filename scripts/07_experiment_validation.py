
import duckdb
import pandas as pd
import numpy as np
import json

from scipy.stats import (
    chisquare,
    chi2_contingency,
    ttest_ind
)

from pathlib import Path


# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

DB_PATH = PROCESSED_DIR / "zippto.duckdb"

ALPHA = 0.05

con = duckdb.connect(str(DB_PATH))

test_results = []


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def record_test(name, statistic, p_value):

    result = {
        "test": name,
        "statistic": float(statistic),
        "p_value": float(p_value),
        "significant": bool(p_value < ALPHA),
        "interpretation": (
            "Significant difference detected"
            if p_value < ALPHA
            else "No significant difference detected"
        )
    }

    test_results.append(result)

    print("Test:", name)
    print("Statistic:", round(statistic, 6))
    print("P-value:", round(p_value, 6))
    print("Result:", result["interpretation"])


# =====================================================
# 2. ASSIGNMENT INTEGRITY
# =====================================================

section("EXPERIMENT ASSIGNMENT INTEGRITY")

assignment = con.execute("""
    SELECT *
    FROM experiment_assignment
""").df()

assert len(assignment) == 42000

assert assignment["customer_id"].is_unique

assert assignment["experiment_group"].notna().all()

assert set(assignment["experiment_group"]) == {
    "free_delivery",
    "control"
}

assert pd.to_datetime(
    assignment["assigned_at"]
).eq(pd.Timestamp("2026-09-28")).all()

print("Total assigned customers:", len(assignment))

print(
    "Duplicate customer assignments:",
    assignment["customer_id"].duplicated().sum()
)

print(
    "Missing experiment groups:",
    assignment["experiment_group"].isna().sum()
)

print("\nAssignment distribution:")

print(
    assignment["experiment_group"].value_counts()
)


# =====================================================
# 3. SAMPLE RATIO MISMATCH TEST
# =====================================================

section("SAMPLE RATIO MISMATCH TEST")

group_counts = (
    assignment["experiment_group"]
    .value_counts()
    .reindex(["free_delivery", "control"])
)

observed = group_counts.to_numpy()

expected = np.array([
    len(assignment) / 2,
    len(assignment) / 2
])

statistic, p_value = chisquare(
    f_obs=observed,
    f_exp=expected
)

print("Observed counts:", observed)
print("Expected counts:", expected)

record_test(
    "Sample ratio mismatch",
    statistic,
    p_value
)


# =====================================================
# 4. CUSTOMER-LEVEL BASELINE DATASET
# =====================================================

section("CREATING CUSTOMER BASELINE DATASET")

con.execute("""
    CREATE OR REPLACE TABLE experiment_baseline AS

    WITH pre_launch_activity AS (

        SELECT
            customer_id,

            COUNT(*) AS pre_orders,

            SUM(gmv) AS pre_gmv,

            SUM(net_gmv) AS pre_net_gmv,

            SUM(discount) AS pre_discounts,

            SUM(delivery_fee)
                AS pre_delivery_fees

        FROM orders

        WHERE since_launch = FALSE

        GROUP BY customer_id

    )

    SELECT

        e.customer_id,

        e.experiment_group,

        c.city,

        c.signup_date,

        e.assigned_at,

        COALESCE(a.pre_orders, 0)
            AS pre_orders,

        COALESCE(a.pre_gmv, 0)
            AS pre_gmv,

        COALESCE(a.pre_net_gmv, 0)
            AS pre_net_gmv,

        COALESCE(a.pre_discounts, 0)
            AS pre_discounts,

        COALESCE(a.pre_delivery_fees, 0)
            AS pre_delivery_fees,

        CASE
            WHEN COALESCE(a.pre_orders, 0) > 0
            THEN 1
            ELSE 0
        END AS pre_active

    FROM experiment_assignment e

    LEFT JOIN customers c
        ON e.customer_id = c.customer_id

    LEFT JOIN pre_launch_activity a
        ON e.customer_id = a.customer_id
""")

baseline = con.execute("""
    SELECT *
    FROM experiment_baseline
""").df()

assert len(baseline) == 42000

assert baseline["customer_id"].is_unique

assert baseline["city"].notna().all()

print("Customer baseline rows:", len(baseline))

print(
    "Customers with no pre-launch orders:",
    (baseline["pre_orders"] == 0).sum()
)

print(
    "Total pre-launch orders:",
    baseline["pre_orders"].sum()
)

assert baseline["pre_orders"].sum() == 143255


# =====================================================
# 5. CITY BALANCE TEST
# =====================================================

section("CITY BALANCE TEST")

city_table = pd.crosstab(
    baseline["city"],
    baseline["experiment_group"]
)

print("Customer counts by city and group:")

print(city_table.to_string())

city_percentages = (
    city_table.div(
        city_table.sum(axis=0),
        axis=1
    ) * 100
)

print("\nCity distribution percentages:")

print(city_percentages.round(2).to_string())

statistic, p_value, dof, expected_city = (
    chi2_contingency(city_table)
)

record_test(
    "City distribution balance",
    statistic,
    p_value
)

city_table.to_csv(
    OUTPUT_DIR / "experiment_city_balance.csv"
)

city_percentages.round(4).to_csv(
    OUTPUT_DIR / "experiment_city_percentages.csv"
)


# =====================================================
# 6. PRE-LAUNCH BASELINE SUMMARY
# =====================================================

section("PRE-LAUNCH BASELINE SUMMARY")

baseline_summary = (
    baseline.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "count"),

        active_users=("pre_active", "sum"),

        total_orders=("pre_orders", "sum"),

        orders_per_user=("pre_orders", "mean"),

        total_gmv=("pre_gmv", "sum"),

        gmv_per_user=("pre_gmv", "mean"),

        net_gmv_per_user=("pre_net_gmv", "mean"),

        discount_per_user=("pre_discounts", "mean")
    )
    .reset_index()
)

baseline_summary["active_rate_pct"] = (
    100 * baseline_summary["active_users"]
    / baseline_summary["assigned_users"]
)

print(
    baseline_summary.round(4).to_string(index=False)
)

baseline_summary.round(4).to_csv(
    OUTPUT_DIR / "experiment_baseline_summary.csv",
    index=False
)


# =====================================================
# 7. PRE-LAUNCH BEHAVIOUR TESTS
# =====================================================

section("PRE-LAUNCH BEHAVIOUR BALANCE TESTS")

treatment = baseline.loc[
    baseline["experiment_group"] == "free_delivery"
]

control = baseline.loc[
    baseline["experiment_group"] == "control"
]

metrics = [
    "pre_orders",
    "pre_gmv",
    "pre_net_gmv",
    "pre_discounts"
]

for metric in metrics:

    print("\nMetric:", metric)

    treatment_mean = treatment[metric].mean()
    control_mean = control[metric].mean()

    print(
        "Treatment mean:",
        round(treatment_mean, 4)
    )

    print(
        "Control mean:",
        round(control_mean, 4)
    )

    statistic, p_value = ttest_ind(
        treatment[metric],
        control[metric],
        equal_var=False
    )

    record_test(
        f"Baseline balance: {metric}",
        statistic,
        p_value
    )


# =====================================================
# 8. BASELINE ACTIVE CUSTOMER TEST
# =====================================================

section("BASELINE CUSTOMER ACTIVITY TEST")

activity_table = pd.crosstab(
    baseline["experiment_group"],
    baseline["pre_active"]
)

print(activity_table.to_string())

statistic, p_value, dof, expected_activity = (
    chi2_contingency(
        activity_table,
        correction=False
    )
)

record_test(
    "Pre-launch active customer balance",
    statistic,
    p_value
)


# =====================================================
# 9. STANDARDISED MEAN DIFFERENCES
# =====================================================

section("STANDARDISED MEAN DIFFERENCES")

smd_results = []

for metric in metrics + ["pre_active"]:

    treatment_mean = treatment[metric].mean()
    control_mean = control[metric].mean()

    pooled_sd = np.sqrt(
        (
            treatment[metric].var(ddof=1)
            + control[metric].var(ddof=1)
        ) / 2
    )

    smd = (
        (treatment_mean - control_mean) / pooled_sd
        if pooled_sd > 0
        else 0.0
    )

    smd_results.append({
        "metric": metric,
        "treatment_mean": treatment_mean,
        "control_mean": control_mean,
        "standardised_mean_difference": smd,
        "absolute_smd": abs(smd),
        "balance_status": (
            "Small imbalance"
            if abs(smd) < 0.1
            else "Investigate imbalance"
        )
    })

smd_df = pd.DataFrame(smd_results)

print(smd_df.round(4).to_string(index=False))

smd_df.round(6).to_csv(
    OUTPUT_DIR / "experiment_baseline_smd.csv",
    index=False
)


# =====================================================
# 10. DELIVERY FEE COMPLIANCE CHECK
# =====================================================

section("DELIVERY FEE COMPLIANCE CHECK")

fee_compliance = con.execute("""
    SELECT

        experiment_group,

        COUNT(*) AS night_orders,

        SUM(
            CASE
                WHEN delivery_fee = 0 THEN 1
                ELSE 0
            END
        ) AS zero_fee_orders,

        SUM(
            CASE
                WHEN delivery_fee > 0 THEN 1
                ELSE 0
            END
        ) AS paid_fee_orders,

        ROUND(
            100.0 * AVG(
                CAST(delivery_fee = 0 AS INTEGER)
            ),
            2
        ) AS zero_fee_pct,

        ROUND(AVG(delivery_fee), 2)
            AS avg_delivery_fee

    FROM night_orders

    GROUP BY experiment_group

    ORDER BY experiment_group
""").df()

print(fee_compliance.to_string(index=False))

fee_compliance.to_csv(
    OUTPUT_DIR / "experiment_fee_compliance.csv",
    index=False
)


# =====================================================
# 11. EXPORT STATISTICAL RESULTS
# =====================================================

section("EXPERIMENT VALIDATION RESULTS")

tests_df = pd.DataFrame(test_results)

print(
    tests_df.round(6).to_string(index=False)
)

tests_df.to_csv(
    OUTPUT_DIR / "experiment_validation_tests.csv",
    index=False
)

baseline.to_parquet(
    PROCESSED_DIR / "experiment_baseline.parquet",
    index=False
)

summary = {
    "assigned_customers": len(assignment),

    "treatment_customers": len(treatment),

    "control_customers": len(control),

    "significance_level": ALPHA,

    "tests_performed": len(tests_df),

    "significant_tests": int(
        tests_df["significant"].sum()
    ),

    "maximum_absolute_smd": float(
        smd_df["absolute_smd"].max()
    ),

    "sample_ratio_mismatch_p_value": float(
        tests_df.iloc[0]["p_value"]
    )
}

with open(
    OUTPUT_DIR / "experiment_validation_summary.json",
    "w"
) as file:

    json.dump(summary, file, indent=4)

print("\nValidation summary:")

print(json.dumps(summary, indent=4))

con.close()

print("\nEXPERIMENT VALIDATION COMPLETED")
