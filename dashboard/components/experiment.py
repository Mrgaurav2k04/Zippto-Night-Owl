
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go


LIME = "#C9F755"
GREEN = "#22C55E"
PURPLE = "#A78BFA"
CORAL = "#FB7185"
BLUE = "#60A5FA"
GREY = "#64748B"


@st.cache_data
def load_experiment_files(data_dir):

    filenames = {

        "groups": "experiment_group_metrics.csv",

        "tests": "experiment_significance_tests.csv",

        "adjusted": "experiment_adjusted_effects.csv",

        "weekly": "experiment_weekly_performance.csv",

        "novelty": "experiment_novelty_effect.csv",

        "validation": "experiment_validation_tests.csv",

        "smd": "experiment_baseline_smd.csv",

        "compliance": "experiment_fee_compliance.csv",

        "financial": "experiment_financial_impact.csv",

        "lift_ci": "experiment_frequency_lift_ci.csv"
    }

    return {

        key: pd.read_csv(data_dir / filename)

        for key, filename in filenames.items()
    }


def format_p(value):

    if value == 0:

        return "Below numerical precision"

    if value < 0.001:

        return f"{value:.2e}"

    return f"{value:.4f}"


def render_experiment(
    data_dir,
    style_chart,
    kpi_card,
    money
):

    data = load_experiment_files(data_dir)

    groups = data["groups"]

    tests = data["tests"]

    weekly = data["weekly"].sort_values("launch_week")

    treatment = groups.loc[

        groups["experiment_group"] == "free_delivery"

    ].iloc[0]

    control = groups.loc[

        groups["experiment_group"] == "control"

    ].iloc[0]

    lift = data["lift_ci"].iloc[0]

    financial = data["financial"].iloc[0]


    # =================================================
    # 1. PAGE HEADER
    # =================================================

    st.html(
        """
        <div class="hero-banner">

            <div class="hero-kicker">
                NIGHT OWL / EXPERIMENT LAB
            </div>

            <div class="hero-title">
                Growth meets
                <span class="accent">economics.</span>
            </div>

            <div class="hero-description">
                A/B testing, treatment effectiveness,
                statistical confidence and the true
                financial impact of free delivery.
            </div>

        </div>
        """
    )

    st.info(

        "Full-cohort intention-to-treat analysis: "
        "42,000 assigned customers across all "
        "four cities and eight post-launch weeks. "
        "Operational sidebar filters do not alter "
        "these experiment results."
    )


    # =================================================
    # 2. EXPERIMENT KPI CARDS
    # =================================================

    cm_lift = (

        100 * (

            treatment["variable_cm_per_user"]

            / control["variable_cm_per_user"]

            - 1
        )
    )

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "ASSIGNED CUSTOMERS",

            f"{groups['assigned_users'].sum():,.0f}",

            "Randomised experiment population",

            highlight=True
        )

    with c2:

        kpi_card(

            "ORDER FREQUENCY LIFT",

            f"+{lift['relative_lift_pct']:.2f}%",

            "Statistically significant",

            GREEN
        )

    with c3:

        kpi_card(

            "VARIABLE CM PER USER",

            f"{cm_lift:+.2f}%",

            "Relative change vs control",

            CORAL
        )

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "INCREMENTAL ORDERS",

            f"+{financial['estimated_incremental_orders']:,.0f}",

            "Estimated treatment effect",

            PURPLE
        )

    with c2:

        kpi_card(

            "INCREMENTAL CM",

            money(financial["incremental_cm_total"]),

            "Estimated contribution impact",

            CORAL
        )

    with c3:

        kpi_card(

            "WEEK EIGHT LIFT",

            f"{weekly.iloc[-1]['relative_lift_pct']:+.2f}%",

            "Promotion effectiveness at end"
        )


    # =================================================
    # 3. EXPERIMENT GROUP COMPARISON
    # =================================================

    st.subheader("Treatment vs control")

    metrics = {

        "Conversion rate (%)":
            "conversion_rate_pct",

        "Orders per assigned user":
            "night_orders_per_user",

        "Average order value (₹)":
            "aov",

        "GMV per assigned user (₹)":
            "gmv_per_user",

        "Variable CM per assigned user (₹)":
            "variable_cm_per_user",

        "Variable CM per order (₹)":
            "variable_cm_per_order"
    }

    selected_metric = st.selectbox(

        "Compare performance metric",

        list(metrics.keys()),

        key="experiment_metric"
    )

    column = metrics[selected_metric]

    comparison = pd.DataFrame({

        "Group": [

            "Control",

            "Free delivery"
        ],

        "Value": [

            control[column],

            treatment[column]
        ]
    })

    fig = px.bar(

        comparison,

        x="Group",

        y="Value",

        color="Group",

        color_discrete_map={

            "Control": PURPLE,

            "Free delivery": LIME
        },

        text="Value",

        title=selected_metric
    )

    fig.update_traces(

        texttemplate="%{text:.2f}",

        textposition="outside",

        marker_line_width=0,

        width=0.45
    )

    fig.update_layout(

        showlegend=False,

        yaxis_title=selected_metric
    )

    st.plotly_chart(

        style_chart(fig, height=360),

        width="stretch",

        key="experiment_group_comparison"
    )


    # =================================================
    # 4. RELATIVE TREATMENT EFFECTS
    # =================================================

    st.subheader("Growth versus profitability")

    effects = tests[

        [
            "metric",

            "relative_lift_pct",

            "significant_after_holm"
        ]

    ].copy()

    effects["significant_after_holm"] = (

        effects["significant_after_holm"]

        .astype(str)

        .str.lower()

        .eq("true")
    )

    effects = effects.sort_values(

        "relative_lift_pct"
    )

    effect_colors = [

        GREY if not significant

        else GREEN if value >= 0

        else CORAL

        for value, significant in zip(

            effects["relative_lift_pct"],

            effects["significant_after_holm"]
        )
    ]

    fig = go.Figure(go.Bar(

        x=effects["relative_lift_pct"],

        y=effects["metric"],

        orientation="h",

        marker_color=effect_colors,

        text=[

            f"{v:+.2f}%"

            for v in effects["relative_lift_pct"]
        ],

        textposition="auto"
    ))

    fig.add_vline(

        x=0,

        line_color="#94A3B8"
    )

    fig.update_layout(

        title="Relative Treatment Effect by Metric",

        xaxis_title="Relative change vs control (%)"
    )

    st.plotly_chart(

        style_chart(fig, height=440),

        width="stretch",

        key="experiment_effect_comparison"
    )

    st.caption(

        "Green: positive significant effect. "
        "Red: negative significant effect. "
        "Grey: statistically inconclusive after "
        "Holm correction."
    )


    # =================================================
    # 5. INTERACTIVE CONFIDENCE INTERVAL
    # =================================================

    st.subheader("Statistical confidence explorer")

    chosen_test = st.selectbox(

        "Select a statistical result",

        tests["metric"].tolist(),

        key="confidence_metric"
    )

    result = tests.loc[

        tests["metric"] == chosen_test

    ].iloc[0]

    effect = result["absolute_difference"]

    lower = result["ci_95_lower"]

    upper = result["ci_95_upper"]

    significant = (

        str(result["significant_after_holm"])

        .lower() == "true"
    )

    marker_color = (

        GREY if not significant

        else GREEN if effect >= 0

        else CORAL
    )

    c1, c2, c3 = st.columns(3)

    c1.metric(

        "Estimated Effect",

        f"{effect:+.4f}"
    )

    c2.metric(

        "95% Confidence Interval",

        f"[{lower:.4f}, {upper:.4f}]"
    )

    c3.metric(

        "P-value",

        format_p(result["p_value"])
    )

    fig = go.Figure()

    fig.add_trace(go.Scatter(

        x=[effect],

        y=["Treatment effect"],

        mode="markers",

        marker=dict(

            color=marker_color,

            size=16
        ),

        error_x=dict(

            type="data",

            symmetric=False,

            array=[upper - effect],

            arrayminus=[effect - lower],

            color=marker_color,

            thickness=3,

            width=10
        ),

        hovertemplate=(

            "Effect: %{x:.4f}"

            "<extra></extra>"
        )
    ))

    fig.add_vline(

        x=0,

        line_dash="dash",

        line_color="#94A3B8"
    )

    axis_min = min(lower, 0)

    axis_max = max(upper, 0)

    padding = max(

        (axis_max - axis_min) * 0.15,

        0.0001
    )

    fig.update_xaxes(

        range=[

            axis_min - padding,

            axis_max + padding
        ]
    )

    fig.update_layout(

        title="Estimated Effect and 95% CI",

        xaxis_title=(

            "Absolute difference "
            "(percentage points for conversion)"
        ),

        showlegend=False
    )

    st.plotly_chart(

        style_chart(fig, height=250),

        width="stretch",

        key="statistical_confidence_interval"
    )

    st.caption(

        f"Method: {result['method']} | "

        f"Holm-adjusted p-value: "

        f"{format_p(result['holm_adjusted_p_value'])}"
    )

    if significant:

        st.success(

            "The effect remains statistically "
            "significant after Holm correction."
        )

    else:

        st.warning(

            "Insufficient evidence of a non-zero "
            "effect after Holm correction."
        )


    # =================================================
    # 6. NOVELTY EFFECT
    # =================================================

    st.subheader("Did the promotion lose its appeal?")

    fig = go.Figure()

    fig.add_trace(go.Scatter(

        x=weekly["launch_week"],

        y=weekly["lift_ci_95_upper"],

        mode="lines",

        line=dict(width=0),

        showlegend=False,

        hoverinfo="skip"
    ))

    fig.add_trace(go.Scatter(

        x=weekly["launch_week"],

        y=weekly["lift_ci_95_lower"],

        mode="lines",

        line=dict(width=0),

        fill="tonexty",

        fillcolor="rgba(167,139,250,0.20)",

        name="95% confidence interval",

        hoverinfo="skip"
    ))

    fig.add_trace(go.Scatter(

        x=weekly["launch_week"],

        y=weekly["relative_lift_pct"],

        mode="lines+markers",

        name="Frequency lift",

        line=dict(

            color=LIME,

            width=3
        ),

        marker=dict(

            color=LIME,

            size=9
        ),

        hovertemplate=(

            "Week %{x}<br>"

            "Lift: %{y:.2f}%"

            "<extra></extra>"
        )
    ))

    fig.add_hline(

        y=0,

        line_color=CORAL,

        line_dash="dash"
    )

    fig.update_layout(

        title="Weekly Free Delivery Effectiveness",

        xaxis_title="Launch week",

        yaxis_title="Order frequency lift (%)"
    )

    fig.update_xaxes(dtick=1)

    st.plotly_chart(

        style_chart(fig, height=400),

        width="stretch",

        key="experiment_novelty_chart"
    )

    st.caption(

        "Shaded intervals are pointwise 95% confidence "
        "intervals, not simultaneous confidence bands."
    )

    novelty = data["novelty"].iloc[0]

    c1, c2, c3 = st.columns(3)

    c1.metric(

        "Weeks 1–4 Effect",

        f"{novelty['early_treatment_effect']:.5f}"
    )

    c2.metric(

        "Weeks 5–8 Effect",

        f"{novelty['late_treatment_effect']:.5f}"
    )

    c3.metric(

        "Change in Effect",

        f"{novelty['change_in_treatment_effect']:+.5f}"
    )

    st.caption(

        "Effects measured as incremental average "
        "weekly night orders per assigned customer."
    )


    # =================================================
    # 7. WEEKLY CONTRIBUTION COMPARISON
    # =================================================

    st.subheader("Weekly financial performance")

    fig = go.Figure()

    fig.add_trace(go.Scatter(

        x=weekly["launch_week"],

        y=weekly["control_variable_cm_per_user"],

        name="Control",

        mode="lines+markers",

        line=dict(

            color=PURPLE,

            width=3
        )
    ))

    fig.add_trace(go.Scatter(

        x=weekly["launch_week"],

        y=weekly["treatment_variable_cm_per_user"],

        name="Free delivery",

        mode="lines+markers",

        line=dict(

            color=LIME,

            width=3
        )
    ))

    fig.update_layout(

        title="Variable Contribution per Assigned User",

        xaxis_title="Launch week",

        yaxis_title="Weekly contribution (₹)"
    )

    fig.update_xaxes(dtick=1)

    st.plotly_chart(

        style_chart(fig, height=350),

        width="stretch",

        key="weekly_experiment_contribution"
    )


    # =================================================
    # 8. RANDOMISATION VALIDATION
    # =================================================

    st.subheader("Experiment credibility")

    validation = data["validation"].copy()

    validation["p_value"] = (

        validation["p_value"].map(format_p)
    )

    st.dataframe(

        validation[

            ["test", "statistic",
             "p_value", "interpretation"]
        ],

        hide_index=True,

        width="stretch"
    )

    smd = data["smd"].copy()

    fig = px.bar(

        smd,

        x="absolute_smd",

        y="metric",

        orientation="h",

        color_discrete_sequence=[PURPLE],

        title="Baseline Standardised Mean Differences"
    )

    fig.add_vline(

        x=0.1,

        line_color=CORAL,

        line_dash="dash",

        annotation_text="0.10 reference"
    )

    fig.update_xaxes(

        range=[0, max(0.12, smd["absolute_smd"].max() * 1.2)]
    )

    st.plotly_chart(

        style_chart(fig),

        width="stretch",

        key="experiment_baseline_balance"
    )

    st.caption(

        "All SMDs fall below the commonly used "
        "0.10 practical imbalance threshold."
    )

    st.subheader("Delivery fee compliance")

    st.dataframe(

        data["compliance"],

        hide_index=True,

        width="stretch"
    )


    # =================================================
    # 9. ADJUSTED EXPERIMENT RESULTS
    # =================================================

    st.subheader("Robustness to baseline differences")

    adjusted = data["adjusted"].copy()

    adjusted["p_value"] = (

        adjusted["p_value"].map(format_p)
    )

    st.dataframe(

        adjusted.round(6),

        hide_index=True,

        width="stretch"
    )

    st.caption(

        "Adjusted estimates account for pre-launch "
        "activity, previous order frequency and city."
    )


    # =================================================
    # 10. FINAL EXPERIMENT INTERPRETATION
    # =================================================

    st.html(

        f"""
        <div class="insight-card">

            <div class="insight-label">

                EXPERIMENT VERDICT

            </div>

            Free delivery increased night order
            frequency by <b>
            {lift['relative_lift_pct']:.2f}%</b>,
            with a 95% confidence interval of
            {lift['ci_95_lower_pct']:.2f}%
            to {lift['ci_95_upper_pct']:.2f}%.

            <br><br>

            However, variable contribution per user
            declined by {abs(cm_lift):.2f}%,
            translating into an estimated incremental
            contribution impact of
            <b>{money(financial['incremental_cm_total'])}</b>.

            <br><br>

            The treatment effect also declined over
            time, supporting a possible novelty effect
            rather than persistent promotional uplift.

        </div>
        """
    )


    # =================================================
    # 11. DOWNLOAD EXPERIMENT RESULTS
    # =================================================

    st.download_button(

        "Download statistical experiment results",

        data=tests.to_csv(
            index=False
        ).encode("utf-8"),

        file_name="nightowl_experiment_results.csv",

        mime="text/csv"
    )
