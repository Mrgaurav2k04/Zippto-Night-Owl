import re
import json

import pandas as pd
import numpy as np


CITIES = [

    "Bengaluru",

    "Mumbai",

    "Gurugram",

    "Hyderabad"

]


METRICS = {

    "orders": "Delivered orders",

    "gmv": "Gross GMV",

    "net_gmv": "Net GMV",

    "aov": "Average order value",

    "margin": "Contribution margin per order",

    "total_margin": "Total contribution margin",

    "repeat_rate": "Repeat customer rate",

    "on_time": "On-time delivery rate",

    "refund_rate": "Refund rate"

}


# ==========================================================
# HELPER FUNCTIONS
# ==========================================================

def format_money(value):

    return f"₹{value:,.2f}"


def safe_divide(numerator, denominator):

    if denominator == 0:

        return np.nan

    return numerator / denominator


def load_json(data_dir, filename):

    with open(

        data_dir / filename,

        encoding="utf-8"

    ) as file:

        return json.load(file)


def make_result(answer, evidence, source, scope):

    return {

        "answer": answer,

        "evidence": evidence,

        "source": source,

        "scope": scope

    }


def unsupported(message):

    return make_result(

        message,

        pd.DataFrame(),

        "No calculation performed",

        "Unsupported or ambiguous question"

    )


# ==========================================================
# QUESTION INTERPRETATION
# ==========================================================

def parse_question(question):

    q = question.lower().strip()

    q = q.replace("bangalore", "bengaluru")

    q = q.replace("gurgaon", "gurugram")
        # Normalise natural-language repeat-rate questions

    repeat_phrases = [

        "purchased twice or more",

        "ordered twice or more",

        "ordered at least twice",

        "purchased at least twice",

        "placed two or more orders",

        "repeat purchase rate"

    ]

    if any(
        phrase in q
        for phrase in repeat_phrases
    ):

        q += " repeat rate"
    cities = [

        city

        for city in CITIES

        if city.lower() in q

    ]

    weeks = [

        int(value)

        for value in re.findall(

            r"\bweek\s+(\d+)\b",

            q

        )

    ]

    # Forecast questions

    if any(word in q for word in [

        "forecast",

        "predict",

        "next four weeks",

        "next 4 weeks",

        "future demand"

    ]):

        return {

            "topic": "forecast",

            "cities": cities,

            "weeks": weeks

        }

    # Customer behaviour questions

    if any(word in q for word in [

        "daytime spillover",

        "daytime behaviour",

        "daytime behavior",

        "night customers order more",

        "night users order more",

        "night-only",

        "night only",

        "night adoption",

        "customer segments"

    ]):

        return {

            "topic": "customers",

            "cities": cities,

            "weeks": weeks

        }

    # Break-even questions

    if any(word in q for word in [

        "break-even",

        "break even",

        "breakeven"

    ]):

        return {

            "topic": "break_even",

            "cities": cities,

            "weeks": weeks

        }

    # Delivery policy scenarios

    if any(word in q for word in [

        "all customers pay",

        "all customers receive free",

        "policy scenario",

        "delivery policy",

        "remove free delivery"

    ]):

        return {

            "topic": "policy",

            "cities": cities,

            "weeks": weeks

        }

    # Experiment questions

    if any(word in q for word in [

        "a/b",

        "experiment",

        "novelty",

        "treatment effect",

        "conversion",

        "free delivery",

        "free-delivery"

    ]):

        return {

            "topic": "experiment",

            "cities": cities,

            "weeks": weeks

        }

    # Data quality questions

    if any(word in q for word in [

        "duplicate",

        "utc",

        "data quality",

        "cleaning",

        "raw rows",

        "test orders",

        "cleaned delivered"

    ]):

        return {

            "topic": "quality",

            "cities": cities,

            "weeks": weeks

        }

    # Default hour band: Night

    if (

        ("night" in q and "day" in q)

        or "both" in q

        or "overall" in q

        or "all orders" in q

    ):

        band = "Both"

    elif "day" in q:

        band = "Day"

    else:

        band = "Night"

    # KPI identification

    metric = None

    metric_patterns = [

        (
            "repeat_rate",

            ["repeat rate", "repeat customers"]
        ),

        (
            "on_time",

            ["on-time", "on time", "delivery performance"]
        ),

        (
            "refund_rate",

            ["refund rate", "refund percentage"]
        ),

        (
            "aov",

            ["aov", "average order value", "basket size"]
        ),

        (
            "total_margin",

            [
                "total contribution",
                "total margin",
                "total loss",
                "total profit"
            ]
        ),

        (
            "margin",

            [
                "margin",
                "profitable",
                "profitability",
                "loss"
            ]
        ),

        (
            "net_gmv",

            ["net gmv"]
        ),

        (
            "gmv",

            ["gmv", "merchandise value"]
        ),

        (
            "orders",

            ["orders", "order volume", "demand"]
        )

    ]

    for name, keywords in metric_patterns:

        if any(word in q for word in keywords):

            metric = name

            break

    if metric is None:

        return {

            "topic": "unknown"

        }

    group_by_city = (

        "which city" in q

        or "by city" in q

        or "compare cities" in q

        or len(cities) > 1

    )

    ascending = any(word in q for word in [

        "worst",

        "lowest",

        "least",

        "most negative"

    ])

    return {

        "topic": "kpi",

        "metric": metric,

        "cities": cities,

        "band": band,

        "weeks": weeks,

        "group_by_city": group_by_city,

        "ascending": ascending

    }


# ==========================================================
# CALCULATE KPIs
# ==========================================================

def calculate_kpi(data, metric):

    orders = data["total_orders"].sum()

    gmv = data["gross_gmv"].sum()

    cm = data["contribution_margin"].sum()

    if metric == "orders":

        return orders

    if metric == "gmv":

        return gmv

    if metric == "net_gmv":

        return data["net_gmv"].sum()

    if metric == "aov":

        return safe_divide(
            gmv,
            orders
        )

    if metric == "margin":

        return safe_divide(
            cm,
            orders
        )

    if metric == "total_margin":

        return cm

    if metric == "on_time":

        return safe_divide(

            data["on_time_orders"].sum(),

            orders

        ) * 100

    if metric == "refund_rate":

        return safe_divide(

            data["refunds"].sum(),

            gmv

        ) * 100

    if metric == "repeat_rate":

        customer_orders = (

            data.groupby("customer_key")[
                "total_orders"
            ].sum()

        )

        customer_orders = customer_orders[
            customer_orders > 0
        ]

        return safe_divide(

            (customer_orders >= 2).sum(),

            len(customer_orders)

        ) * 100

    raise ValueError("Unsupported KPI")


def format_metric(value, metric):

    if pd.isna(value):

        return "Not available"

    if metric == "orders":

        return f"{value:,.0f}"

    if metric in [

        "repeat_rate",

        "on_time",

        "refund_rate"

    ]:

        return f"{value:.2f}%"

    return format_money(value)


# ==========================================================
# KPI QUESTION HANDLER
# ==========================================================

def answer_kpi(data_dir, request):

    data = pd.read_parquet(

        data_dir / "dashboard_facts.parquet"

    )

    metric = request["metric"]

    cities = request.get("cities", [])

    band = request.get("band", "Night")

    weeks = request.get("weeks", [])

    if metric not in METRICS:

        return unsupported("Unsupported metric.")

    if band not in ["Night", "Day", "Both"]:

        return unsupported("Unsupported hour band.")

    if any(city not in CITIES for city in cities):

        return unsupported("Unsupported city.")

    if any(week not in range(1, 9) for week in weeks):

        return unsupported(

            "Historical orders are available for "
            "launch weeks 1–8 only."

        )

    if cities:

        data = data[
            data["city"].isin(cities)
        ]

    if band != "Both":

        data = data[
            data["hour_band"] == band
        ]

    if weeks:

        data = data[
            data["launch_week"].isin(weeks)
        ]

    if data.empty:

        return unsupported(

            "No matching data is available."

        )

    city_scope = (

        ", ".join(cities)

        if cities else "All cities"

    )

    week_scope = (

        ", ".join(map(str, weeks))

        if weeks else "1–8"

    )

    scope = (

        f"{city_scope} | {band} orders | "

        f"Launch weeks {week_scope}"

    )

    if request.get("group_by_city", False):

        evidence = pd.DataFrame([

            {

                "city": city,

                METRICS[metric]: calculate_kpi(
                    group,
                    metric
                ),

                "delivered_orders": group[
                    "total_orders"
                ].sum()

            }

            for city, group in data.groupby("city")

        ])

        evidence = evidence.sort_values(

            METRICS[metric],

            ascending=request.get(
                "ascending",
                False
            )

        ).reset_index(drop=True)

        first = evidence.iloc[0]

        answer = (

            f"**{first['city']}** ranks first "

            f"in the requested comparison, with "

            f"{METRICS[metric].lower()} of "

            f"**{format_metric(first[METRICS[metric]], metric)}**."

        )

    else:

        value = calculate_kpi(

            data,

            metric

        )

        answer = (

            f"The {METRICS[metric].lower()} is "

            f"**{format_metric(value, metric)}**."

        )

        if metric in ["margin", "total_margin"]:

            if value < 0:

                answer += (

                    "\n\nThe selected segment "

                    "is contribution-margin negative."

                )

            elif value > 0:

                answer += (

                    "\n\nThe selected segment "

                    "is contribution-margin positive."

                )

        evidence = pd.DataFrame([{

            "metric": METRICS[metric],

            "value": value,

            "delivered_orders": data[
                "total_orders"
            ].sum(),

            "gross_gmv": data[
                "gross_gmv"
            ].sum(),

            "contribution_margin": data[
                "contribution_margin"
            ].sum()

        }])

    return make_result(

        answer,

        evidence,

        "dashboard_facts.parquet",

        scope

    )


# ==========================================================
# SPECIALISED BUSINESS QUESTIONS
# ==========================================================

def answer_request(data_dir, request):

    topic = request.get("topic")

    cities = request.get("cities", [])

    weeks = request.get("weeks", [])

    if any(city not in CITIES for city in cities):

        return unsupported("Unsupported city.")

    # ------------------------------------------------------
    # Historical KPIs
    # ------------------------------------------------------

    if topic == "kpi":

        return answer_kpi(

            data_dir,

            request

        )

    # ------------------------------------------------------
    # Demand Forecast
    # ------------------------------------------------------

    if topic == "forecast":

        forecast = pd.read_csv(

            data_dir / "forecast_financial_projections.csv"

        )

        selected = cities or ["All cities"]

        forecast = forecast[

            forecast["city"].isin(selected)

        ]

        if weeks:

            if any(

                week not in range(9, 13)

                for week in weeks

            ):

                return unsupported(

                    "Forecast weeks are numbered 9–12."

                )

            forecast = forecast[

                forecast["forecast_week"].isin(weeks)

            ]

        orders = forecast[
            "projected_orders"
        ].sum()

        margin = forecast[
            "projected_contribution_margin"
        ].sum()

        gmv = forecast[
            "projected_gmv"
        ].sum()

        result = (

            f"Projected night orders: **{orders:,.0f}**\n\n"

            f"Projected GMV: **{format_money(gmv)}**\n\n"

            f"Projected contribution margin: "

            f"**{format_money(margin)}**.\n\n"

            "Assumes historical city-level unit economics "

            "and unchanged operating conditions."

        )

        return make_result(

            result,

            forecast,

            "forecast_financial_projections.csv",

            f"{', '.join(selected)} | "

            f"Forecast weeks {weeks or '9–12'}"

        )

    # ------------------------------------------------------
    # Break-even analysis
    # ------------------------------------------------------

    if topic == "break_even":

        if weeks:

            return unsupported(

                "Break-even analysis uses the complete "

                "eight-week historical launch period."

            )

        data = pd.read_csv(

            data_dir / "break_even_analysis.csv"

        )

        if cities:

            data = data[

                data["city"].isin(cities)

            ]

        data = data.sort_values(

            "order_volume_gap"

        )

        closest = data.iloc[0]

        answer = (

            f"**{closest['city']}** is closest to "

            "break-even among the selected cities.\n\n"

            f"Current demand: "

            f"**{closest['avg_orders_per_store_night']:.2f}** "

            "orders per store-night.\n\n"

            f"Required demand: "

            f"**{closest['break_even_orders']:.0f}** "

            "orders per store-night."

        )

        return make_result(

            answer,

            data,

            "break_even_analysis.csv",

            "Observed post-launch night operations"

        )

    # ------------------------------------------------------
    # Full-cohort results
    # ------------------------------------------------------

    if cities or weeks:

        return unsupported(

            "This analysis is available for the full "

            "eight-week customer population. "

            "City or week-specific estimates are not "

            "supported for this question in local mode."

        )

    # ------------------------------------------------------
    # Randomised experiment
    # ------------------------------------------------------

    if topic == "experiment":

        groups = pd.read_csv(

            data_dir / "experiment_group_metrics.csv"

        )

        tests = pd.read_csv(

            data_dir / "experiment_significance_tests.csv"

        )

        control = groups[

            groups["experiment_group"] == "control"

        ].iloc[0]

        treatment = groups[

            groups["experiment_group"] == "free_delivery"

        ].iloc[0]

        lift = (

            treatment["night_orders_per_user"]

            / control["night_orders_per_user"]

            - 1

        ) * 100

        cm_difference = (

            treatment["variable_cm_per_user"]

            - control["variable_cm_per_user"]

        )

        answer = (

            f"Free delivery increased night order "

            f"frequency by **{lift:.2f}%**.\n\n"

            f"Control: "

            f"**{control['night_orders_per_user']:.4f}** "

            "orders per assigned user.\n\n"

            f"Free delivery: "

            f"**{treatment['night_orders_per_user']:.4f}** "

            "orders per assigned user.\n\n"

            f"Variable contribution changed by "

            f"**{format_money(cm_difference)} per user**.\n\n"

            "The frequency gain comes with reduced "

            "variable profitability."

        )

        return make_result(

            answer,

            tests,

            "experiment_group_metrics.csv; "

            "experiment_significance_tests.csv",

            "Randomised experiment | All assigned users"

        )

    # ------------------------------------------------------
    # Customer behaviour analysis
    # ------------------------------------------------------

    if topic == "customers":

        data = load_json(

            data_dir,

            "customer_behaviour_summary.json"

        )

        evidence = pd.read_csv(

            data_dir / "customer_cohort_summary.csv"

        )

        p = data["adjusted_p_value"]

        answer = (

            f"Night adoption rate: "

            f"**{data['night_adoption_rate_pct']:.2f}%**.\n\n"

            f"Night adopters: "

            f"**{data['night_adopters']:,}**.\n\n"

            f"Baseline-adjusted daytime order difference: "

            f"**{data['adjusted_difference']:+.4f}** "

            f"orders per customer (p = {p:.4f}).\n\n"

            +

            (

                "The adjusted association is not "

                "statistically significant at the 5% level."

                if p >= 0.05

                else

                "The adjusted association is statistically "

                "significant at the 5% level."

            )

            +

            "\n\nNight adoption is observational, "

            "so this is not a causal estimate."

        )

        return make_result(

            answer,

            evidence,

            "customer_behaviour_summary.json; "

            "customer_cohort_summary.csv",

            "Full assigned customer population"

        )

    # ------------------------------------------------------
    # Delivery policy scenarios
    # ------------------------------------------------------

    if topic == "policy":

        data = pd.read_csv(

            data_dir / "experiment_policy_scenarios.csv"

        ).sort_values(

            "expected_total_cm",

            ascending=False

        )

        best = data.iloc[0]

        answer = (

            f"The highest projected contribution "

            f"among the evaluated scenarios is "

            f"**{best['scenario']}**, with "

            f"**{format_money(best['expected_total_cm'])}**.\n\n"

            "These are scenario estimates, not "

            "guaranteed policy outcomes."

        )

        return make_result(

            answer,

            data,

            "experiment_policy_scenarios.csv",

            "Experiment-based policy scenarios"

        )

    # ------------------------------------------------------
    # Data quality
    # ------------------------------------------------------

    if topic == "quality":

        data = load_json(

            data_dir,

            "cleaning_summary.json"

        )

        report = pd.read_csv(

            data_dir / "data_quality_report.csv"

        )

        answer = (

            f"Raw order rows: **{data['raw_rows']:,}**.\n\n"

            f"Duplicates removed: "

            f"**{data['total_duplicates_removed']:,}**.\n\n"

            f"Raw UTC timestamps: "

            f"**{data['raw_utc_rows']:,}**.\n\n"

            f"Cleaned delivered orders: "

            f"**{data['cleaned_delivered_orders']:,}**."

        )

        return make_result(

            answer,

            report,

            "cleaning_summary.json; data_quality_report.csv",

            "Full 16-week raw dataset"

        )

    return unsupported(

        "I could not identify a supported analytical "

        "question. Try asking about night orders, "

        "contribution margin, AOV, repeat rate, "

        "the free-delivery experiment, forecasts, "

        "customer behaviour or break-even demand."

    )


# ==========================================================
# PUBLIC QUESTION-ANSWERING FUNCTION
# ==========================================================

def answer_question(data_dir, question):

    request = parse_question(question)

    result = answer_request(

        data_dir,

        request

    )

    result["request"] = request

    result["mode"] = "Local analytics"

    return result