
import duckdb
import pandas as pd
import numpy as np

from scipy.stats import ttest_ind, t, norm
from statsmodels.stats.proportion import proportions_ztest
from statsmodels.stats.multitest import multipletests
import statsmodels.formula.api as smf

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

results = []


def section(title):
    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


# =====================================================
# 2. CUSTOMER-LEVEL EXPERIMENT DATASET
# =====================================================

section("CREATING CUSTOMER-LEVEL EXPERIMENT DATASET")

con.execute("""
    CREATE OR REPLACE TABLE experiment_customer_metrics AS

    WITH night_activity AS (

        SELECT
            customer_id,

            COUNT(*) AS night_orders,

            SUM(gmv) AS night_gmv,

            SUM(net_gmv) AS night_net_gmv,

            SUM(discount) AS night_discounts,

            SUM(delivery_fee) AS night_delivery_fees,

            SUM(variable_cm) AS night_variable_cm,

            SUM(refund_adjusted_variable_cm)
                AS night_refund_adjusted_variable_cm

        FROM order_economics

        WHERE is_night = TRUE

        GROUP BY customer_id

    ),

    day_activity AS (

        SELECT
            customer_id,

            COUNT(*) AS day_orders,

            SUM(gmv) AS day_gmv,

            SUM(variable_cm) AS day_variable_cm

        FROM order_economics

        WHERE is_night = FALSE

        GROUP BY customer_id

    )

    SELECT

        b.*,

        COALESCE(n.night_orders, 0)
            AS night_orders,

        COALESCE(n.night_gmv, 0)
            AS night_gmv,

        COALESCE(n.night_net_gmv, 0)
            AS night_net_gmv,

        COALESCE(n.night_discounts, 0)
            AS night_discounts,

        COALESCE(n.night_delivery_fees, 0)
            AS night_delivery_fees,

        COALESCE(n.night_variable_cm, 0)
            AS night_variable_cm,

        COALESCE(
            n.night_refund_adjusted_variable_cm, 0
        ) AS night_refund_adjusted_variable_cm,

        COALESCE(d.day_orders, 0)
            AS day_orders,

        COALESCE(d.day_gmv, 0)
            AS day_gmv,

        COALESCE(d.day_variable_cm, 0)
            AS day_variable_cm,

        CASE
            WHEN COALESCE(n.night_orders, 0) > 0
            THEN 1
            ELSE 0
        END AS converted

    FROM experiment_baseline b

    LEFT JOIN night_activity n
        ON b.customer_id = n.customer_id

    LEFT JOIN day_activity d
        ON b.customer_id = d.customer_id
""")

customers = con.execute("""
    SELECT *
    FROM experiment_customer_metrics
""").df()

assert len(customers) == 42000
assert customers["customer_id"].is_unique
assert customers["night_orders"].sum() == 29343
assert customers["day_orders"].sum() == 144383
assert customers["converted"].sum() == 8968

print("Total assigned customers:", len(customers))

print(
    "Customers with night orders:",
    customers["converted"].sum()
)

print(
    "Customers with zero night orders:",
    (customers["night_orders"] == 0).sum()
)


# =====================================================
# 3. TREATMENT AND CONTROL GROUPS
# =====================================================

treatment = customers.loc[
    customers["experiment_group"] == "free_delivery"
].copy()

control = customers.loc[
    customers["experiment_group"] == "control"
].copy()

assert len(treatment) == 21098
assert len(control) == 20902


# =====================================================
# 4. DESCRIPTIVE GROUP METRICS
# =====================================================

section("EXPERIMENT GROUP PERFORMANCE")

summary = (
    customers.groupby("experiment_group")
    .agg(
        assigned_users=("customer_id", "count"),

        converted_users=("converted", "sum"),

        total_night_orders=("night_orders", "sum"),

        night_gmv=("night_gmv", "sum"),

        night_net_gmv=("night_net_gmv", "sum"),

        night_discounts=("night_discounts", "sum"),

        night_delivery_fees=(
            "night_delivery_fees", "sum"
        ),

        night_variable_cm=(
            "night_variable_cm", "sum"
        ),

        night_refund_adjusted_variable_cm=(
            "night_refund_adjusted_variable_cm", "sum"
        )
    )
    .reset_index()
)

summary["conversion_rate_pct"] = (
    100 * summary["converted_users"]
    / summary["assigned_users"]
)

summary["night_orders_per_user"] = (
    summary["total_night_orders"]
    / summary["assigned_users"]
)

summary["aov"] = (
    summary["night_gmv"]
    / summary["total_night_orders"]
)

summary["gmv_per_user"] = (
    summary["night_gmv"]
    / summary["assigned_users"]
)

summary["variable_cm_per_order"] = (
    summary["night_variable_cm"]
    / summary["total_night_orders"]
)

summary["variable_cm_per_user"] = (
    summary["night_variable_cm"]
    / summary["assigned_users"]
)

summary["refund_adjusted_variable_cm_per_user"] = (
    summary["night_refund_adjusted_variable_cm"]
    / summary["assigned_users"]
)

print(summary.round(4).to_string(index=False))

summary.round(6).to_csv(
    OUTPUT_DIR / "experiment_group_metrics.csv",
    index=False
)


# =====================================================
# 5. STATISTICAL RESULTS HELPER
# =====================================================

def record_result(
    metric,
    treatment_value,
    control_value,
    ci_lower,
    ci_upper,
    p_value,
    method
):

    difference = treatment_value - control_value

    relative_lift = (
        100 * difference / control_value
        if control_value != 0 else np.nan
    )

    result = {
        "metric": metric,
        "treatment": float(treatment_value),
        "control": float(control_value),
        "absolute_difference": float(difference),
        "relative_lift_pct": float(relative_lift),
        "ci_95_lower": float(ci_lower),
        "ci_95_upper": float(ci_upper),
        "p_value": float(p_value),
        "significant_5pct": bool(p_value < ALPHA),
        "method": method
    }

    results.append(result)

    print("\nMetric:", metric)
    print("Treatment:", round(treatment_value, 6))
    print("Control:", round(control_value, 6))
    print("Difference:", round(difference, 6))
    print("Relative lift (%):", round(relative_lift, 4))
    print(
        "95% CI for difference:",
        (round(ci_lower, 6), round(ci_upper, 6))
    )
    print("P-value:", f"{p_value:.8g}")


# =====================================================
# 6. CONVERSION RATE: TWO-PROPORTION Z-TEST
# =====================================================

section("CONVERSION RATE ANALYSIS")

n_t = len(treatment)
n_c = len(control)

converted_t = treatment["converted"].sum()
converted_c = control["converted"].sum()

p_t = converted_t / n_t
p_c = converted_c / n_c

z_stat, p_value = proportions_ztest(
    count=[converted_t, converted_c],
    nobs=[n_t, n_c]
)

difference = p_t - p_c

# Unpooled standard error for confidence interval
se = np.sqrt(
    p_t * (1 - p_t) / n_t
    + p_c * (1 - p_c) / n_c
)

critical = norm.ppf(1 - ALPHA / 2)

record_result(
    metric="Conversion rate (%)",

    treatment_value=100 * p_t,

    control_value=100 * p_c,

    ci_lower=100 * (difference - critical * se),

    ci_upper=100 * (difference + critical * se),

    p_value=p_value,

    method="Two-proportion Z-test"
)


# =====================================================
# 7. WELCH T-TEST FOR CUSTOMER-LEVEL METRICS
# =====================================================

def welch_test(column, metric_name):

    x = treatment[column].to_numpy(dtype=float)
    y = control[column].to_numpy(dtype=float)

    mean_x = x.mean()
    mean_y = y.mean()

    difference = mean_x - mean_y

    variance_x = x.var(ddof=1) / len(x)
    variance_y = y.var(ddof=1) / len(y)

    standard_error = np.sqrt(
        variance_x + variance_y
    )

    degrees_of_freedom = (
        (variance_x + variance_y) ** 2
        /
        (
            variance_x ** 2 / (len(x) - 1)
            + variance_y ** 2 / (len(y) - 1)
        )
    )

    critical_value = t.ppf(
        1 - ALPHA / 2,
        degrees_of_freedom
    )

    ci_lower = (
        difference - critical_value * standard_error
    )

    ci_upper = (
        difference + critical_value * standard_error
    )

    statistic, p_value = ttest_ind(
        x, y, equal_var=False
    )

    record_result(
        metric=metric_name,
        treatment_value=mean_x,
        control_value=mean_y,
        ci_lower=ci_lower,
        ci_upper=ci_upper,
        p_value=p_value,
        method="Welch t-test"
    )


section("ORDER FREQUENCY ANALYSIS")

welch_test(
    "night_orders",
    "Night orders per assigned user"
)


section("GMV AND VARIABLE CONTRIBUTION ANALYSIS")

welch_test(
    "night_gmv",
    "Night GMV per assigned user"
)

welch_test(
    "night_variable_cm",
    "Night variable CM per assigned user"
)

welch_test(
    "night_refund_adjusted_variable_cm",
    "Refund-adjusted variable CM per assigned user"
)


# =====================================================
# 8. AOV AND MARGIN PER ORDER
# CUSTOMER-LEVEL RATIO INFERENCE
# =====================================================

section("AVERAGE ORDER VALUE AND MARGIN PER ORDER")


def ratio_metric(
    group,
    numerator,
    denominator
):

    x = group[numerator].to_numpy(dtype=float)

    y = group[denominator].to_numpy(dtype=float)

    ratio = x.sum() / y.sum()

    # Delta-method linearisation:
    # preserves the customer as the statistical unit
    influence = (
        (x - ratio * y) / y.mean()
    )

    variance = (
        influence.var(ddof=1) / len(group)
    )

    return ratio, variance


def ratio_test(
    numerator,
    denominator,
    metric_name
):

    ratio_t, variance_t = ratio_metric(
        treatment,
        numerator,
        denominator
    )

    ratio_c, variance_c = ratio_metric(
        control,
        numerator,
        denominator
    )

    difference = ratio_t - ratio_c

    standard_error = np.sqrt(
        variance_t + variance_c
    )

    z_stat = difference / standard_error

    p_value = 2 * norm.sf(abs(z_stat))

    critical = norm.ppf(1 - ALPHA / 2)

    record_result(
        metric=metric_name,

        treatment_value=ratio_t,

        control_value=ratio_c,

        ci_lower=(
            difference - critical * standard_error
        ),

        ci_upper=(
            difference + critical * standard_error
        ),

        p_value=p_value,

        method="Customer-level delta method"
    )


ratio_test(
    "night_gmv",
    "night_orders",
    "Night average order value"
)

ratio_test(
    "night_variable_cm",
    "night_orders",
    "Night variable CM per order"
)


# =====================================================
# 9. CONFIDENCE INTERVAL FOR FREQUENCY LIFT
# =====================================================

section("RELATIVE ORDER FREQUENCY LIFT")

mean_t = treatment["night_orders"].mean()
mean_c = control["night_orders"].mean()

var_t = (
    treatment["night_orders"].var(ddof=1)
    / len(treatment)
)

var_c = (
    control["night_orders"].var(ddof=1)
    / len(control)
)

log_ratio = np.log(mean_t / mean_c)

log_se = np.sqrt(
    var_t / mean_t ** 2
    + var_c / mean_c ** 2
)

critical = norm.ppf(1 - ALPHA / 2)

lift = 100 * (
    np.exp(log_ratio) - 1
)

lift_lower = 100 * (
    np.exp(log_ratio - critical * log_se) - 1
)

lift_upper = 100 * (
    np.exp(log_ratio + critical * log_se) - 1
)

print("Relative lift (%):", round(lift, 4))

print(
    "95% CI for relative lift (%):",
    (round(lift_lower, 4), round(lift_upper, 4))
)

pd.DataFrame([{
    "relative_lift_pct": lift,
    "ci_95_lower_pct": lift_lower,
    "ci_95_upper_pct": lift_upper
}]).to_csv(
    OUTPUT_DIR / "experiment_frequency_lift_ci.csv",
    index=False
)


# =====================================================
# 10. MULTIPLE TESTING CORRECTION
# =====================================================

section("STATISTICAL SIGNIFICANCE SUMMARY")

results_df = pd.DataFrame(results)

rejected, adjusted_p, _, _ = multipletests(
    results_df["p_value"],
    alpha=ALPHA,
    method="holm"
)

results_df["holm_adjusted_p_value"] = adjusted_p

results_df["significant_after_holm"] = rejected

print(
    results_df.round(6).to_string(index=False)
)

results_df.to_csv(
    OUTPUT_DIR / "experiment_significance_tests.csv",
    index=False
)


# =====================================================
# 11. COVARIATE-ADJUSTED SENSITIVITY ANALYSIS
# =====================================================

section("BASELINE-ADJUSTED EXPERIMENT ANALYSIS")

customers["treatment"] = (
    customers["experiment_group"] == "free_delivery"
).astype(int)

adjusted_results = []

adjusted_metrics = [
    "converted",
    "night_orders",
    "night_gmv",
    "night_variable_cm"
]

for metric in adjusted_metrics:

    formula = (
        f"{metric} ~ treatment + pre_active "
        "+ pre_orders + C(city)"
    )

    model = smf.ols(
        formula=formula,
        data=customers
    ).fit(cov_type="HC3")

    effect = model.params["treatment"]

    confidence_interval = (
        model.conf_int().loc["treatment"]
    )

    p_value = model.pvalues["treatment"]

    unadjusted_effect = (
        treatment[metric].mean()
        - control[metric].mean()
    )

    scale = 100 if metric == "converted" else 1

    adjusted_results.append({

        "metric": metric,

        "unadjusted_effect":
            unadjusted_effect * scale,

        "adjusted_effect":
            effect * scale,

        "ci_95_lower":
            confidence_interval.iloc[0] * scale,

        "ci_95_upper":
            confidence_interval.iloc[1] * scale,

        "p_value": p_value,

        "significant": bool(p_value < ALPHA)
    })

adjusted_df = pd.DataFrame(adjusted_results)

print(adjusted_df.round(6).to_string(index=False))

adjusted_df.to_csv(
    OUTPUT_DIR / "experiment_adjusted_effects.csv",
    index=False
)


# =====================================================
# 12. EXPORT CUSTOMER-LEVEL DATA
# =====================================================

customers.to_parquet(
    PROCESSED_DIR / "experiment_customer_metrics.parquet",
    index=False
)

con.close()

print("\n" + "=" * 70)
print("EXPERIMENT EFFECTIVENESS ANALYSIS COMPLETED")
print("=" * 70)
