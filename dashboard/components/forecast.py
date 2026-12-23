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
AMBER = "#FBBF24"


def render_forecast(data_dir, style_chart, kpi_card, money):

    # =====================================================
    # LOAD FORECAST DATA
    # =====================================================

    history = pd.read_csv(
        data_dir / "forecast_historical_daily.csv",
        parse_dates=["date"]
    )

    daily = pd.read_csv(
        data_dir / "forecast_daily.csv",
        parse_dates=["date"]
    )

    weekly = pd.read_csv(
        data_dir / "forecast_weekly.csv",
        parse_dates=["week_start"]
    )

    financial = pd.read_csv(
        data_dir / "forecast_financial_projections.csv",
        parse_dates=["week_start"]
    )

    models = pd.read_csv(
        data_dir / "forecast_model_comparison.csv"
    )

    city_metrics = pd.read_csv(
        data_dir / "forecast_city_model_metrics.csv"
    )

    backtest = pd.read_csv(
        data_dir / "forecast_backtest.csv",
        parse_dates=["date"]
    )

    with open(
        data_dir / "forecast_summary.json",
        encoding="utf-8"
    ) as file:

        summary = json.load(file)

    best_model = summary["selected_model"]

    # =====================================================
    # PAGE HEADER
    # =====================================================

    st.title("Forecast Studio")

    st.caption(
        "Explore future demand, forecast uncertainty "
        "and the financial outlook for night delivery."
    )

    st.info(
        "Forecast horizon: 23 November – 20 December 2026. "
        "This forecast is generated using data available "
        "through 22 November 2026."
    )

    # =====================================================
    # INTERACTIVE CITY SELECTION
    # =====================================================

    cities = ["All cities"] + sorted(

        city for city in daily["city"].unique()

        if city != "All cities"

    )

    col1, col2 = st.columns([2, 1])

    with col1:

        selected_city = st.radio(
            "Explore city",
            cities,
            horizontal=True,
            key="forecast_city"
        )

    with col2:

        resolution = st.radio(
            "Forecast resolution",
            ["Daily", "Weekly"],
            horizontal=True,
            key="forecast_resolution"
        )

    hist = history[
        history["city"] == selected_city
    ].sort_values("date")

    pred = daily[
        daily["city"] == selected_city
    ].sort_values("date")

    weeks = weekly[
        weekly["city"] == selected_city
    ].sort_values("week_start")

    fin = financial[
        financial["city"] == selected_city
    ].sort_values("week_start")

    # =====================================================
    # FORECAST KPIs
    # =====================================================

    forecast_orders = pred[
        "predicted_orders"
    ].sum()

    projected_gmv = fin[
        "projected_gmv"
    ].sum()

    projected_cm = fin[
        "projected_contribution_margin"
    ].sum()

    historical_average = (
        hist["actual_orders"].sum() / 8
    )

    forecast_average = forecast_orders / 4

    growth = (
        forecast_average / historical_average - 1
    ) * 100

    cols = st.columns(3)

    with cols[0]:

        kpi_card(
            "FORECASTED ORDERS",
            f"{forecast_orders:,.0f}",
            "Next four weeks",
            highlight=True
        )

    with cols[1]:

        kpi_card(
            "PROJECTED GMV",
            money(projected_gmv),
            "Expected merchandise value"
        )

    with cols[2]:

        kpi_card(
            "PROJECTED CONTRIBUTION",
            money(projected_cm),
            "After operating costs",
            color=GREEN if projected_cm >= 0 else RED
        )

    cols = st.columns(3)

    with cols[0]:

        kpi_card(
            "WEEKLY DEMAND",
            f"{forecast_average:,.0f}",
            "Average projected orders",
            color=PURPLE
        )

    with cols[1]:

        kpi_card(
            "DEMAND CHANGE",
            f"{growth:+.2f}%",
            "Vs historical weekly average",
            color=GREEN if growth >= 0 else RED
        )

    with cols[2]:

        kpi_card(
            "SELECTED MODEL",
            best_model,
            f"Pooled validation WAPE: "
            f"{summary['validation_wape_pct']:.2f}%",
            color=LIME
        )

    # =====================================================
    # HISTORICAL VS FORECAST CHART
    # =====================================================

    st.subheader("The next four weeks")

    show_interval = st.toggle(
        "Show approximate prediction range",
        value=True,
        key="forecast_interval"
    )

    if resolution == "Daily":

        hx = hist["date"]

        hy = hist["actual_orders"]

        px = pred["date"]

        py = pred["predicted_orders"]

        lower = pred["lower_95"]

        upper = pred["upper_95"]

    else:

        historical_weekly = (

            hist.assign(

                week_start=hist["date"]
                - pd.to_timedelta(
                    hist["date"].dt.weekday,
                    unit="D"
                )

            )

            .groupby("week_start")[
                "actual_orders"
            ]

            .sum()

            .reset_index()

        )

        hx = historical_weekly["week_start"]

        hy = historical_weekly["actual_orders"]

        px = weeks["week_start"]

        py = weeks["predicted_orders"]

        lower = weeks["lower_95"]

        upper = weeks["upper_95"]

    fig = go.Figure()

    if show_interval:

        fig.add_trace(

            go.Scatter(

                x=px,

                y=upper,

                mode="lines",

                line=dict(width=0),

                showlegend=False,

                hoverinfo="skip"

            )

        )

        fig.add_trace(

            go.Scatter(

                x=px,

                y=lower,

                mode="lines",

                line=dict(width=0),

                fill="tonexty",

                fillcolor="rgba(201,247,85,0.15)",

                name="Approx. 95% prediction range",

                hoverinfo="skip"

            )

        )

    fig.add_trace(

        go.Scatter(

            x=hx,

            y=hy,

            name="Historical demand",

            mode="lines+markers",

            line=dict(
                color=PURPLE,
                width=3
            ),

            marker=dict(size=5),

            hovertemplate=(
                "%{x|%d %b}<br>"
                "Historical orders: %{y:,.0f}"
                "<extra></extra>"
            )

        )

    )

    # Join historical and forecast lines visually.

    forecast_x = [hx.iloc[-1]] + px.tolist()

    forecast_y = [hy.iloc[-1]] + py.tolist()

    fig.add_trace(

        go.Scatter(

            x=forecast_x,

            y=forecast_y,

            name="Projected demand",

            mode="lines",

            line=dict(
                color=LIME,
                width=4,
                dash="dash"
            ),

            hovertemplate=(
                "%{x|%d %b}<br>"
                "Orders: %{y:,.0f}"
                "<extra></extra>"
            )

        )

    )

    fig.add_vrect(

        x0=px.iloc[0],

        x1=pd.Timestamp(
            "2026-12-20"
        ) + pd.Timedelta(days=1),

        fillcolor="rgba(201,247,85,0.04)",

        line_width=0,

        annotation_text="Forecast period",

        annotation_position="top left"

    )

    fig.update_layout(

        title=f"{selected_city} — Night demand outlook",

        yaxis_title="Night orders",

        hovermode="x unified",

        xaxis=dict(
            rangeslider=dict(visible=False)
        )

    )

    st.plotly_chart(
        style_chart(fig, 470),
        width="stretch"
    )

    st.caption(
        "The selected moving average model projects "
        "a constant demand level based on the final "
        "observed week. The shaded range represents "
        "approximate historical forecast uncertainty."
    )

    st.divider()

    # =====================================================
    # MODEL PERFORMANCE LEADERBOARD
    # =====================================================

    st.subheader("Model tournament")

    st.caption(
        "Three forecasting approaches evaluated using "
        "four walk-forward validation folds."
    )

    st.success(
        f"Selected model: {best_model} — "
        "lowest pooled city-level validation MAE."
    )

    metric_options = {

        "MAE": "mae",

        "RMSE": "rmse",

        "WAPE (%)": "wape_pct"

    }

    metric = st.radio(

        "Compare model performance",

        list(metric_options.keys()),

        horizontal=True,

        key="forecast_metric"

    )

    metric_column = metric_options[metric]

    performance_scope = st.radio(

        "Validation scope",

        ["Pooled city-level", "Selected city"],

        horizontal=True,

        key="forecast_scope"

    )

    if performance_scope == "Pooled city-level":

        comparison = models.copy()

    else:

        comparison = city_metrics[

            city_metrics["city"] == selected_city

        ].copy()

    comparison = comparison.sort_values(
        metric_column
    )

    fig = go.Figure(

        go.Bar(

            x=comparison[metric_column],

            y=comparison["model"],

            orientation="h",

            marker_color=[

                LIME if name == best_model

                else PURPLE

                for name in comparison["model"]

            ],

            text=comparison[
                metric_column
            ].round(2),

            textposition="outside",

            cliponaxis=False

        )

    )

    fig.update_layout(

        title=f"{metric} comparison — lower is better",

        xaxis_title=metric,

        yaxis=dict(autorange="reversed")

    )

    st.plotly_chart(
        style_chart(fig, 300),
        width="stretch"
    )

    st.dataframe(

        comparison[
            [
                "model",
                "mae",
                "rmse",
                "wape_pct",
                "mean_bias"
            ]
        ].round(3),

        hide_index=True,

        width="stretch"

    )

    st.caption(
        "The lime bar marks the globally selected model, "
        "even if another model performs better for an "
        "individual city."
    )

    # =====================================================
    # BACKTEST PERFORMANCE
    # =====================================================

    st.subheader("How accurate were our predictions?")

    chosen_model = st.selectbox(

        "Inspect validation model",

        models["model"].tolist(),

        key="forecast_backtest_model"

    )

    validation = backtest[

        backtest["model"] == chosen_model

    ].copy()

    if selected_city != "All cities":

        validation = validation[

            validation["city"] == selected_city

        ]

    validation = (

        validation.groupby("date")[
            [
                "actual_orders",
                "predicted_orders"
            ]
        ]

        .sum()

        .reset_index()

        .sort_values("date")

    )

    actual = validation["actual_orders"]

    predicted = validation["predicted_orders"]

    mae = np.abs(
        actual - predicted
    ).mean()

    rmse = np.sqrt(

        ((actual - predicted) ** 2).mean()

    )

    wape = (

        np.abs(actual - predicted).sum()

        / actual.sum()

        * 100

    )

    cols = st.columns(3)

    with cols[0]:

        kpi_card(
            "MEAN ABSOLUTE ERROR",
            f"{mae:.2f}",
            "Orders per validation day"
        )

    with cols[1]:

        kpi_card(
            "RMSE",
            f"{rmse:.2f}",
            "Penalises larger errors"
        )

    with cols[2]:

        kpi_card(
            "WAPE",
            f"{wape:.2f}%",
            "Volume-weighted absolute error",
            color=LIME
        )

    fig = go.Figure()

    fig.add_trace(

        go.Scatter(

            x=validation["date"],

            y=actual,

            mode="lines+markers",

            name="Actual orders",

            line=dict(
                color=PURPLE,
                width=3
            )

        )

    )

    fig.add_trace(

        go.Scatter(

            x=validation["date"],

            y=predicted,

            mode="lines+markers",

            name="Predicted orders",

            line=dict(
                color=LIME,
                width=3,
                dash="dash"
            )

        )

    )

    fig.update_layout(

        title="Out-of-sample validation: actual vs predicted",

        yaxis_title="Night orders",

        hovermode="x unified"

    )

    st.plotly_chart(
        style_chart(fig, 370),
        width="stretch"
    )

    st.divider()

    # =====================================================
    # CITY DEMAND DISTRIBUTION
    # =====================================================

    st.subheader("Where will future demand come from?")

    city_forecast = (

        daily[daily["city"] != "All cities"]

        .groupby("city")["predicted_orders"]

        .sum()

        .reset_index()

        .sort_values(
            "predicted_orders",
            ascending=False
        )

    )

    city_forecast["share_pct"] = (

        city_forecast["predicted_orders"]

        / city_forecast["predicted_orders"].sum()

        * 100

    )

    colors = {

        "Bengaluru": LIME,

        "Mumbai": PURPLE,

        "Gurugram": "#60A5FA",

        "Hyderabad": AMBER

    }

    left, right = st.columns([3, 2])

    with left:

        fig = go.Figure(

            go.Bar(

                x=city_forecast["city"],

                y=city_forecast["predicted_orders"],

                marker_color=[

                    colors.get(city, PURPLE)

                    for city in city_forecast["city"]

                ],

                text=[

                    f"{x:,.0f}"

                    for x in city_forecast[
                        "predicted_orders"
                    ]

                ],

                textposition="outside",

                cliponaxis=False,

                customdata=city_forecast[
                    "share_pct"
                ],

                hovertemplate=(

                    "<b>%{x}</b><br>"

                    "Forecast orders: %{y:,.0f}<br>"

                    "Share: %{customdata:.2f}%"

                    "<extra></extra>"

                )

            )

        )

        fig.update_layout(

            title="Four-week forecast by city",

            yaxis_title="Projected orders"

        )

        st.plotly_chart(
            style_chart(fig, 380),
            width="stretch"
        )

    with right:

        fig = go.Figure(

            go.Pie(

                labels=city_forecast["city"],

                values=city_forecast["predicted_orders"],

                hole=0.72,

                marker=dict(

                    colors=[

                        colors.get(city, PURPLE)

                        for city in city_forecast["city"]

                    ]

                ),

                textinfo="percent",

                sort=False

            )

        )

        fig.add_annotation(

            text=(

                f"{city_forecast['predicted_orders'].sum():,.0f}"

                "<br>orders"

            ),

            x=0.5,

            y=0.5,

            font=dict(
                color=WHITE,
                size=21
            ),

            showarrow=False

        )

        fig.update_layout(

            title="Demand share",

            showlegend=False

        )

        st.plotly_chart(
            style_chart(fig, 380),
            width="stretch"
        )

    st.divider()

    # =====================================================
    # PROJECTED PROFITABILITY
    # =====================================================

    st.subheader("Will the next four weeks be profitable?")

    average_cm = (

        projected_cm / forecast_orders

        if forecast_orders > 0 else 0

    )

    target_orders = fin[
        "break_even_orders"
    ].sum()

    demand_coverage = (

        forecast_orders / target_orders * 100

        if target_orders > 0 else 0

    )

    required_growth = (

        max(
            0,
            target_orders / forecast_orders - 1
        ) * 100

        if forecast_orders > 0 else 0

    )

    cols = st.columns(3)

    with cols[0]:

        kpi_card(

            "PROJECTED MARGIN / ORDER",

            f"₹{average_cm:,.2f}",

            "Fully allocated contribution",

            color=GREEN if average_cm >= 0 else RED

        )

    with cols[1]:

        kpi_card(

            "BREAK-EVEN COVERAGE",

            f"{demand_coverage:.2f}%",

            f"Target: {target_orders:,.0f} orders",

            color=GREEN if demand_coverage >= 100 else AMBER

        )

    with cols[2]:

        kpi_card(

            "REQUIRED DEMAND GROWTH",

            f"{required_growth:.2f}%",

            "Above projected demand",

            color=PURPLE

        )

    # Weekly contribution chart

    fig = go.Figure(

        go.Bar(

            x=[

                f"Week {x}"

                for x in fin["forecast_week"]

            ],

            y=fin[
                "projected_contribution_margin"
            ],

            marker_color=[

                GREEN if x >= 0 else RED

                for x in fin[
                    "projected_contribution_margin"
                ]

            ],

            text=[

                money(x)

                for x in fin[
                    "projected_contribution_margin"
                ]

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

        title="Weekly projected contribution margin",

        yaxis_title="Contribution margin (₹)"

    )

    st.plotly_chart(
        style_chart(fig, 350),
        width="stretch"
    )

    # =====================================================
    # BREAK-EVEN DEMAND CHART
    # =====================================================

    fig = go.Figure()

    week_labels = [

        f"Week {week}"

        for week in fin["forecast_week"]

    ]

    fig.add_trace(

        go.Bar(

            x=week_labels,

            y=fin["projected_orders"],

            name="Forecast demand",

            marker_color=LIME,

            text=fin[
                "projected_orders"
            ].round(0),

            textposition="outside"

        )

    )

    fig.add_trace(

        go.Scatter(

            x=week_labels,

            y=fin["break_even_orders"],

            name="Break-even target",

            mode="lines+markers+text",

            line=dict(
                color=RED,
                width=3,
                dash="dash"
            ),

            marker=dict(size=9),

            text=fin[
                "break_even_orders"
            ].round(0),

            textposition="top center"

        )

    )

    fig.update_layout(

        title="Forecast demand vs profitability threshold",

        yaxis_title="Night orders",

        hovermode="x unified"

    )

    st.plotly_chart(
        style_chart(fig, 400),
        width="stretch"
    )

    # =====================================================
    # DYNAMIC BUSINESS INSIGHT
    # =====================================================

    if projected_cm < 0:

        st.error(

            f"{selected_city} is projected to lose "

            f"{money(abs(projected_cm))} "

            f"over the forecast horizon. "

            f"Demand must increase by approximately "

            f"{required_growth:.1f}% above the forecast "

            "to reach break-even, assuming unchanged "

            "unit economics and fixed costs."

        )

    else:

        st.success(

            f"{selected_city} is projected to achieve "

            f"{money(projected_cm)} in positive "

            "contribution margin."

        )

    st.divider()

    # =====================================================
    # FORECAST DETAILS AND DOWNLOADS
    # =====================================================

    st.subheader("Forecast data explorer")

    table_option = st.radio(

        "Choose forecast dataset",

        [

            "Daily forecast",

            "Weekly forecast",

            "Financial projections"

        ],

        horizontal=True,

        key="forecast_table"

    )

    table_options = {

        "Daily forecast": pred,

        "Weekly forecast": weeks,

        "Financial projections": fin

    }

    selected_table = table_options[
        table_option
    ]

    st.dataframe(

        selected_table.round(2),

        hide_index=True,

        width="stretch"

    )

    st.download_button(

        "Download selected forecast CSV",

        data=selected_table.to_csv(
            index=False
        ),

        file_name=(

            f"{selected_city.lower().replace(' ', '_')}"

            f"_{table_option.lower().replace(' ', '_')}.csv"

        ),

        mime="text/csv",

        width="stretch"

    )

    # =====================================================
    # METHODOLOGY
    # =====================================================

    with st.expander("Methodology and forecast limitations"):

        st.markdown("""

        **Training data**

        - 56 days of post-launch night delivery history.
        - Four cities and 29,343 delivered night orders.

        **Model selection**

        - Moving Average.
        - Seasonal Naive.
        - Weekday Average.
        - Four expanding-window, seven-day validation folds.
        - Selected using pooled city-level MAE.

        **Uncertainty estimation**

        - 2,000 simulated forecast paths using centred
          weekly validation residual blocks.
        - Daily and weekly ranges calculated separately
          from simulated demand.
        - Nominal 95% ranges are approximate and are
          based on only four historical validation blocks.

        **Financial assumptions**

        - Historical city-level average order value.
        - Historical variable contribution per order.
        - Unchanged fixed night operating costs.
        - Existing delivery policy and capacity.
        - Combined-city break-even assumes the projected
          city demand mix remains constant.

        **Limitations**

        - Seven-day validation does not independently
          establish four-week forecast accuracy.
        - Forecast errors may increase over longer horizons.
        - No explicit holiday or promotional effects.
        - No adjustment for future changes in customer behaviour.
        - Refund-adjusted profitability is not modelled.
        - The forecast has not been verified against actual
          orders after 22 November 2026.

        """)