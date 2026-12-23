from pathlib import Path
import json

import numpy as np
import pandas as pd


# ==========================================================
# PROJECT CONFIGURATION
# ==========================================================

ROOT = Path(__file__).resolve().parents[1]

DASHBOARD_DATA = ROOT / "dashboard" / "data"

OUTPUT_DIR = ROOT / "outputs" / "forecasting"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

LAUNCH_DATE = pd.Timestamp("2026-09-28")

HISTORY_DAYS = 56

FORECAST_DAYS = 28

BACKTEST_HORIZON = 7

MIN_TRAIN_DAYS = 28

BOOTSTRAP_SAMPLES = 2000

RANDOM_SEED = 42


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
        DASHBOARD_DATA / filename,
        index=False
    )


# ==========================================================
# 1. LOAD HISTORICAL NIGHT DEMAND
# ==========================================================

print_section("LOADING HISTORICAL NIGHT DEMAND")

facts = pd.read_parquet(
    DASHBOARD_DATA / "dashboard_facts.parquet"
)

night = facts[
    facts["hour_band"] == "Night"
].copy()

night["order_date"] = pd.to_datetime(
    night["order_date"]
).dt.normalize()

cities = sorted(
    night["city"].unique().tolist()
)

historical_dates = pd.date_range(
    start=LAUNCH_DATE,
    periods=HISTORY_DAYS,
    freq="D"
)

daily = (
    night.groupby(
        ["order_date", "city"]
    )["total_orders"]
    .sum()
    .unstack(fill_value=0)
    .reindex(
        index=historical_dates,
        columns=cities,
        fill_value=0
    )
    .fillna(0)
)

assert daily.values.sum() == 29343, (
    "Historical night order count does not reconcile."
)

assert len(daily) == 56

assert len(cities) == 4

print(f"Historical days: {len(daily)}")

print(f"Cities: {len(cities)}")

print(
    f"Historical night orders: "
    f"{daily.values.sum():,.0f}"
)

print("\nNight orders by city:")

print(daily.sum())

print(
    f"\nHistorical period: "
    f"{daily.index.min().date()} to "
    f"{daily.index.max().date()}"
)


# ==========================================================
# 2. DEFINE FORECASTING MODELS
# ==========================================================

def moving_average(train, horizon):

    average = train[-7:].mean(axis=0)

    return np.tile(
        average,
        (horizon, 1)
    )


def seasonal_naive(train, horizon):

    last_week = train[-7:]

    repetitions = int(
        np.ceil(horizon / 7)
    )

    return np.tile(
        last_week,
        (repetitions, 1)
    )[:horizon]


def weekday_average(train, horizon):

    recent = train[-28:]

    weekday_pattern = recent.reshape(
        4,
        7,
        train.shape[1]
    ).mean(axis=0)

    repetitions = int(
        np.ceil(horizon / 7)
    )

    return np.tile(
        weekday_pattern,
        (repetitions, 1)
    )[:horizon]


MODELS = {

    "Moving Average": moving_average,

    "Seasonal Naive": seasonal_naive,

    "Weekday Average": weekday_average

}


# ==========================================================
# 3. EVALUATION METRICS
# ==========================================================

def calculate_metrics(actual, predicted):

    errors = actual - predicted

    mae = np.mean(
        np.abs(errors)
    )

    rmse = np.sqrt(
        np.mean(errors ** 2)
    )

    wape = (
        np.abs(errors).sum()
        / actual.sum()
        * 100
        if actual.sum() > 0
        else np.nan
    )

    bias = np.mean(
        predicted - actual
    )

    return {

        "mae": float(mae),

        "rmse": float(rmse),

        "wape_pct": float(wape),

        "mean_bias": float(bias)

    }


# ==========================================================
# 4. WALK-FORWARD BACKTESTING
# ==========================================================

print_section("WALK-FORWARD MODEL BACKTESTING")

values = daily.to_numpy(dtype=float)

backtest_records = []

residual_blocks = {
    name: []
    for name in MODELS
}

for model_name, model in MODELS.items():

    print(f"\nEvaluating: {model_name}")

    for train_end in range(
        MIN_TRAIN_DAYS,
        len(daily) - BACKTEST_HORIZON + 1,
        7
    ):

        train = values[:train_end]

        actual = values[
            train_end:
            train_end + BACKTEST_HORIZON
        ]

        predicted = np.maximum(
            model(train, BACKTEST_HORIZON),
            0
        )

        residual_blocks[model_name].append(
            actual - predicted
        )

        fold_metrics = calculate_metrics(
            actual,
            predicted
        )

        print(
            f"Training days: {train_end} | "
            f"Validation MAE: "
            f"{fold_metrics['mae']:.2f}"
        )

        for day_index in range(
            BACKTEST_HORIZON
        ):

            date = daily.index[
                train_end + day_index
            ]

            for city_index, city in enumerate(cities):

                actual_value = actual[
                    day_index,
                    city_index
                ]

                forecast_value = predicted[
                    day_index,
                    city_index
                ]

                backtest_records.append({

                    "model": model_name,

                    "date": date,

                    "city": city,

                    "training_days": train_end,

                    "actual_orders": actual_value,

                    "predicted_orders": forecast_value,

                    "error": (
                        actual_value - forecast_value
                    )

                })

backtest = pd.DataFrame(
    backtest_records
)

export_csv(
    backtest,
    "forecast_backtest.csv"
)


# ==========================================================
# 5. COMPARE AND SELECT MODELS
# ==========================================================

print_section("FORECAST MODEL COMPARISON")

model_results = []

city_results = []

for model_name in MODELS:

    model_data = backtest[
        backtest["model"] == model_name
    ]

    metrics = calculate_metrics(

        model_data[
            "actual_orders"
        ].to_numpy(),

        model_data[
            "predicted_orders"
        ].to_numpy()

    )

    model_results.append({

        "model": model_name,

        **metrics

    })

    for city in cities:

        city_data = model_data[
            model_data["city"] == city
        ]

        metrics = calculate_metrics(

            city_data[
                "actual_orders"
            ].to_numpy(),

            city_data[
                "predicted_orders"
            ].to_numpy()

        )

        city_results.append({

            "model": model_name,

            "city": city,

            **metrics

        })

    overall = (
        model_data.groupby("date")[
            [
                "actual_orders",
                "predicted_orders"
            ]
        ]
        .sum()
    )

    metrics = calculate_metrics(

        overall[
            "actual_orders"
        ].to_numpy(),

        overall[
            "predicted_orders"
        ].to_numpy()

    )

    city_results.append({

        "model": model_name,

        "city": "All cities",

        **metrics

    })

model_comparison = pd.DataFrame(
    model_results
).sort_values("mae")

model_comparison["rank"] = range(
    1,
    len(model_comparison) + 1
)

best_model = model_comparison.iloc[0][
    "model"
]

export_csv(
    model_comparison,
    "forecast_model_comparison.csv"
)

export_csv(
    pd.DataFrame(city_results),
    "forecast_city_model_metrics.csv"
)

print(
    model_comparison.round(3).to_string(
        index=False
    )
)

print(
    f"\nSelected model: {best_model}"
)


# ==========================================================
# 6. GENERATE FOUR-WEEK POINT FORECAST
# ==========================================================

print_section("GENERATING FOUR-WEEK DEMAND FORECAST")

future_dates = pd.date_range(

    start=daily.index.max()
    + pd.Timedelta(days=1),

    periods=FORECAST_DAYS,

    freq="D"

)

point_forecast = np.maximum(

    MODELS[best_model](
        values,
        FORECAST_DAYS
    ),

    0

)

print(
    f"Forecast start: "
    f"{future_dates.min().date()}"
)

print(
    f"Forecast end: "
    f"{future_dates.max().date()}"
)

print(
    f"Projected night orders: "
    f"{point_forecast.sum():,.0f}"
)


# ==========================================================
# 7. BOOTSTRAP FORECAST UNCERTAINTY
# ==========================================================

print_section("ESTIMATING FORECAST UNCERTAINTY")

rng = np.random.default_rng(
    RANDOM_SEED
)

blocks = np.stack(
    residual_blocks[best_model]
)

# Centre historical validation errors by city.
# Preserve within-week and cross-city correlations.

blocks = blocks - blocks.mean(
    axis=(0, 1),
    keepdims=True
)

forecast_weeks = FORECAST_DAYS // 7

simulation_paths = np.empty(

    (
        BOOTSTRAP_SAMPLES,

        FORECAST_DAYS,

        len(cities)
    )

)

for sample in range(BOOTSTRAP_SAMPLES):

    block_indices = rng.integers(

        low=0,

        high=len(blocks),

        size=forecast_weeks

    )

    sampled_errors = np.concatenate(

        blocks[block_indices],

        axis=0

    )

    simulation_paths[sample] = np.maximum(

        point_forecast + sampled_errors,

        0

    )

print(
    f"Historical validation blocks: {len(blocks)}"
)

print(
    f"Simulated forecast paths: "
    f"{BOOTSTRAP_SAMPLES:,}"
)

print(
    "Calculated approximate 95% "
    "bootstrap prediction ranges."
)


# ==========================================================
# 8. DAILY FORECAST EXPORT
# ==========================================================

daily_records = []

history_records = []

weekly_records = []

financial_records = []

for city_index, city in enumerate(
    cities + ["All cities"]
):

    if city == "All cities":

        point = point_forecast.sum(
            axis=1
        )

        simulations = simulation_paths.sum(
            axis=2
        )

        history = daily.sum(
            axis=1
        ).to_numpy()

        city_facts = night

    else:

        point = point_forecast[
            :,
            city_index
        ]

        simulations = simulation_paths[
            :,
            :,
            city_index
        ]

        history = daily[city].to_numpy()

        city_facts = night[
            night["city"] == city
        ]

    lower = np.quantile(
        simulations,
        0.025,
        axis=0
    )

    upper = np.quantile(
        simulations,
        0.975,
        axis=0
    )

    for i, date in enumerate(
        historical_dates
    ):

        history_records.append({

            "date": date,

            "city": city,

            "actual_orders": history[i]

        })

    for i, date in enumerate(
        future_dates
    ):

        daily_records.append({

            "date": date,

            "city": city,

            "forecast_week": 9 + i // 7,

            "predicted_orders": point[i],

            "lower_95": lower[i],

            "upper_95": upper[i],

            "model": best_model

        })

    # ------------------------------------------------------
    # Financial assumptions
    # ------------------------------------------------------

    historical_orders = (
        city_facts["total_orders"].sum()
    )

    variable_cm_per_order = (

        city_facts["variable_cm"].sum()

        / historical_orders

    )

    fixed_cost_per_week = (

        city_facts["fixed_store_cost"].sum()

        / 8

    )

    historical_aov = (

        city_facts["gross_gmv"].sum()

        / historical_orders

    )

    break_even_orders = (

        np.ceil(
            fixed_cost_per_week
            / variable_cm_per_order
        )

        if variable_cm_per_order > 0

        else np.nan

    )

    # ------------------------------------------------------
    # Weekly forecast and financial projections
    # ------------------------------------------------------

    for week in range(forecast_weeks):

        start = week * 7

        end = start + 7

        forecast_orders = point[
            start:end
        ].sum()

        simulated_week = simulations[
            :,
            start:end
        ].sum(axis=1)

        projected_cm = (

            forecast_orders
            * variable_cm_per_order

            - fixed_cost_per_week

        )

        weekly_records.append({

            "forecast_week": week + 9,

            "week_start": future_dates[start],

            "city": city,

            "predicted_orders": forecast_orders,

            "lower_95": np.quantile(
                simulated_week,
                0.025
            ),

            "upper_95": np.quantile(
                simulated_week,
                0.975
            ),

            "model": best_model

        })

        financial_records.append({

            "forecast_week": week + 9,

            "week_start": future_dates[start],

            "city": city,

            "projected_orders": forecast_orders,

            "projected_gmv": (
                forecast_orders * historical_aov
            ),

            "variable_cm_per_order": (
                variable_cm_per_order
            ),

            "fixed_store_cost": (
                fixed_cost_per_week
            ),

            "projected_contribution_margin": (
                projected_cm
            ),

            "projected_cm_per_order": (

                projected_cm / forecast_orders

                if forecast_orders > 0

                else np.nan

            ),

            "break_even_orders": break_even_orders,

            "break_even_gap": (

                max(
                    0,
                    break_even_orders - forecast_orders
                )

                if np.isfinite(break_even_orders)

                else np.nan

            )

        })


# ==========================================================
# 9. CREATE OUTPUT DATASETS
# ==========================================================

historical_df = pd.DataFrame(
    history_records
)

daily_forecast_df = pd.DataFrame(
    daily_records
)

weekly_forecast_df = pd.DataFrame(
    weekly_records
)

financial_df = pd.DataFrame(
    financial_records
)

# Reconcile all-city financial projections with city totals.

city_financial = financial_df[
    financial_df["city"] != "All cities"
]

for week in range(9, 13):

    subset = city_financial[
        city_financial["forecast_week"] == week
    ]

    mask = (

        (financial_df["city"] == "All cities")

        &

        (financial_df["forecast_week"] == week)

    )

    total_orders = subset[
        "projected_orders"
    ].sum()

    total_gmv = subset[
        "projected_gmv"
    ].sum()

    total_cm = subset[
        "projected_contribution_margin"
    ].sum()

    total_fixed = subset[
        "fixed_store_cost"
    ].sum()

    blended_variable_cm = (

        (total_cm + total_fixed)

        / total_orders

        if total_orders > 0

        else np.nan

    )

    pooled_break_even = (

        np.ceil(total_fixed / blended_variable_cm)

        if blended_variable_cm > 0

        else np.nan

    )

    financial_df.loc[
        mask,
        [
            "projected_orders",

            "projected_gmv",

            "variable_cm_per_order",

            "fixed_store_cost",

            "projected_contribution_margin",

            "projected_cm_per_order",

            "break_even_orders",

            "break_even_gap"
        ]
    ] = [

        total_orders,

        total_gmv,

        blended_variable_cm,

        total_fixed,

        total_cm,

        total_cm / total_orders
        if total_orders > 0 else np.nan,

        pooled_break_even,

        max(0, pooled_break_even - total_orders)
        if np.isfinite(pooled_break_even) else np.nan

    ]

export_csv(
    historical_df,
    "forecast_historical_daily.csv"
)

export_csv(
    daily_forecast_df,
    "forecast_daily.csv"
)

export_csv(
    weekly_forecast_df,
    "forecast_weekly.csv"
)

export_csv(
    financial_df,
    "forecast_financial_projections.csv"
)


# ==========================================================
# 10. DISPLAY FORECAST RESULTS
# ==========================================================

print_section("WEEKLY NIGHT DEMAND FORECAST")

overall_forecast = weekly_forecast_df[
    weekly_forecast_df["city"] == "All cities"
]

print(

    overall_forecast.round(2).to_string(
        index=False
    )

)

print_section("FOUR-WEEK CITY DEMAND FORECAST")

city_summary = (

    weekly_forecast_df[
        weekly_forecast_df["city"] != "All cities"
    ]

    .groupby("city")["predicted_orders"]

    .sum()

    .reset_index()

    .sort_values(
        "predicted_orders",
        ascending=False
    )

)

print(
    city_summary.round(2).to_string(
        index=False
    )
)

print_section("FORECAST FINANCIAL OUTLOOK")

overall_financial = financial_df[
    financial_df["city"] == "All cities"
]

print(

    overall_financial[
        [
            "forecast_week",

            "projected_orders",

            "projected_gmv",

            "projected_contribution_margin",

            "projected_cm_per_order",

            "break_even_orders",

            "break_even_gap"
        ]
    ].round(2).to_string(index=False)

)


# ==========================================================
# 11. FINAL SUMMARY AND VALIDATION
# ==========================================================

print_section("VALIDATING FORECAST OUTPUTS")

assert len(daily_forecast_df) == 140

assert len(weekly_forecast_df) == 20

assert len(financial_df) == 20

assert (
    daily_forecast_df["predicted_orders"] >= 0
).all()

assert (

    daily_forecast_df["upper_95"]
    >= daily_forecast_df["lower_95"]

).all()

assert np.isclose(

    daily_forecast_df[
        daily_forecast_df["city"] == "All cities"
    ]["predicted_orders"].sum(),

    daily_forecast_df[
        daily_forecast_df["city"] != "All cities"
    ]["predicted_orders"].sum()

)

assert np.isclose(

    overall_financial[
        "projected_contribution_margin"
    ].sum(),

    city_financial[
        "projected_contribution_margin"
    ].sum()

)

summary = {

    "selected_model": best_model,

    "historical_days": HISTORY_DAYS,

    "historical_night_orders": int(
        daily.values.sum()
    ),

    "forecast_days": FORECAST_DAYS,

    "forecast_start": str(
        future_dates.min().date()
    ),

    "forecast_end": str(
        future_dates.max().date()
    ),

    "projected_night_orders": float(
        point_forecast.sum()
    ),

    "historical_weekly_average": float(
        daily.values.sum() / 8
    ),

    "projected_weekly_average": float(
        point_forecast.sum() / 4
    ),

    "projected_total_gmv": float(
        overall_financial[
            "projected_gmv"
        ].sum()
    ),

    "projected_total_contribution_margin": float(
        overall_financial[
            "projected_contribution_margin"
        ].sum()
    ),

    "validation_mae": float(
        model_comparison.iloc[0]["mae"]
    ),

    "validation_wape_pct": float(
        model_comparison.iloc[0]["wape_pct"]
    ),

    "bootstrap_samples": BOOTSTRAP_SAMPLES,

    "validation_folds": len(blocks),

    "uncertainty_method": (
        "Centred weekly residual block bootstrap"
    ),

    "validation_status": "PASSED"

}

for directory in [
    OUTPUT_DIR,
    DASHBOARD_DATA
]:

    with open(
        directory / "forecast_summary.json",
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

print("\nAll forecasting validation checks passed.")

print_section("DEMAND FORECASTING COMPLETED")