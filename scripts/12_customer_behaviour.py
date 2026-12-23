from pathlib import Path
import json

import duckdb
import pandas as pd
import numpy as np

from scipy import stats
import statsmodels.formula.api as smf


# ==========================================================
# PROJECT CONFIGURATION
# ==========================================================

ROOT = Path(__file__).resolve().parents[1]

DB_PATH = ROOT / "data" / "processed" / "zippto.duckdb"

SQL_PATH = ROOT / "sql" / "customer_behaviour.sql"

OUTPUT_DIR = ROOT / "outputs" / "customer_behaviour"

DASHBOARD_DIR = ROOT / "dashboard" / "data"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


def print_section(title):

    print("\n" + "=" * 70)
    print(title)
    print("=" * 70)


def export_csv(df, filename):

    df.to_csv(
        OUTPUT_DIR / filename,
        index=False
    )

    df.to_csv(
        DASHBOARD_DIR / filename,
        index=False
    )


# ==========================================================
# 1. BUILD CUSTOMER-LEVEL DATASET
# ==========================================================

print_section("BUILDING CUSTOMER BEHAVIOUR DATASET")

con = duckdb.connect(
    str(DB_PATH),
    read_only=True
)

query = SQL_PATH.read_text(
    encoding="utf-8"
)

customers = con.execute(
    query
).fetchdf()

con.close()

customers["cohort"] = np.where(

    customers["night_adopter"] == 1,

    "Night adopters",

    "Non-adopters"

)

customers["day_order_change"] = (

    customers["post_day_orders"]

    - customers["pre_day_orders"]

)

customers["pre_active"] = (

    customers["pre_day_orders"] > 0

).astype(int)

customers["post_day_active"] = (

    customers["post_day_orders"] > 0

).astype(int)

print(
    f"Total assigned customers: "
    f"{len(customers):,}"
)

print("\nCustomer cohort distribution:")

print(
    customers["cohort"].value_counts()
)


# ==========================================================
# 2. VALIDATE CUSTOMER DATASET
# ==========================================================

print_section("VALIDATING CUSTOMER DATASET")

assert len(customers) == 42000

assert customers["customer_id"].is_unique

assert customers["night_adopter"].sum() == 8968

assert customers["pre_day_orders"].sum() == 143255

assert customers["post_day_orders"].sum() == 144383

assert customers["post_night_orders"].sum() == 29343

assert customers[
    [
        "pre_day_orders",

        "post_day_orders",

        "post_night_orders"
    ]
].notna().all().all()

print("Customer counts reconciled.")

print("Pre-launch day orders reconciled.")

print("Post-launch day orders reconciled.")

print("Post-launch night orders reconciled.")


# ==========================================================
# 3. CUSTOMER COHORT SUMMARY FUNCTION
# ==========================================================

def cohort_summary(data):

    records = []

    for cohort, group in data.groupby("cohort"):

        pre_average = group[
            "pre_day_orders"
        ].mean()

        post_average = group[
            "post_day_orders"
        ].mean()

        relative_change = (

            (
                post_average / pre_average - 1
            ) * 100

            if pre_average > 0

            else np.nan

        )

        records.append({

            "cohort": cohort,

            "customers": len(group),

            "pre_day_orders": group[
                "pre_day_orders"
            ].sum(),

            "post_day_orders": group[
                "post_day_orders"
            ].sum(),

            "night_orders": group[
                "post_night_orders"
            ].sum(),

            "pre_day_orders_per_user": pre_average,

            "post_day_orders_per_user": post_average,

            "absolute_change": group[
                "day_order_change"
            ].mean(),

            "relative_change_pct": relative_change,

            "pre_active_rate_pct": (

                group["pre_active"].mean() * 100

            ),

            "post_day_active_rate_pct": (

                group["post_day_active"].mean() * 100

            )

        })

    return pd.DataFrame(records)


# ==========================================================
# 4. OVERALL COHORT COMPARISON
# ==========================================================

print_section("OVERALL CUSTOMER COHORT COMPARISON")

overall_summary = cohort_summary(
    customers
)

print(

    overall_summary.round(4).to_string(
        index=False
    )

)

export_csv(

    overall_summary,

    "customer_cohort_summary.csv"

)


# ==========================================================
# 5. CITY-WISE CUSTOMER BEHAVIOUR
# ==========================================================

print_section("CITY-WISE CUSTOMER BEHAVIOUR")

city_records = []

for city, group in customers.groupby("city"):

    result = cohort_summary(
        group
    )

    result.insert(
        0,
        "city",
        city
    )

    city_records.append(
        result
    )

city_summary = pd.concat(

    city_records,

    ignore_index=True

)

print(

    city_summary[
        [
            "city",

            "cohort",

            "customers",

            "pre_day_orders_per_user",

            "post_day_orders_per_user",

            "absolute_change",

            "relative_change_pct"
        ]
    ].round(4).to_string(index=False)

)

export_csv(

    city_summary,

    "customer_city_behaviour.csv"

)


# ==========================================================
# 6. EXPERIMENT GROUP SEGMENTATION
# ==========================================================

print_section("BEHAVIOUR BY EXPERIMENT GROUP")

experiment_records = []

for experiment_group, group in customers.groupby(
    "experiment_group"
):

    result = cohort_summary(group)

    result.insert(

        0,

        "experiment_group",

        experiment_group

    )

    experiment_records.append(
        result
    )

experiment_summary = pd.concat(

    experiment_records,

    ignore_index=True

)

print(

    experiment_summary[
        [
            "experiment_group",

            "cohort",

            "customers",

            "pre_day_orders_per_user",

            "post_day_orders_per_user",

            "absolute_change"
        ]
    ].round(4).to_string(index=False)

)

export_csv(

    experiment_summary,

    "customer_experiment_behaviour.csv"

)


# ==========================================================
# 7. STATISTICAL COMPARISON FUNCTION
# ==========================================================

def compare_groups(data, metric, population):

    adopters = data.loc[

        data["night_adopter"] == 1,

        metric

    ].to_numpy(dtype=float)

    non_adopters = data.loc[

        data["night_adopter"] == 0,

        metric

    ].to_numpy(dtype=float)

    n1 = len(adopters)

    n0 = len(non_adopters)

    assert n1 > 1 and n0 > 1

    mean1 = adopters.mean()

    mean0 = non_adopters.mean()

    difference = mean1 - mean0

    variance1 = adopters.var(ddof=1) / n1

    variance0 = non_adopters.var(ddof=1) / n0

    standard_error = np.sqrt(
        variance1 + variance0
    )

    df = (

        (variance1 + variance0) ** 2

        /

        (
            variance1 ** 2 / (n1 - 1)

            +

            variance0 ** 2 / (n0 - 1)
        )

    )

    critical_value = stats.t.ppf(
        0.975,
        df
    )

    lower = (

        difference

        - critical_value * standard_error

    )

    upper = (

        difference

        + critical_value * standard_error

    )

    test = stats.ttest_ind(

        adopters,

        non_adopters,

        equal_var=False

    )

    return {

        "population": population,

        "metric": metric,

        "adopter_mean": mean1,

        "non_adopter_mean": mean0,

        "difference": difference,

        "ci_95_lower": lower,

        "ci_95_upper": upper,

        "p_value": float(test.pvalue),

        "significant_5pct": bool(
            test.pvalue < 0.05
        )

    }


# ==========================================================
# 8. STATISTICAL SIGNIFICANCE ANALYSIS
# ==========================================================

print_section("STATISTICAL COMPARISON")

test_records = []

for metric in [

    "pre_day_orders",

    "post_day_orders",

    "day_order_change"

]:

    test_records.append(

        compare_groups(

            customers,

            metric,

            "All assigned customers"

        )

    )

tests = pd.DataFrame(
    test_records
)

print(

    tests.round(6).to_string(
        index=False
    )

)

export_csv(

    tests,

    "customer_behaviour_significance.csv"

)


# ==========================================================
# 9. BASELINE-ADJUSTED ANALYSIS
# ==========================================================

print_section("BASELINE-ADJUSTED ASSOCIATION")

model = smf.ols(

    formula=(

        "post_day_orders ~ night_adopter "

        "+ pre_day_orders "

        "+ C(city) "

        "+ C(experiment_group)"

    ),

    data=customers

).fit(

    cov_type="HC3"

)

coefficient = model.params[
    "night_adopter"
]

confidence_interval = model.conf_int().loc[
    "night_adopter"
]

p_value = model.pvalues[
    "night_adopter"
]

adjusted_results = pd.DataFrame([{

    "population": "All assigned customers",

    "model": "Baseline-adjusted OLS (HC3)",

    "adjusted_difference": coefficient,

    "ci_95_lower": confidence_interval.iloc[0],

    "ci_95_upper": confidence_interval.iloc[1],

    "p_value": p_value,

    "observations": int(model.nobs),

    "significant_5pct": p_value < 0.05

}])

print(

    adjusted_results.round(6).to_string(
        index=False
    )

)

export_csv(

    adjusted_results,

    "customer_behaviour_adjusted.csv"

)


# ==========================================================
# 10. ROBUSTNESS CHECK: PREVIOUSLY ACTIVE USERS
# ==========================================================

print_section("ROBUSTNESS CHECK: PRE-LAUNCH ACTIVE CUSTOMERS")

active = customers[

    customers["pre_active"] == 1

].copy()

print(
    f"Previously active customers: "
    f"{len(active):,}"
)

active_summary = cohort_summary(
    active
)

print(

    active_summary.round(4).to_string(
        index=False
    )

)

active_test = compare_groups(

    active,

    "day_order_change",

    "Pre-launch active customers"

)

print("\nChange in day orders:")

print(
    json.dumps(
        active_test,
        indent=4
    )
)

active_model = smf.ols(

    formula=(

        "post_day_orders ~ night_adopter "

        "+ pre_day_orders "

        "+ C(city) "

        "+ C(experiment_group)"

    ),

    data=active

).fit(cov_type="HC3")

active_ci = active_model.conf_int().loc[
    "night_adopter"
]

robustness = pd.DataFrame([{

    "population": "Pre-launch active customers",

    "adjusted_difference": active_model.params[
        "night_adopter"
    ],

    "ci_95_lower": active_ci.iloc[0],

    "ci_95_upper": active_ci.iloc[1],

    "p_value": active_model.pvalues[
        "night_adopter"
    ],

    "observations": int(active_model.nobs)

}])

export_csv(

    active_summary,

    "customer_active_cohort_summary.csv"

)

export_csv(

    pd.DataFrame([active_test]),

    "customer_behaviour_robustness.csv"

)

export_csv(

    robustness,

    "customer_active_adjusted.csv"

)


# ==========================================================
# 11. CUSTOMER SEGMENT CLASSIFICATION
# ==========================================================

print_section("CUSTOMER LIFESTYLE SEGMENTS")

customers["customer_segment"] = np.select(

    [

        (

            (customers["post_day_orders"] > 0)

            &

            (customers["post_night_orders"] > 0)

        ),

        customers["post_night_orders"] > 0,

        customers["post_day_orders"] > 0

    ],

    [

        "Day and night",

        "Night only",

        "Day only"

    ],

    default="Inactive"

)

segments = (

    customers.groupby("customer_segment")

    .size()

    .reset_index(name="customers")

    .sort_values(
        "customers",
        ascending=False
    )

)

segments["share_pct"] = (

    segments["customers"]

    / len(customers)

    * 100

)

print(

    segments.round(2).to_string(
        index=False
    )

)

export_csv(

    segments,

    "customer_lifestyle_segments.csv"

)


# ==========================================================
# 12. FINAL BUSINESS INSIGHT
# ==========================================================

print_section("FINAL CUSTOMER BEHAVIOUR INSIGHTS")

adopters = overall_summary[

    overall_summary["cohort"] == "Night adopters"

].iloc[0]

non_adopters = overall_summary[

    overall_summary["cohort"] == "Non-adopters"

].iloc[0]

change_test = tests[

    tests["metric"] == "day_order_change"

].iloc[0]

summary = {

    "total_customers": int(len(customers)),

    "night_adopters": int(
        adopters["customers"]
    ),

    "non_adopters": int(
        non_adopters["customers"]
    ),

    "night_adoption_rate_pct": float(

        customers["night_adopter"].mean() * 100

    ),

    "adopter_pre_day_orders_per_user": float(

        adopters["pre_day_orders_per_user"]

    ),

    "adopter_post_day_orders_per_user": float(

        adopters["post_day_orders_per_user"]

    ),

    "non_adopter_pre_day_orders_per_user": float(

        non_adopters["pre_day_orders_per_user"]

    ),

    "non_adopter_post_day_orders_per_user": float(

        non_adopters["post_day_orders_per_user"]

    ),

    "adopter_day_order_change": float(

        adopters["absolute_change"]

    ),

    "non_adopter_day_order_change": float(

        non_adopters["absolute_change"]

    ),

    "change_difference": float(

        change_test["difference"]

    ),

    "change_difference_ci_95": [

        float(change_test["ci_95_lower"]),

        float(change_test["ci_95_upper"])

    ],

    "change_difference_p_value": float(

        change_test["p_value"]

    ),

    "adjusted_difference": float(coefficient),

    "adjusted_ci_95": [

        float(confidence_interval.iloc[0]),

        float(confidence_interval.iloc[1])

    ],

    "adjusted_p_value": float(p_value),

    "interpretation": (

        "Observational association, not a causal estimate."

    )

}

for directory in [

    OUTPUT_DIR,

    DASHBOARD_DIR

]:

    with open(

        directory / "customer_behaviour_summary.json",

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

print_section("CUSTOMER BEHAVIOUR ANALYSIS COMPLETED")