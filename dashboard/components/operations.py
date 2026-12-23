
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import numpy as np

LIME = "#C9F755"
PURPLE = "#A78BFA"
CORAL = "#FB7185"
BLUE = "#60A5FA"



def render_profitability(filtered, style_chart, money):

    st.subheader("Follow the money")

    GREEN = "#22C55E"
    RED = "#FB7185"
    VIOLET = "#A78BFA"

    # =================================================
    # 1. FINANCIAL CALCULATIONS
    # =================================================

    orders = filtered["total_orders"].sum()

    revenue = filtered["net_revenue"].sum()

    rider = filtered["rider_cost"].sum()

    packaging = filtered["packaging_cost"].sum()

    fixed = filtered["fixed_store_cost"].sum()

    variable_cm = filtered["variable_cm"].sum()

    total_cm = filtered["contribution_margin"].sum()

    total_cost = rider + packaging + fixed

    # =================================================
    # 2. PROFITABILITY KPI CARDS
    # =================================================

    c1, c2, c3 = st.columns(3)

    c1.metric(
        "Variable CM per Order",
        money(variable_cm / orders)
    )

    c2.metric(
        "Fixed Cost per Order",
        money(fixed / orders)
    )

    c3.metric(
        "CM as % of Net Revenue",
        f"{100 * total_cm / revenue:.2f}%"
        if revenue != 0 else "N/A"
    )

    # =================================================
    # 3. CUSTOM WATERFALL
    # =================================================

    labels = [

        "Net Revenue",

        "Rider Costs",

        "Packaging",

        "Fixed Store Costs",

        "Contribution Margin"
    ]

    values = [

        revenue,

        -rider,

        -packaging,

        -fixed,

        total_cm
    ]

    starts = [

        0,

        revenue,

        revenue - rider,

        variable_cm,

        0
    ]

    ends = [

        revenue,

        revenue - rider,

        variable_cm,

        total_cm,

        total_cm
    ]

    colors = [

        GREEN,

        RED,

        RED,

        RED,

        GREEN if total_cm >= 0 else RED
    ]

    bases = [

        min(start, end) / 100000

        for start, end in zip(starts, ends)
    ]

    heights = [

        abs(end - start) / 100000

        for start, end in zip(starts, ends)
    ]

    fig = go.Figure()

    fig.add_trace(go.Bar(

        x=list(range(len(labels))),

        y=heights,

        base=bases,

        marker_color=colors,

        width=0.65,

        customdata=values,

        hovertemplate=(

            "Amount: ₹%{customdata:,.2f}"

            "<extra></extra>"
        )
    ))

    # Connect the floating bars

    for i in range(3):

        level = ends[i] / 100000

        fig.add_shape(

            type="line",

            x0=i + 0.325,

            x1=i + 1 - 0.325,

            y0=level,

            y1=level,

            line=dict(

                color="#64748B",

                width=1.5,

                dash="dot"
            )
        )

    # Add signed financial labels

    for i, value in enumerate(values):

        fig.add_annotation(

            x=i,

            y=(

                max(starts[i], ends[i]) / 100000

                if value >= 0

                else min(starts[i], ends[i]) / 100000
            ),

            text=money(value),

            showarrow=False,

            yshift=14 if value >= 0 else -14,

            font=dict(

                size=13,

                color=colors[i]
            )
        )

    fig.add_hline(

        y=0,

        line_color="#94A3B8",

        line_width=1.5
    )

    fig.update_layout(

        title="Revenue to Contribution Margin",

        showlegend=False,

        xaxis=dict(

            tickmode="array",

            tickvals=list(range(len(labels))),

            ticktext=labels
        ),

        yaxis_title="Amount (₹ lakh)"
    )

    fig = style_chart(fig, height=440)

    fig.update_layout(
        margin=dict(l=25, r=25, t=65, b=45)
    )

    st.plotly_chart(

        fig,

        width="stretch",

        key="advanced_waterfall"
    )


    # =================================================
    # 4. COST STRUCTURE
    # =================================================

    st.subheader("Understanding the cost structure")

    c1, c2 = st.columns(2)

    cost_data = pd.DataFrame({

        "component": [

            "Rider costs",

            "Packaging",

            "Fixed store costs"
        ],

        "amount": [

            rider,

            packaging,

            fixed
        ]
    })

    cost_data["cost_share_pct"] = (

        100 * cost_data["amount"] / total_cost

        if total_cost > 0 else 0
    )

    with c1:

        fig = px.pie(

            cost_data.loc[cost_data["amount"] > 0],

            names="component",

            values="amount",

            hole=0.70,

            color="component",

            color_discrete_map={

                "Rider costs": "#60A5FA",

                "Packaging": "#C9F755",

                "Fixed store costs": VIOLET
            },

            title="Operating Cost Distribution"
        )

        fig.update_traces(

            textposition="inside",

            textinfo="percent",

            marker=dict(

                line=dict(

                    color="#111522",

                    width=3
                )
            )
        )

        fig.add_annotation(

            text=money(total_cost),

            x=0.5,

            y=0.5,

            showarrow=False,

            font=dict(

                size=19,

                color="#FFFFFF"
            )
        )

        st.plotly_chart(

            style_chart(fig, height=380),

            width="stretch",

            key="cost_distribution"
        )

    with c2:

        comparison = pd.DataFrame({

            "stage": [

                "Before Fixed Costs",

                "After Fixed Costs"
            ],

            "margin": [

                variable_cm,

                total_cm
            ]
        })

        fig = go.Figure(go.Bar(

            x=comparison["stage"],

            y=comparison["margin"],

            marker_color=[

                GREEN if n >= 0 else RED

                for n in comparison["margin"]
            ],

            text=[

                money(n)

                for n in comparison["margin"]
            ],

            textposition="outside"
        ))

        fig.add_hline(

            y=0,

            line_color="#94A3B8"
        )

        fig.update_layout(

            title="Impact of Fixed Operating Costs",

            yaxis_title="Contribution (₹)"
        )

        st.plotly_chart(

            style_chart(fig, height=380),

            width="stretch",

            key="fixed_cost_impact"
        )


    # =================================================
    # 5. HOURLY PROFITABILITY
    # =================================================

    st.subheader("Which hours actually make money?")

    hourly = (

        filtered.groupby(

            "hour",

            as_index=False
        )

        .agg(

            orders=("total_orders", "sum"),

            margin=("contribution_margin", "sum"),

            revenue=("net_revenue", "sum")
        )
    )

    hourly["cm_per_order"] = (

        hourly["margin"]

        / hourly["orders"]
    )

    hourly["hour_label"] = (

        hourly["hour"].map(

            lambda h: f"{int(h):02d}:00"
        )
    )

    fig = go.Figure(go.Bar(

        x=hourly["hour_label"],

        y=hourly["cm_per_order"],

        marker_color=[

            GREEN if n >= 0 else RED

            for n in hourly["cm_per_order"]
        ],

        text=[

            f"₹{n:.2f}"

            for n in hourly["cm_per_order"]
        ],

        textposition="outside",

        customdata=hourly["orders"],

        hovertemplate=(

            "Hour: %{x} IST<br>"

            "Margin per order: ₹%{y:.2f}<br>"

            "Orders: %{customdata:,.0f}"

            "<extra></extra>"
        )
    ))

    fig.add_hline(

        y=0,

        line_dash="dash",

        line_color="#94A3B8"
    )

    fig.update_layout(

        title="Contribution Margin by Order Hour",

        yaxis_title="CM per order (₹)",

        xaxis_title="Hour (IST)"
    )

    st.plotly_chart(

        style_chart(fig, height=380),

        width="stretch",

        key="hourly_profitability"
    )


    # =================================================
    # 6. DYNAMIC BUSINESS INSIGHT
    # =================================================

    largest_cost = cost_data.loc[

        cost_data["amount"].idxmax()
    ]

    best_hour = hourly.loc[

        hourly["cm_per_order"].idxmax()
    ]

    worst_hour = hourly.loc[

        hourly["cm_per_order"].idxmin()
    ]

    st.html(

        f"""
        <div class="insight-card">

            <div class="insight-label">
                PROFITABILITY INTELLIGENCE
            </div>

            The largest operating cost is
            <b>{largest_cost['component']}</b>,
            accounting for
            {largest_cost['cost_share_pct']:.1f}%
            of selected operating expenses.

            <br><br>

            Highest-margin hour:
            <b>{best_hour['hour_label']}</b>
            ({money(best_hour['cm_per_order'])}/order).

            <br>

            Lowest-margin hour:
            <b>{worst_hour['hour_label']}</b>
            ({money(worst_hour['cm_per_order'])}/order).

        </div>
        """
    )

    st.caption(

        "Hourly and filtered margins use allocated "
        "store operating costs. These are descriptive "
        "margins, not estimates of avoidable costs."
    )


    # =================================================
    # 2. HOURLY DEMAND HEATMAP
    # =================================================

def render_demand(filtered, style_chart):

    st.subheader("Demand fingerprint")

    mode = st.radio(

        "Heatmap metric",

        [
            "Absolute demand",

            "Relative demand",

            "Contribution margin"
        ],

        horizontal=True,

        key="heatmap_mode"
    )


    # =================================================
    # 1. PREPARE DATA
    # =================================================

    data = filtered.copy()

    data["weekday"] = (

        pd.to_datetime(
            data["order_date"]
        ).dt.day_name()
    )

    weekdays = [

        "Monday",
        "Tuesday",
        "Wednesday",
        "Thursday",
        "Friday",
        "Saturday",
        "Sunday"
    ]

    bands = set(data["hour_band"])

    if bands == {"Night"}:

        hours = list(range(4))

    elif bands == {"Day"}:

        hours = list(range(4, 24))

    else:

        hours = list(range(24))

    heatmap_orders = data.pivot_table(

        index="weekday",

        columns="hour",

        values="total_orders",

        aggfunc="sum",

        fill_value=0
    ).reindex(

        index=weekdays,

        columns=hours,

        fill_value=0
    ).fillna(0)

    heatmap_cm = data.pivot_table(

        index="weekday",

        columns="hour",

        values="contribution_margin",

        aggfunc="sum",

        fill_value=0
    ).reindex(

        index=weekdays,

        columns=hours,

        fill_value=0
    ).fillna(0)


    # =================================================
    # 2. HEATMAP MODE SELECTION
    # =================================================

    diverging_colors = [

        [0.00, "#B42342"],

        [0.25, "#713149"],

        [0.50, "#252C3D"],

        [0.75, "#147D58"],

        [1.00, "#16A34A"]
    ]

    if mode == "Absolute demand":

        matrix = heatmap_orders

        title = "Total Orders by Hour and Weekday"

        colorbar_title = "Orders"

        colorscale = [

            [0.00, "#151927"],

            [0.20, "#312E81"],

            [0.40, "#6D28D9"],

            [0.60, "#0369A1"],

            [0.80, "#0F766E"],

            [1.00, "#16803D"]
        ]

        zmin = 0

        zmax = max(
            1, float(matrix.to_numpy().max())
        )

        suffix = ""

        labels = [

            [f"{v:,.0f}" for v in row]

            for row in matrix.to_numpy()
        ]

        st.caption(

            "Actual delivered orders in each "
            "weekday and hour combination."
        )


    elif mode == "Relative demand":

        hourly_average = (

            heatmap_orders.mean(axis=0)

            .replace(0, np.nan)
        )

        matrix = (

            heatmap_orders

            .div(hourly_average, axis=1)

            .subtract(1)

            .multiply(100)
        )

        title = "Demand Relative to Hourly Average"

        colorbar_title = "Deviation (%)"

        colorscale = diverging_colors

        values = matrix.to_numpy()

        finite = values[np.isfinite(values)]

        limit = max(

            1,

            np.max(np.abs(finite))

        ) if finite.size else 1

        zmin = -limit

        zmax = limit

        suffix = "%"

        labels = [

            [

                f"{v:+.1f}%"

                if np.isfinite(v)

                else "—"

                for v in row

            ]

            for row in values
        ]

        st.caption(

            "Green indicates above-average demand "
            "for that hour; red indicates below-average "
            "demand for that hour across weekdays."
        )


    else:

        matrix = (

            heatmap_cm

            / heatmap_orders.replace(0, np.nan)
        )

        title = "Contribution Margin per Order"

        colorbar_title = "CM / Order (₹)"

        colorscale = diverging_colors

        values = matrix.to_numpy()

        finite = values[np.isfinite(values)]

        limit = max(

            1,

            np.max(np.abs(finite))

        ) if finite.size else 1

        zmin = -limit

        zmax = limit

        suffix = " ₹"

        labels = [

            [

                f"₹{v:+.1f}"

                if np.isfinite(v)

                else "—"

                for v in row
            ]

            for row in values
        ]

        st.caption(

            "Green cells generate positive contribution; "
            "red cells generate negative contribution."
        )


    # =================================================
    # 3. ADVANCED HEATMAP
    # =================================================

    fig = go.Figure(go.Heatmap(

        z=matrix.to_numpy(),

        x=[

            f"{int(h):02d}:00"

            for h in matrix.columns
        ],

        y=matrix.index,

        text=labels,

        texttemplate="%{text}",

        textfont=dict(

            size=12 if len(hours) <= 12 else 9,

            color="#FFFFFF"
        ),

        customdata=heatmap_orders.to_numpy(),

        zmin=zmin,

        zmax=zmax,

        colorscale=colorscale,

        colorbar=dict(

            title=colorbar_title
        ),

        hovertemplate=(

            "%{y}<br>"

            "Time: %{x} IST<br>"

            "Value: %{z:,.2f}" + suffix + "<br>"

            "Actual orders: %{customdata:,.0f}"

            "<extra></extra>"
        ),

        hoverongaps=False,

        xgap=4,

        ygap=4
    ))

    fig.update_layout(

        title=title,

        xaxis_title="Hour of day (IST)",

        yaxis_title=""
    )

    fig.update_yaxes(

        autorange="reversed"
    )

    st.plotly_chart(

        style_chart(fig, height=430),

        width="stretch",

        key="advanced_demand_heatmap"
    )


    # =================================================
    # 4. HOURLY DEMAND PROFILE
    # =================================================

    st.subheader("When do customers order?")

    hourly = (

        data.groupby(

            "hour",

            as_index=False
        )

        .agg(

            orders=("total_orders", "sum"),

            gmv=("gross_gmv", "sum")
        )
    )

    hourly["order_share"] = (

        100 * hourly["orders"]

        / hourly["orders"].sum()
    )

    hourly["hour_label"] = (

        hourly["hour"].map(

            lambda h: f"{int(h):02d}:00"
        )
    )

    peak = hourly.loc[hourly["orders"].idxmax()]

    lowest = hourly.loc[hourly["orders"].idxmin()]

    c1, c2, c3 = st.columns(3)

    c1.metric(

        "Peak Order Hour",

        peak["hour_label"]
    )

    c2.metric(

        "Peak Hour Demand",

        f"{peak['orders']:,.0f}"
    )

    c3.metric(

        "Peak Hour Share",

        f"{peak['order_share']:.2f}%"
    )

    fig = go.Figure(go.Bar(

        x=hourly["hour_label"],

        y=hourly["orders"],

        marker_color=[

            "#C9F755"

            if h == peak["hour"]

            else "#A78BFA"

            for h in hourly["hour"]
        ],

        text=hourly["orders"],

        textposition="outside",

        customdata=hourly["order_share"],

        hovertemplate=(

            "Hour: %{x} IST<br>"

            "Orders: %{y:,.0f}<br>"

            "Share: %{customdata:.2f}%"

            "<extra></extra>"
        )
    ))

    fig.update_layout(

        title="Hourly Order Distribution",

        yaxis_title="Orders",

        xaxis_title="Hour (IST)"
    )

    st.plotly_chart(

        style_chart(fig, height=350),

        width="stretch",

        key="hourly_demand_profile"
    )


    # =================================================
    # 5. WEEKDAY INTELLIGENCE
    # =================================================

    weekday_summary = (

        data.groupby(

            "weekday",

            as_index=False
        )

        .agg(

            orders=("total_orders", "sum"),

            margin=("contribution_margin", "sum")
        )
    )

    weekday_summary["cm_per_order"] = (

        weekday_summary["margin"]

        / weekday_summary["orders"]
    )

    weekday_summary["weekday"] = pd.Categorical(

        weekday_summary["weekday"],

        categories=weekdays,

        ordered=True
    )

    weekday_summary = (

        weekday_summary.sort_values("weekday")
    )

    busiest_day = weekday_summary.loc[

        weekday_summary["orders"].idxmax()
    ]

    fig = px.bar(

        weekday_summary,

        x="weekday",

        y="orders",

        title="Demand by Weekday",

        color_discrete_sequence=["#60A5FA"],

        text_auto=True
    )

    st.plotly_chart(

        style_chart(fig),

        width="stretch",

        key="weekday_demand"
    )


    # =================================================
    # 6. DYNAMIC DEMAND INSIGHT
    # =================================================

    st.html(

        f"""
        <div class="insight-card">

            <div class="insight-label">

                DEMAND INTELLIGENCE

            </div>

            Peak demand occurs at
            <b>{peak['hour_label']} IST</b>,
            accounting for
            {peak['order_share']:.2f}%
            of selected orders.

            <br><br>

            The busiest weekday is
            <b>{busiest_day['weekday']}</b>,
            while the lowest-volume active hour is
            <b>{lowest['hour_label']} IST</b>.

            <br><br>

            Compare the absolute-demand and
            contribution-margin heatmaps before
            making operating-hour decisions.

        </div>
        """
    )


    # =================================================
    # 3. ADVANCED STORE DRILL-DOWN
    # =================================================
def render_store_drilldown(filtered, style_chart, money):
    st.subheader("Explore individual stores")

    st.caption(

        "Select a city and store to investigate "
        "its operational performance."
    )

    col1, col2 = st.columns(2)

    with col1:

        drill_city = st.selectbox(

            "Select city",

            options=sorted(
                filtered["city"].unique()
            ),

            key="drill_city"
        )

    city_data = filtered.loc[
        filtered["city"] == drill_city
    ]

    with col2:

        store_options = [

            "All stores"

        ] + sorted(
            city_data["store_id"].unique()
        )

        drill_store = st.selectbox(

            "Select store",

            options=store_options,

            key="drill_store"
        )

    drill_data = city_data.copy()

    if drill_store != "All stores":

        drill_data = drill_data.loc[
            drill_data["store_id"] == drill_store
        ]

    drill_orders = (
        drill_data["total_orders"].sum()
    )

    drill_cm = (
        drill_data["contribution_margin"].sum()
    )

    drill_gmv = (

        drill_data["gross_gmv"].sum()
    )

    col1, col2, col3 = st.columns(3)

    col1.metric(
        "Orders",
        f"{drill_orders:,.0f}"
    )

    col2.metric(
        "Contribution Margin",
        money(drill_cm)
    )

    col3.metric(
        "AOV",
        money(drill_gmv / drill_orders)
    )


    # Hourly performance for selected store

    hourly = (

        drill_data.groupby(

            "hour",

            as_index=False
        )

        .agg(

            total_orders=(
                "total_orders", "sum"
            ),

            contribution_margin=(
                "contribution_margin", "sum"
            )
        )
    )

    hourly["cm_per_order"] = (

        hourly["contribution_margin"]

        / hourly["total_orders"]
    )

    hourly["hour_label"] = (

        hourly["hour"]
        .map(lambda x: f"{int(x):02d}:00")
    )

    col1, col2 = st.columns(2)

    with col1:

        fig = px.bar(

            hourly,

            x="hour_label",

            y="total_orders",

            title="Hourly Order Volume",

            color_discrete_sequence=[PURPLE],

            labels={

                "hour_label": "Hour (IST)",

                "total_orders": "Orders"
            }
        )

        st.plotly_chart(

            style_chart(fig),

            width="stretch",

            key="store_hourly_orders"
        )

    with col2:

        fig = go.Figure(go.Bar(

            x=hourly["hour_label"],

            y=hourly["cm_per_order"],

            marker_color=[

                LIME if value >= 0 else CORAL

                for value
                in hourly["cm_per_order"]

            ]
        ))

        fig.update_layout(

            title="Hourly Contribution per Order",

            xaxis_title="Hour (IST)",

            yaxis_title="Margin (₹)"
        )

        st.plotly_chart(

            style_chart(fig),

            width="stretch",

            key="store_hourly_margin"
        )


    # =================================================
    # 4. STORE PERFORMANCE TABLE
    # =================================================

    st.subheader("Store performance leaderboard")

    stores = (

        drill_data.groupby(

            ["city", "store_id"],

            as_index=False
        )

        .agg(

            orders=("total_orders", "sum"),

            gmv=("gross_gmv", "sum"),

            contribution_margin=(
                "contribution_margin", "sum"
            ),

            on_time_orders=(
                "on_time_orders", "sum"
            )
        )
    )

    stores["cm_per_order"] = (

        stores["contribution_margin"]

        / stores["orders"]
    )

    stores["aov"] = (

        stores["gmv"] / stores["orders"]
    )

    stores["on_time_pct"] = (

        100 * stores["on_time_orders"]

        / stores["orders"]
    )

    stores = stores.sort_values(

        "cm_per_order",

        ascending=True
    )

    st.dataframe(

        stores.round(2),

        width="stretch",

        hide_index=True,

        column_config={

            "city": "City",

            "store_id": "Store",

            "orders": "Orders",

            "gmv": st.column_config.NumberColumn(
                "GMV (₹)",
                format="%.2f"
            ),

            "cm_per_order":
                st.column_config.NumberColumn(
                    "CM / Order (₹)",
                    format="%.2f"
                ),

            "on_time_pct":
                st.column_config.ProgressColumn(

                    "On-time (%)",

                    min_value=0,

                    max_value=100,

                    format="%.2f%%"
                )
        }
    )

    st.download_button(

        label="Download filtered store report",

        data=stores.to_csv(
            index=False
        ).encode("utf-8"),

        file_name="nightowl_store_report.csv",

        mime="text/csv"
    )
