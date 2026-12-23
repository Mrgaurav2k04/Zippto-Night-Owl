
import duckdb
import pandas as pd
import numpy as np

from scipy.stats import ttest_ind, t, norm
from pathlib import Path


# =====================================================
# 1. CONFIGURATION
# =====================================================

ROOT = Path(__file__).resolve().parents[1]

PROCESSED_DIR = ROOT / "data" / "processed"
OUTPUT_DIR = ROOT / "outputs"

DB_PATH = PROCESSED_DIR / "zippto.duckdb"

con = duckdb.connect(str(DB_PATH))

ALPHA = 0.05


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# =====================================================
# 2. ALLOCATE FIXED NIGHT COSTS
# =====================================================

section("ALLOCATING FIXED NIGHT OPERATING COSTS")

zero_order_nights = con.execute("""
    SELECT COUNT(*)
    FROM store_night_ledger
    WHERE total_orders = 0
""").fetchone()[0]

assert zero_order_nights == 0, (
    "Zero-order night costs require a separate "
    "unallocated cost ledger"
)

con.execute("""
    CREATE OR REPLACE TABLE order_economics_allocated AS

    WITH allocated AS (

        SELECT
            o.*,

            CASE

                WHEN o.is_night = TRUE

                THEN l.fixed_store_cost
                     / NULLIF(l.total_orders, 0)

                ELSE 0

            END AS allocated_fixed_cost

        FROM order_economics o

        LEFT JOIN store_night_ledger l

            ON o.store_id = l.store_id

            AND CAST(o.order_date AS DATE)
                = l.night_date

            AND o.is_night = TRUE

    )

    SELECT

        *,

        variable_cm - allocated_fixed_cost
            AS fully_loaded_cm,

        refund_adjusted_variable_cm
            - allocated_fixed_cost
            AS refund_adjusted_fully_loaded_cm

    FROM allocated
""")

validation = con.execute("""
    SELECT
        COUNT(*) AS total_orders,

        SUM(allocated_fixed_cost)
            AS allocated_fixed_cost,

        SUM(
            CASE
                WHEN allocated_fixed_cost IS NULL
                THEN 1
                ELSE 0
            END
        ) AS missing_costs,

        SUM(fully_loaded_cm)
            AS total_contribution_margin

    FROM order_economics_allocated
""").df()

print(validation.round(2).to_string(index=False))

assert validation["total_orders"].iloc[0] == 173726

assert np.isclose(
    validation["allocated_fixed_cost"].iloc[0],
    2060800,
    atol=0.01,
    rtol=0
)

assert validation["missing_costs"].iloc[0] == 0

print("All fixed operating costs allocated successfully")


# =====================================================
# 3. FULLY ALLOCATED EXPERIMENT GROUP MARGINS
# =====================================================

section("FULLY ALLOCATED EXPERIMENT GROUP MARGINS")

group_financials = con.execute("""
    SELECT

        experiment_group,

        COUNT(*) AS total_night_orders,

        SUM(gmv) AS gross_gmv,

        SUM(delivery_fee)
            AS delivery_revenue,

        SUM(net_revenue)
            AS net_revenue,

        SUM(rider_cost)
            AS rider_cost,

        SUM(packaging_cost)
            AS packaging_cost,

        SUM(variable_cm)
            AS variable_cm,

        SUM(allocated_fixed_cost)
            AS allocated_fixed_cost,

        SUM(fully_loaded_cm)
            AS total_cm,

        AVG(fully_loaded_cm)
            AS cm_per_order,

        AVG(refund_adjusted_fully_loaded_cm)
            AS refund_adjusted_cm_per_order

    FROM order_economics_allocated

    WHERE is_night = TRUE

    GROUP BY experiment_group

    ORDER BY experiment_group
""").df()

print(
    group_financials.round(2).to_string(index=False)
)

group_financials.round(4).to_csv(
    OUTPUT_DIR / "experiment_allocated_margins.csv",
    index=False
)

assert np.isclose(
    group_financials["total_cm"].sum(),
    -631513.43,
    atol=0.02,
    rtol=0
)


# =====================================================
# 4. LOAD CUSTOMER-LEVEL EXPERIMENT DATA
# =====================================================

customers = con.execute("""
    SELECT *
    FROM experiment_customer_metrics
""").df()

treatment = customers.loc[
    customers["experiment_group"] == "free_delivery"
].copy()

control = customers.loc[
    customers["experiment_group"] == "control"
].copy()

n_t = len(treatment)
n_c = len(control)

total_users = len(customers)

fixed_cost = validation[
    "allocated_fixed_cost"
].iloc[0]


# =====================================================
# 5. CONFIDENCE INTERVAL HELPER
# =====================================================

def compare_means(x, y):

    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)

    difference = x.mean() - y.mean()

    var_x = x.var(ddof=1) / len(x)
    var_y = y.var(ddof=1) / len(y)

    se = np.sqrt(var_x + var_y)

    dof = (
        (var_x + var_y) ** 2
        /
        (
            var_x ** 2 / (len(x) - 1)
            + var_y ** 2 / (len(y) - 1)
        )
    )

    critical = t.ppf(1 - ALPHA / 2, dof)

    statistic, p_value = ttest_ind(
        x, y, equal_var=False
    )

    return {
        "difference": difference,
        "ci_95_lower": difference - critical * se,
        "ci_95_upper": difference + critical * se,
        "p_value": p_value
    }


# =====================================================
# 6. FINANCIAL IMPACT OF FREE DELIVERY
# =====================================================

section("INCREMENTAL FINANCIAL IMPACT")

mean_cm_t = treatment["night_variable_cm"].mean()

mean_cm_c = control["night_variable_cm"].mean()

frequency_t = treatment["night_orders"].mean()

frequency_c = control["night_orders"].mean()

cm_per_order_t = (
    treatment["night_variable_cm"].sum()
    / treatment["night_orders"].sum()
)

cm_per_order_c = (
    control["night_variable_cm"].sum()
    / control["night_orders"].sum()
)

effect = compare_means(
    treatment["night_variable_cm"],
    control["night_variable_cm"]
)

incremental_cm = effect["difference"] * n_t

expected_control_orders = frequency_c * n_t

extra_orders = (
    treatment["night_orders"].sum()
    - expected_control_orders
)

volume_effect = (
    frequency_t - frequency_c
) * cm_per_order_c * n_t

unit_margin_effect = (
    cm_per_order_t - cm_per_order_c
) * frequency_t * n_t

assert np.isclose(
    volume_effect + unit_margin_effect,
    incremental_cm,
    atol=0.01,
    rtol=0
)

# Mechanical fee equivalent on observed treatment orders.
# This is not the causal financial cost of treatment.
waived_fee_equivalent = (
    treatment["night_orders"].sum() * 25
)

financial_impact = pd.DataFrame([{

    "treatment_users": n_t,

    "estimated_incremental_orders": extra_orders,

    "incremental_cm_per_user":
        effect["difference"],

    "incremental_cm_total":
        incremental_cm,

    "incremental_cm_ci_95_lower":
        effect["ci_95_lower"] * n_t,

    "incremental_cm_ci_95_upper":
        effect["ci_95_upper"] * n_t,

    "positive_volume_effect":
        volume_effect,

    "negative_unit_margin_effect":
        unit_margin_effect,

    "waived_fee_equivalent":
        waived_fee_equivalent

}])

print(
    financial_impact.round(2).to_string(index=False)
)

financial_impact.round(4).to_csv(
    OUTPUT_DIR / "experiment_financial_impact.csv",
    index=False
)


# =====================================================
# 7. POLICY SCENARIO SIMULATION
# =====================================================

section("FREE DELIVERY POLICY SCENARIOS")

actual_variable_cm = (
    customers["night_variable_cm"].sum()
)

scenarios = pd.DataFrame([

    {
        "scenario": "Observed experiment",

        "expected_orders":
            customers["night_orders"].sum(),

        "expected_variable_cm":
            actual_variable_cm
    },

    {
        "scenario": "All customers pay delivery fee",

        "expected_orders":
            frequency_c * total_users,

        "expected_variable_cm":
            mean_cm_c * total_users
    },

    {
        "scenario": "All customers receive free delivery",

        "expected_orders":
            frequency_t * total_users,

        "expected_variable_cm":
            mean_cm_t * total_users
    }

])

scenarios["fixed_store_cost"] = fixed_cost

scenarios["expected_total_cm"] = (
    scenarios["expected_variable_cm"]
    - scenarios["fixed_store_cost"]
)

scenarios["expected_cm_per_order"] = (
    scenarios["expected_total_cm"]
    / scenarios["expected_orders"]
)

actual_cm = scenarios.loc[
    scenarios["scenario"] == "Observed experiment",
    "expected_total_cm"
].iloc[0]

scenarios["cm_change_vs_observed"] = (
    scenarios["expected_total_cm"] - actual_cm
)

print(scenarios.round(2).to_string(index=False))

scenarios.round(4).to_csv(
    OUTPUT_DIR / "experiment_policy_scenarios.csv",
    index=False
)


# =====================================================
# 8. WEEKLY CUSTOMER-LEVEL EXPERIMENT PANEL
# =====================================================

section("CREATING WEEKLY EXPERIMENT DATASET")

weekly_panel = con.execute("""
    WITH weeks AS (

        SELECT launch_week

        FROM range(1, 9) AS t(launch_week)

    ),

    weekly_activity AS (

        SELECT

            customer_id,

            launch_week,

            COUNT(*) AS night_orders,

            SUM(gmv) AS night_gmv,

            SUM(variable_cm) AS night_variable_cm

        FROM order_economics

        WHERE is_night = TRUE

        GROUP BY customer_id, launch_week

    )

    SELECT

        e.customer_id,

        e.experiment_group,

        w.launch_week,

        COALESCE(a.night_orders, 0)
            AS night_orders,

        COALESCE(a.night_gmv, 0)
            AS night_gmv,

        COALESCE(a.night_variable_cm, 0)
            AS night_variable_cm

    FROM experiment_assignment e

    CROSS JOIN weeks w

    LEFT JOIN weekly_activity a

        ON e.customer_id = a.customer_id

        AND w.launch_week = a.launch_week
""").df()

assert len(weekly_panel) == 42000 * 8

assert weekly_panel["night_orders"].sum() == 29343

print("Weekly customer records:", len(weekly_panel))


# =====================================================
# 9. WEEK-BY-WEEK TREATMENT EFFECTS
# =====================================================

section("WEEKLY EXPERIMENT PERFORMANCE")

weekly_results = []

for week in range(1, 9):

    week_data = weekly_panel.loc[
        weekly_panel["launch_week"] == week
    ]

    wt = week_data.loc[
        week_data["experiment_group"] == "free_delivery"
    ]

    wc = week_data.loc[
        week_data["experiment_group"] == "control"
    ]

    effect_week = compare_means(
        wt["night_orders"],
        wc["night_orders"]
    )

    rate_t = wt["night_orders"].mean()
    rate_c = wc["night_orders"].mean()

    if rate_c > 0 and rate_t > 0:

        log_ratio = np.log(rate_t / rate_c)

        relative_se = np.sqrt(

            wt["night_orders"].var(ddof=1)
            / (len(wt) * rate_t ** 2)

            +

            wc["night_orders"].var(ddof=1)
            / (len(wc) * rate_c ** 2)

        )

        critical = norm.ppf(0.975)

        relative_lift = 100 * (
            np.exp(log_ratio) - 1
        )

        lift_lower = 100 * (
            np.exp(log_ratio - critical * relative_se)
            - 1
        )

        lift_upper = 100 * (
            np.exp(log_ratio + critical * relative_se)
            - 1
        )

    else:

        relative_lift = np.nan
        lift_lower = np.nan
        lift_upper = np.nan

    weekly_results.append({

        "launch_week": week,

        "treatment_orders":
            wt["night_orders"].sum(),

        "control_orders":
            wc["night_orders"].sum(),

        "treatment_orders_per_user": rate_t,

        "control_orders_per_user": rate_c,

        "absolute_effect":
            effect_week["difference"],

        "relative_lift_pct": relative_lift,

        "lift_ci_95_lower": lift_lower,

        "lift_ci_95_upper": lift_upper,

        "p_value": effect_week["p_value"],

        "treatment_variable_cm_per_user":
            wt["night_variable_cm"].mean(),

        "control_variable_cm_per_user":
            wc["night_variable_cm"].mean()

    })

weekly_df = pd.DataFrame(weekly_results)

print(weekly_df.round(6).to_string(index=False))

weekly_df.to_csv(
    OUTPUT_DIR / "experiment_weekly_performance.csv",
    index=False
)


# =====================================================
# 10. FORMAL NOVELTY EFFECT TEST
# =====================================================

section("NOVELTY EFFECT: EARLY VS LATE EXPERIMENT")

weekly_panel["period"] = np.where(
    weekly_panel["launch_week"] <= 4,
    "early",
    "late"
)

customer_periods = (
    weekly_panel.groupby([
        "customer_id",
        "experiment_group",
        "period"
    ])["night_orders"]
    .mean()
    .unstack("period")
    .reset_index()
)

# Average weekly orders in weeks 5-8
# minus average weekly orders in weeks 1-4.
customer_periods["change"] = (
    customer_periods["late"]
    - customer_periods["early"]
)

early_late_summary = (
    customer_periods.groupby("experiment_group")[
        ["early", "late", "change"]
    ]
    .mean()
)

print(early_late_summary.round(6).to_string())

early_effect = (
    early_late_summary.loc["free_delivery", "early"]
    - early_late_summary.loc["control", "early"]
)

late_effect = (
    early_late_summary.loc["free_delivery", "late"]
    - early_late_summary.loc["control", "late"]
)

change_t = customer_periods.loc[
    customer_periods["experiment_group"] == "free_delivery",
    "change"
]

change_c = customer_periods.loc[
    customer_periods["experiment_group"] == "control",
    "change"
]

novelty_effect = compare_means(
    change_t,
    change_c
)

novelty_summary = pd.DataFrame([{

    "early_treatment_effect": early_effect,

    "late_treatment_effect": late_effect,

    "change_in_treatment_effect":
        novelty_effect["difference"],

    "ci_95_lower":
        novelty_effect["ci_95_lower"],

    "ci_95_upper":
        novelty_effect["ci_95_upper"],

    "p_value":
        novelty_effect["p_value"]

}])

print(
    novelty_summary.round(6).to_string(index=False)
)

novelty_summary.to_csv(
    OUTPUT_DIR / "experiment_novelty_effect.csv",
    index=False
)

if (
    novelty_effect["difference"] < 0
    and novelty_effect["p_value"] < ALPHA
):

    print(
        "Evidence that the treatment effect declined "
        "during the later weeks."
    )

elif novelty_effect["p_value"] < ALPHA:

    print(
        "Evidence that the treatment effect increased "
        "during the later weeks."
    )

else:

    print(
        "No statistically conclusive change "
        "in the treatment effect."
    )


# =====================================================
# 11. DAYTIME FINANCIAL SPILLOVER
# =====================================================

section("DAYTIME SPILLOVER AND TOTAL CONTRIBUTION")

spillover_results = []

for metric in ["day_orders", "day_variable_cm"]:

    comparison = compare_means(
        treatment[metric],
        control[metric]
    )

    spillover_results.append({

        "metric": metric,

        "treatment_mean":
            treatment[metric].mean(),

        "control_mean":
            control[metric].mean(),

        **comparison

    })

combined_t = (
    treatment["night_variable_cm"]
    + treatment["day_variable_cm"]
)

combined_c = (
    control["night_variable_cm"]
    + control["day_variable_cm"]
)

combined_effect = compare_means(
    combined_t,
    combined_c
)

spillover_results.append({

    "metric": "Combined day and night variable CM",

    "treatment_mean": combined_t.mean(),

    "control_mean": combined_c.mean(),

    **combined_effect

})

spillover_df = pd.DataFrame(spillover_results)

print(spillover_df.round(6).to_string(index=False))

spillover_df.to_csv(
    OUTPUT_DIR / "experiment_daytime_spillover.csv",
    index=False
)


# =====================================================
# 12. SAVE WEEKLY PANEL AND CLOSE
# =====================================================

weekly_panel.to_parquet(
    PROCESSED_DIR / "experiment_weekly_panel.parquet",
    index=False
)

con.close()

print("\n" + "=" * 70)

print("EXPERIMENT FINANCIAL IMPACT ANALYSIS COMPLETED")

print("=" * 70)
