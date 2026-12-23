import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import json


LIME = "#C9F755"
PURPLE = "#A78BFA"
GREEN = "#4ADE80"
RED = "#FB7185"
WHITE = "#F8FAFC"
BLUE = "#60A5FA"
AMBER = "#FBBF24"


def render_customers(data_dir, style_chart, kpi_card, money):

    # =====================================================
    # LOAD CUSTOMER ANALYTICS
    # =====================================================

    overall = pd.read_csv(
        data_dir / "customer_cohort_summary.csv"
    )

    cities = pd.read_csv(
        data_dir / "customer_city_behaviour.csv"
    )

    experiment = pd.read_csv(
        data_dir / "customer_experiment_behaviour.csv"
    )

    active = pd.read_csv(
        data_dir / "customer_active_cohort_summary.csv"
    )

    segments = pd.read_csv(
        data_dir / "customer_lifestyle_segments.csv"
    )

    significance = pd.read_csv(
        data_dir / "customer_behaviour_significance.csv"
    )

    adjusted = pd.read_csv(
        data_dir / "customer_behaviour_adjusted.csv"
    )

    robustness = pd.read_csv(
        data_dir / "customer_behaviour_robustness.csv"
    )

    active_adjusted = pd.read_csv(
        data_dir / "customer_active_adjusted.csv"
    )

    with open(
        data_dir / "customer_behaviour_summary.json",
        encoding="utf-8"
    ) as file:

        summary = json.load(file)

    # =====================================================
    # PAGE HEADER
    # =====================================================

    st.title("Customer Intelligence")

    st.caption(
        "Explore night adoption, customer engagement "
        "and cross-window purchasing behaviour."
    )

    st.info(
        "Customer cohorts include assigned users with zero "
        "orders. Night adoption is observational, not "
        "randomly assigned."
    )

    # =====================================================
    # CUSTOMER KPIs
    # =====================================================

    day_and_night = segments.loc[

        segments["customer_segment"] == "Day and night",

        "customers"

    ].sum()

    night_only = segments.loc[

        segments["customer_segment"] == "Night only",

        "customers"

    ].sum()

    cols = st.columns(4)

    with cols[0]:

        kpi_card(

            "ASSIGNED CUSTOMERS",

            f"{summary['total_customers']:,}",

            "Complete customer population",

            highlight=True

        )

    with cols[1]:

        kpi_card(

            "NIGHT ADOPTION",

            f"{summary['night_adoption_rate_pct']:.2f}%",

            f"{summary['night_adopters']:,} customers",

            color=PURPLE

        )

    with cols[2]:

        kpi_card(

            "CROSS-WINDOW USERS",

            f"{day_and_night:,}",

            "Customers using day and night",

            color=LIME

        )

    with cols[3]:

        kpi_card(

            "NIGHT-ONLY USERS",

            f"{night_only:,}",

            "Exclusive night delivery users",

            color=BLUE

        )

    # =====================================================
    # CUSTOMER LIFESTYLE SEGMENTS
    # =====================================================

    st.subheader("01 — Customer lifestyle segments")

    segment_colors = {

        "Day only": LIME,

        "Day and night": PURPLE,

        "Night only": BLUE,

        "Inactive": "#64748B"

    }

    left, right = st.columns([3, 2])

    with left:

        fig = go.Figure(

            go.Pie(

                labels=segments["customer_segment"],

                values=segments["customers"],

                hole=0.73,

                sort=False,

                marker=dict(

                    colors=[

                        segment_colors[name]

                        for name in segments[
                            "customer_segment"
                        ]

                    ],

                    line=dict(
                        color="#10121D",
                        width=4
                    )

                ),

                textinfo="percent",

                hovertemplate=(

                    "<b>%{label}</b><br>"

                    "Customers: %{value:,}<br>"

                    "Share: %{percent}"

                    "<extra></extra>"

                )

            )

        )

        fig.add_annotation(

            text="42,000<br>customers",

            x=0.5,

            y=0.5,

            font=dict(
                size=23,
                color=WHITE
            ),

            showarrow=False

        )

        fig.update_layout(

            title="Post-launch customer distribution",

            showlegend=True

        )

        st.plotly_chart(
            style_chart(fig, 410),
            width="stretch"
        )

    with right:

        for _, row in segments.iterrows():

            with st.container(border=True):

                st.markdown(
                    f"**{row['customer_segment']}**"
                )

                c1, c2 = st.columns(2)

                c1.metric(

                    "Customers",

                    f"{row['customers']:,.0f}"

                )

                c2.metric(

                    "Share",

                    f"{row['share_pct']:.2f}%"

                )

                st.progress(

                    float(row["share_pct"]) / 100

                )

    st.divider()

    # =====================================================
    # INTERACTIVE COHORT COMPARISON
    # =====================================================

    st.subheader("02 — Customer behaviour explorer")

    scope = st.radio(

        "Explore customer population",

        [

            "All customers",

            "By city",

            "By experiment group",

            "Previously active customers"

        ],

        horizontal=True,

        key="customer_scope"

    )

    if scope == "By city":

        selected_city = st.selectbox(

            "Select city",

            sorted(cities["city"].unique()),

            key="customer_city"

        )

        data = cities[

            cities["city"] == selected_city

        ].copy()

    elif scope == "By experiment group":

        selected_group = st.selectbox(

            "Select experiment group",

            experiment["experiment_group"].unique(),

            format_func=lambda x: x.replace(
                "_", " "
            ).title(),

            key="customer_experiment"

        )

        data = experiment[

            experiment["experiment_group"] == selected_group

        ].copy()

    elif scope == "Previously active customers":

        data = active.copy()

    else:

        data = overall.copy()

    adopters = data[

        data["cohort"] == "Night adopters"

    ].iloc[0]

    non_adopters = data[

        data["cohort"] == "Non-adopters"

    ].iloc[0]

    cols = st.columns(3)

    adopter_change = adopters[
        "relative_change_pct"
    ]

    non_adopter_change = non_adopters[
        "relative_change_pct"
    ]

    with cols[0]:

        kpi_card(

            "NIGHT ADOPTER CHANGE",

            f"{adopter_change:+.2f}%",

            "Daytime orders per customer",

            color=GREEN if adopter_change >= 0 else RED

        )

    with cols[1]:

        kpi_card(

            "NON-ADOPTER CHANGE",

            f"{non_adopter_change:+.2f}%",

            "Daytime orders per customer",

            color=GREEN if non_adopter_change >= 0 else RED

        )

    with cols[2]:

        difference = (

            adopters["absolute_change"]

            - non_adopters["absolute_change"]

        )

        kpi_card(

            "DIFFERENCE IN CHANGE",

            f"{difference:+.3f}",

            "Orders per customer",

            color=GREEN if difference >= 0 else RED

        )

    # Before and after comparison

    fig = go.Figure()

    for _, row in data.iterrows():

        fig.add_trace(

            go.Bar(

                name=row["cohort"],

                x=["Before launch", "After launch"],

                y=[

                    row["pre_day_orders_per_user"],

                    row["post_day_orders_per_user"]

                ],

                marker_color=(

                    PURPLE

                    if row["cohort"] == "Night adopters"

                    else LIME

                ),

                text=[

                    f"{row['pre_day_orders_per_user']:.3f}",

                    f"{row['post_day_orders_per_user']:.3f}"

                ],

                textposition="outside",

                cliponaxis=False

            )

        )

    fig.update_layout(

        title="Daytime purchasing before and after launch",

        barmode="group",

        yaxis_title="Orders per customer",

        yaxis=dict(

            range=[

                0,

                max(

                    data["pre_day_orders_per_user"].max(),

                    data["post_day_orders_per_user"].max()

                ) * 1.2

            ]

        )

    )

    st.plotly_chart(

        style_chart(fig, 400),

        width="stretch"

    )

    # Change comparison

    fig = go.Figure(

        go.Bar(

            x=data["cohort"],

            y=data["absolute_change"],

            marker_color=[

                GREEN if value >= 0 else RED

                for value in data["absolute_change"]

            ],

            text=[

                f"{value:+.3f}"

                for value in data["absolute_change"]

            ],

            textposition="outside",

            cliponaxis=False

        )

    )

    fig.add_hline(

        y=0,

        line_color=WHITE,

        line_dash="dash"

    )

    fig.update_layout(

        title="Change in daytime order frequency",

        yaxis_title="Change in orders per customer"

    )

    st.plotly_chart(

        style_chart(fig, 330),

        width="stretch"

    )

    st.caption(

        "These are descriptive cohort comparisons. "
        "The selected segments do not establish "
        "causal effects."

    )

    st.divider()

    # =====================================================
    # CITY BEHAVIOUR HEATMAP
    # =====================================================

    st.subheader("03 — City behaviour fingerprint")

    heatmap = cities.pivot(

        index="city",

        columns="cohort",

        values="relative_change_pct"

    )

    heatmap = heatmap[

        ["Night adopters", "Non-adopters"]

    ]

    max_change = max(

        np.abs(heatmap.to_numpy()).max(),

        0.01

    )

    fig = go.Figure(

        go.Heatmap(

            x=heatmap.columns,

            y=heatmap.index,

            z=heatmap.to_numpy(),

            zmin=-max_change,

            zmax=max_change,

            zmid=0,

            colorscale=[

                [0.0, "#FB7185"],

                [0.25, "#713345"],

                [0.5, "#181C2C"],

                [0.75, "#246749"],

                [1.0, "#4ADE80"]

            ],

            text=[

                [f"{value:+.2f}%" for value in row]

                for row in heatmap.to_numpy()

            ],

            texttemplate="%{text}",

            textfont=dict(size=16),

            xgap=5,

            ygap=5,

            colorbar=dict(
                title="Change %"
            ),

            hovertemplate=(

                "<b>%{y}</b><br>"

                "%{x}<br>"

                "Daytime frequency change: %{z:+.2f}%"

                "<extra></extra>"

            )

        )

    )

    fig.update_layout(

        title="Daytime frequency changes by city and cohort",

        yaxis=dict(autorange="reversed")

    )

    st.plotly_chart(

        style_chart(fig, 380),

        width="stretch"

    )

    city_gap = cities.pivot(

        index="city",

        columns="cohort",

        values="absolute_change"

    )

    city_gap["difference"] = (

        city_gap["Night adopters"]

        - city_gap["Non-adopters"]

    )

    city_gap = city_gap.sort_values(
        "difference"
    )

    fig = go.Figure(

        go.Bar(

            x=city_gap["difference"],

            y=city_gap.index,

            orientation="h",

            marker_color=[

                GREEN if value >= 0 else RED

                for value in city_gap["difference"]

            ],

            text=[

                f"{value:+.3f}"

                for value in city_gap["difference"]

            ],

            textposition="outside",

            cliponaxis=False

        )

    )

    fig.add_vline(

        x=0,

        line_color=WHITE,

        line_dash="dash"

    )

    fig.update_layout(

        title="City-level difference in daytime demand change",

        xaxis_title="Adopter change minus non-adopter change"

    )

    st.plotly_chart(

        style_chart(fig, 330),

        width="stretch"

    )

    st.caption(

        "City-level differences are exploratory. "
        "Statistical significance has not been established "
        "separately for each city."

    )

    st.divider()

    # =====================================================
    # EXPERIMENT GROUP SEGMENTATION
    # =====================================================

    st.subheader("04 — Does customer behaviour vary by policy?")

    fig = go.Figure()

    for cohort in experiment["cohort"].unique():

        group = experiment[

            experiment["cohort"] == cohort

        ]

        fig.add_trace(

            go.Bar(

                name=cohort,

                x=[

                    value.replace("_", " ").title()

                    for value in group["experiment_group"]

                ],

                y=group["absolute_change"],

                marker_color=(

                    PURPLE

                    if cohort == "Night adopters"

                    else LIME

                ),

                text=[

                    f"{value:+.3f}"

                    for value in group["absolute_change"]

                ],

                textposition="outside",

                cliponaxis=False

            )

        )

    fig.add_hline(

        y=0,

        line_color=WHITE

    )

    fig.update_layout(

        title="Daytime order change by cohort and experiment",

        yaxis_title="Change in orders per customer",

        barmode="group"

    )

    st.plotly_chart(

        style_chart(fig, 380),

        width="stretch"

    )

    st.caption(

        "Conditioning on night adoption after randomisation "
        "does not preserve the original randomised "
        "comparison. Use Experiment Lab for causal "
        "free-delivery estimates."

    )

    st.divider()

    # =====================================================
    # STATISTICAL EVIDENCE
    # =====================================================

    st.subheader("05 — Statistical evidence")

    change = significance[

        significance["metric"] == "day_order_change"

    ].iloc[0]

    adj = adjusted.iloc[0]

    robust = robustness.iloc[0]

    active_adj = active_adjusted.iloc[0]

    effects = pd.DataFrame([

        {

            "analysis": "Difference in change",

            "estimate": change["difference"],

            "lower": change["ci_95_lower"],

            "upper": change["ci_95_upper"],

            "p_value": change["p_value"]

        },

        {

            "analysis": "Baseline adjusted",

            "estimate": adj["adjusted_difference"],

            "lower": adj["ci_95_lower"],

            "upper": adj["ci_95_upper"],

            "p_value": adj["p_value"]

        },

        {

            "analysis": "Previously active: change",

            "estimate": robust["difference"],

            "lower": robust["ci_95_lower"],

            "upper": robust["ci_95_upper"],

            "p_value": robust["p_value"]

        },

        {

            "analysis": "Previously active: adjusted",

            "estimate": active_adj["adjusted_difference"],

            "lower": active_adj["ci_95_lower"],

            "upper": active_adj["ci_95_upper"],

            "p_value": active_adj["p_value"]

        }

    ])

    fig = go.Figure()

    for _, row in effects.iterrows():

        significant = row["p_value"] < 0.05

        fig.add_trace(

            go.Scatter(

                x=[row["estimate"]],

                y=[row["analysis"]],

                mode="markers",

                marker=dict(

                    size=14,

                    color=(

                        RED if row["estimate"] < 0 else GREEN

                    ) if significant else PURPLE

                ),

                error_x=dict(

                    type="data",

                    symmetric=False,

                    array=[

                        row["upper"] - row["estimate"]

                    ],

                    arrayminus=[

                        row["estimate"] - row["lower"]

                    ],

                    thickness=3,

                    width=7

                ),

                customdata=[[

                    row["lower"],

                    row["upper"],

                    row["p_value"]

                ]],

                hovertemplate=(

                    "<b>%{y}</b><br>"

                    "Estimate: %{x:.4f}<br>"

                    "95% CI: [%{customdata[0]:.4f}, "

                    "%{customdata[1]:.4f}]<br>"

                    "p-value: %{customdata[2]:.4f}"

                    "<extra></extra>"

                ),

                showlegend=False

            )

        )

    fig.add_vline(

        x=0,

        line_color=WHITE,

        line_dash="dash",

        annotation_text="No difference"

    )

    fig.update_layout(

        title="Customer behaviour estimates with 95% confidence intervals",

        xaxis_title="Estimated difference in orders per customer",

        yaxis=dict(autorange="reversed")

    )

    st.plotly_chart(

        style_chart(fig, 400),

        width="stretch"

    )

    st.dataframe(

        effects.round(4),

        hide_index=True,

        width="stretch"

    )

    st.info(

        "Difference-in-change estimates and baseline-adjusted "
        "post-launch differences are related but distinct "
        "measures. Neither establishes the causal impact "
        "of night adoption."

    )

    st.divider()

    # =====================================================
    # BUSINESS TAKEAWAY
    # =====================================================

    st.subheader("06 — What does this mean for Zippto?")

    st.markdown(

        """

        #### Night delivery creates a distinct usage segment,
        but daytime demand growth is not established.

        - **21.35% of assigned customers** adopted night
          delivery during the eight-week launch period.

        - **1,228 customers** used night delivery exclusively.

        - Daytime purchasing frequency remained broadly
          unchanged among night adopters.

        - The adjusted analysis does not establish
          a significant increase in daytime orders.

        - Do not justify recurring night delivery losses
          using unproven daytime spillover benefits.

        - Investigate night-only customers through targeted
          retention analysis before changing service coverage.

        """

    )

    with st.expander("Methodology and analytical limitations"):

        st.markdown(

            """

            - All 42,000 assigned customers are represented,
              including users without delivered orders.

            - Pre-launch and post-launch periods each
              cover eight weeks.

            - Night adopters placed at least one delivered
              night order after launch.

            - Statistical comparisons use customer-level
              Welch tests.

            - Adjusted OLS regression controls for baseline
              day orders, city and experiment assignment.

            - HC3 robust standard errors are used.

            - Previously active users provide an additional
              sensitivity analysis.

            - Night adoption is defined after launch and
              is not randomly assigned.

            - Unmeasured customer characteristics and
              selection bias may influence the findings.

            - Statistical non-significance is not proof
              that the true association is exactly zero.

            """

        )

    # =====================================================
    # DOWNLOAD CUSTOMER ANALYTICS
    # =====================================================

    st.download_button(

        "Download selected customer behaviour report",

        data=data.to_csv(index=False),

        file_name="customer_behaviour_analysis.csv",

        mime="text/csv",

        width="stretch"

    )