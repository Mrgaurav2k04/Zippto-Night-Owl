import streamlit as st
import pandas as pd
import numpy as np
import plotly.graph_objects as go
import math


GREEN = "#4ADE80"
RED = "#FB7185"
LIME = "#C9F755"
PURPLE = "#A78BFA"
WHITE = "#F8FAFC"


def render_decision(data_dir, style_chart, kpi_card, money):

    st.title("CFO Decision Lab")

    st.caption(
        "Test business strategies, simulate profitability "
        "and discover what it takes to make nights sustainable."
    )

    facts = pd.read_parquet(
        data_dir / "dashboard_facts.parquet"
    )

    night = facts[
        facts["hour_band"] == "Night"
    ].copy()

    scenarios = pd.read_csv(
        data_dir / "experiment_policy_scenarios.csv"
    )

    st.info(
        "This lab uses its own scenario controls and the complete "
        "eight-week night delivery dataset."
    )

    # =====================================================
    # DELIVERY POLICY COMPARISON
    # =====================================================

    st.subheader("01 — Choose your strategy")

    scenario_names = {
        "Observed experiment": "Observed mix",
        "All customers pay delivery fee": "Paid delivery",
        "All customers receive free delivery": "Free delivery"
    }

    scenarios["policy"] = scenarios["scenario"].map(
        scenario_names
    )

    scenario_cols = st.columns(3)

    for i, (_, row) in enumerate(scenarios.iterrows()):

        margin = row["expected_total_cm"]

        with scenario_cols[i]:

            kpi_card(
                row["policy"].upper(),
                money(margin),
                f'{row["expected_orders"]:,.0f} expected orders',
                color=GREEN if margin >= 0 else RED
            )

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            x=scenarios["policy"],
            y=scenarios["expected_total_cm"],
            marker_color=[
                GREEN if x >= 0 else RED
                for x in scenarios["expected_total_cm"]
            ],
            text=[
                money(x)
                for x in scenarios["expected_total_cm"]
            ],
            textposition="outside",
            cliponaxis=False,
            customdata=scenarios[
                ["expected_orders", "expected_cm_per_order"]
            ],
            hovertemplate=(
                "<b>%{x}</b><br>"
                "Contribution: ₹%{y:,.0f}<br>"
                "Orders: %{customdata[0]:,.0f}<br>"
                "Margin/order: ₹%{customdata[1]:,.2f}"
                "<extra></extra>"
            )
        )
    )

    fig.add_hline(
        y=0,
        line_color=WHITE,
        line_dash="dash"
    )

    fig.update_layout(
        title="Financial impact of delivery policies",
        yaxis_title="Contribution margin (₹)"
    )

    st.plotly_chart(
        style_chart(fig, 380),
        width="stretch"
    )

    st.caption(
        "Policy projections use observed experimental group "
        "rates and assume unchanged capacity and fixed costs. "
        "They are estimates, not guaranteed outcomes."
    )

    st.divider()

    # =====================================================
    # POLICY SIMULATOR
    # =====================================================

    st.subheader("02 — Policy simulator")

    selected_policy = st.radio(
        "Select starting policy",
        scenarios["policy"].tolist(),
        horizontal=True,
        key="decision_policy"
    )

    baseline = scenarios[
        scenarios["policy"] == selected_policy
    ].iloc[0]

    left, right = st.columns(2)

    with left:

        demand_growth = st.slider(
            "Additional demand change (%)",
            min_value=-30,
            max_value=100,
            value=0,
            step=5,
            key="policy_demand"
        )

    with right:

        fixed_saving = st.slider(
            "Fixed operating cost reduction (%)",
            min_value=0,
            max_value=60,
            value=0,
            step=5,
            key="policy_fixed_saving"
        )

    projected_orders = (
        baseline["expected_orders"]
        * (1 + demand_growth / 100)
    )

    projected_variable_cm = (
        baseline["expected_variable_cm"]
        * (1 + demand_growth / 100)
    )

    projected_fixed_cost = (
        baseline["fixed_store_cost"]
        * (1 - fixed_saving / 100)
    )

    projected_cm = (
        projected_variable_cm - projected_fixed_cost
    )

    projected_cm_order = (
        projected_cm / projected_orders
        if projected_orders > 0 else 0
    )

    margin_change = (
        projected_cm - baseline["expected_total_cm"]
    )

    cols = st.columns(4)

    with cols[0]:

        kpi_card(
            "PROJECTED ORDERS",
            f"{projected_orders:,.0f}",
            "Eight-week order volume",
            highlight=True
        )

    with cols[1]:

        kpi_card(
            "PROJECTED MARGIN",
            money(projected_cm),
            "After operating costs",
            color=GREEN if projected_cm >= 0 else RED
        )

    with cols[2]:

        kpi_card(
            "MARGIN PER ORDER",
            f"₹{projected_cm_order:,.2f}",
            "Fully allocated contribution",
            color=GREEN if projected_cm_order >= 0 else RED
        )

    with cols[3]:

        kpi_card(
            "FINANCIAL IMPROVEMENT",
            money(margin_change),
            "Versus selected starting policy",
            color=GREEN if margin_change >= 0 else RED
        )

    if projected_cm >= 0:

        st.success(
            "Profitable scenario: projected demand and cost "
            "savings are sufficient to cover operating costs."
        )

    else:

        st.error(
            f"Loss-making scenario: another "
            f"{money(abs(projected_cm))} in contribution "
            "is required to break even."
        )

    st.divider()

    # =====================================================
    # ADVANCED UNIT ECONOMICS SIMULATOR
    # =====================================================

    st.subheader("03 — Build your own business model")

    st.caption(
        "Adjust operational and commercial assumptions independently."
    )

    cities = sorted(night["city"].unique().tolist())

    selected_cities = st.multiselect(
        "Cities to simulate",
        cities,
        default=cities,
        key="decision_cities"
    )

    if not selected_cities:

        st.warning("Select at least one city.")
        return

    data = night[
        night["city"].isin(selected_cities)
    ].copy()

    base_orders = data["total_orders"].sum()

    base_gmv = data["gross_gmv"].sum()

    base_discounts = data["discounts"].sum()

    base_fee = (
        data["delivery_revenue"].sum() / base_orders
    )

    base_rider = (
        data["rider_cost"].sum() / base_orders
    )

    base_packaging = (
        data["packaging_cost"].sum() / base_orders
    )

    base_fixed = data["fixed_store_cost"].sum()

    base_aov = base_gmv / base_orders

    base_discount_per_order = (
        base_discounts / base_orders
    )

    col1, col2, col3 = st.columns(3)

    with col1:

        custom_growth = st.slider(
            "Order volume change (%)",
            -30, 100, 0, 5,
            key="custom_growth"
        )

        aov_growth = st.slider(
            "Average order value change (%)",
            -20, 30, 0, 5,
            key="custom_aov"
        )

    with col2:

        fee_mode = st.radio(
            "Delivery fee",
            ["Observed average", "Custom fee"],
            key="fee_mode"
        )

        if fee_mode == "Observed average":

            delivery_fee = base_fee

            st.caption(
                f"Current average: ₹{base_fee:.2f}"
            )

        else:

            delivery_fee = st.slider(
                "Delivery fee per order (₹)",
                0, 50, 25, 1,
                key="custom_fee"
            )

        rider_saving = st.slider(
            "Rider cost reduction (%)",
            0, 30, 0, 5,
            key="custom_rider"
        )

    with col3:

        store_saving = st.slider(
            "Store cost reduction (%)",
            0, 60, 0, 5,
            key="custom_store"
        )

        goods_margin = st.slider(
            "Gross margin on goods (%)",
            15, 35, 22, 1,
            key="custom_goods_margin"
        )

    # =====================================================
    # CALCULATE PROJECTED UNIT ECONOMICS
    # =====================================================

    new_orders = (
        base_orders * (1 + custom_growth / 100)
    )

    new_aov = (
        base_aov * (1 + aov_growth / 100)
    )

    new_gmv = new_orders * new_aov

    new_discounts = (
        base_discount_per_order * new_orders
    )

    new_delivery_revenue = (
        delivery_fee * new_orders
    )

    new_net_revenue = (
        (new_gmv - new_discounts)
        * (goods_margin / 100)
        + new_delivery_revenue
    )

    new_rider_cost = (
        base_rider
        * (1 - rider_saving / 100)
        * new_orders
    )

    new_packaging_cost = (
        base_packaging * new_orders
    )

    new_fixed_cost = (
        base_fixed * (1 - store_saving / 100)
    )

    new_variable_cm = (
        new_net_revenue
        - new_rider_cost
        - new_packaging_cost
    )

    new_cm = (
        new_variable_cm - new_fixed_cost
    )

    new_cm_order = new_cm / new_orders

    variable_cm_order = (
        new_variable_cm / new_orders
    )

    current_cm = data["contribution_margin"].sum()

    cols = st.columns(3)

    with cols[0]:

        kpi_card(
            "SIMULATED GMV",
            money(new_gmv),
            f"AOV: ₹{new_aov:,.2f}",
            highlight=True
        )

    with cols[1]:

        kpi_card(
            "SIMULATED CONTRIBUTION",
            money(new_cm),
            f"Change: {money(new_cm - current_cm)}",
            color=GREEN if new_cm >= 0 else RED
        )

    with cols[2]:

        kpi_card(
            "CONTRIBUTION PER ORDER",
            f"₹{new_cm_order:,.2f}",
            f"{new_orders:,.0f} projected orders",
            color=GREEN if new_cm_order >= 0 else RED
        )

    st.caption(
        "Changing the delivery fee does not automatically "
        "change demand. Use the order volume control to "
        "explicitly model that assumption. Discounts and "
        "packaging cost per order are held constant."
    )

    # =====================================================
    # BEFORE VS AFTER
    # =====================================================

    current_values = [
        data["net_revenue"].sum(),
        data["rider_cost"].sum(),
        data["packaging_cost"].sum(),
        data["fixed_store_cost"].sum(),
        current_cm
    ]

    projected_values = [
        new_net_revenue,
        new_rider_cost,
        new_packaging_cost,
        new_fixed_cost,
        new_cm
    ]

    categories = [
        "Net Revenue",
        "Rider Cost",
        "Packaging",
        "Store Cost",
        "Contribution"
    ]

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            name="Current",
            x=categories,
            y=current_values,
            marker_color=PURPLE
        )
    )

    fig.add_trace(
        go.Bar(
            name="Simulated",
            x=categories,
            y=projected_values,
            marker_color=LIME
        )
    )

    fig.add_hline(
        y=0,
        line_color=WHITE,
        line_dash="dash"
    )

    fig.update_layout(
        title="Current business vs simulated business",
        barmode="group",
        yaxis_title="Amount (₹)",
        hovermode="x unified"
    )

    st.plotly_chart(
        style_chart(fig, 420),
        width="stretch"
    )

    st.divider()

    # =====================================================
    # BREAK-EVEN INTELLIGENCE
    # =====================================================

    st.subheader("04 — The road to break-even")

    if variable_cm_order > 0:

        break_even_orders = math.ceil(
            new_fixed_cost / variable_cm_order
        )

        additional_orders = max(
            0,
            break_even_orders - new_orders
        )

        required_growth = max(
            0,
            (break_even_orders / new_orders - 1) * 100
        )

        cols = st.columns(3)

        with cols[0]:

            kpi_card(
                "BREAK-EVEN ORDERS",
                f"{break_even_orders:,}",
                "Required eight-week volume",
                color=LIME
            )

        with cols[1]:

            kpi_card(
                "ADDITIONAL ORDERS",
                f"{math.ceil(additional_orders):,}",
                "Remaining volume gap",
                color=RED if additional_orders > 0 else GREEN
            )

        with cols[2]:

            kpi_card(
                "REQUIRED DEMAND GROWTH",
                f"{required_growth:.2f}%",
                "From simulated demand level",
                color=PURPLE
            )

        x_max = max(
            break_even_orders * 1.5,
            new_orders * 1.5,
            1
        )

        order_range = np.linspace(
            0, x_max, 150
        )

        cm_range = (
            order_range * variable_cm_order
            - new_fixed_cost
        )

        fig = go.Figure()

        fig.add_trace(
            go.Scatter(
                x=order_range,
                y=np.where(
                    cm_range < 0,
                    cm_range,
                    np.nan
                ),
                mode="lines",
                name="Loss zone",
                line=dict(color=RED, width=4),
                fill="tozeroy",
                fillcolor="rgba(251,113,133,0.12)"
            )
        )

        fig.add_trace(
            go.Scatter(
                x=order_range,
                y=np.where(
                    cm_range >= 0,
                    cm_range,
                    np.nan
                ),
                mode="lines",
                name="Profit zone",
                line=dict(color=GREEN, width=4),
                fill="tozeroy",
                fillcolor="rgba(74,222,128,0.12)"
            )
        )

        fig.add_trace(
            go.Scatter(
                x=[new_orders],
                y=[new_cm],
                mode="markers",
                name="Simulated position",
                marker=dict(color=LIME, size=16)
            )
        )

        fig.add_vline(
            x=break_even_orders,
            line_dash="dash",
            line_color=WHITE,
            annotation_text="Break-even"
        )

        fig.add_hline(
            y=0,
            line_color=WHITE
        )

        fig.update_layout(
            title="Demand vs contribution margin",
            xaxis_title="Night orders",
            yaxis_title="Contribution margin (₹)"
        )

        st.plotly_chart(
            style_chart(fig, 430),
            width="stretch"
        )

    else:

        st.error(
            "Variable contribution per order is non-positive. "
            "Increasing demand alone cannot achieve break-even."
        )

    st.divider()

    # =====================================================
    # CITY STRATEGY
    # =====================================================

    st.subheader("05 — City strategy matrix")

    city = pd.read_csv(
        data_dir / "break_even_analysis.csv"
    )

    city = city[
        city["city"].isin(selected_cities)
    ].copy()

    city["break_even_coverage"] = (
        city["avg_orders_per_store_night"]
        / city["break_even_orders"]
        * 100
    )

    city["strategy"] = np.select(
        [
            city["break_even_coverage"] >= 100,
            city["break_even_coverage"] >= 90,
            city["break_even_coverage"] >= 70
        ],
        [
            "Evaluate expansion",
            "Optimise operations",
            "Improve demand density"
        ],
        default="Review night operations"
    )

    fig = go.Figure()

    fig.add_trace(
        go.Bar(
            name="Current demand",
            x=city["city"],
            y=city["avg_orders_per_store_night"],
            marker_color=LIME,
            text=city[
                "avg_orders_per_store_night"
            ].round(1),
            textposition="outside"
        )
    )

    fig.add_trace(
        go.Bar(
            name="Break-even demand",
            x=city["city"],
            y=city["break_even_orders"],
            marker_color=PURPLE,
            text=city["break_even_orders"],
            textposition="outside"
        )
    )

    fig.update_layout(
        title="How close is each city to profitability?",
        barmode="group",
        yaxis_title="Orders per store per night"
    )

    st.plotly_chart(
        style_chart(fig, 400),
        width="stretch"
    )

    for _, row in city.sort_values(
        "break_even_coverage",
        ascending=False
    ).iterrows():

        with st.container(border=True):

            c1, c2, c3 = st.columns([2, 3, 2])

            with c1:

                st.markdown(f"**{row['city']}**")

                st.caption(row["strategy"])

            with c2:

                st.progress(
                    min(
                        float(row["break_even_coverage"]) / 100,
                        1.0
                    )
                )

                st.caption(
                    f"{row['break_even_coverage']:.1f}% "
                    "of break-even demand"
                )

            with c3:

                st.metric(
                    "Orders / store-night",
                    f"{row['avg_orders_per_store_night']:.1f}",
                    delta=(
                        f"{row['order_volume_gap']:.1f} "
                        "gap to target"
                    ),
                    delta_color="off"
                )

    st.caption(
        "City strategies use observed baseline economics. "
        "The 70% and 90% thresholds are decision heuristics, "
        "not statistically estimated cut-offs."
    )

    st.divider()

    # =====================================================
    # EXECUTIVE RECOMMENDATION
    # =====================================================

    st.subheader("06 — Executive recommendation")

    st.markdown("""
    #### Shift from growth at any cost to profitable growth.

    - **Free delivery:** Discontinue the blanket subsidy
      and investigate targeted alternatives.

    - **Bengaluru:** Prioritise operational optimisation
      and run a controlled profitability pilot.

    - **Mumbai:** Improve demand density before expanding
      night operations.

    - **Gurugram and Hyderabad:** Review store-level demand
      and the economics of maintaining four night-enabled
      stores in each city.

    - **Expansion:** Reconsider after demonstrating
      sustainable positive contribution margin.
    """)

    with st.expander("Simulation assumptions and limitations"):

        st.markdown("""
        - The simulation is not a predictive demand model.
        - Higher order volumes assume sufficient capacity.
        - Fixed cost savings are user-defined scenarios.
        - Gross margin follows the supplied cost sheet.
        - Refund-adjusted profitability is not modelled
          in this simulator.
        - City recommendations require operational validation.
        - Historical experimental effects may not persist,
          especially given the observed novelty effect.
        """)

    simulation = pd.DataFrame(
        {
            "metric": [
                "Projected orders",
                "Projected GMV",
                "Projected AOV",
                "Projected net revenue",
                "Projected rider cost",
                "Projected packaging cost",
                "Projected fixed cost",
                "Projected contribution margin",
                "Projected margin per order"
            ],
            "value": [
                new_orders,
                new_gmv,
                new_aov,
                new_net_revenue,
                new_rider_cost,
                new_packaging_cost,
                new_fixed_cost,
                new_cm,
                new_cm_order
            ]
        }
    )

    st.download_button(
        "Download simulated financial results",
        data=simulation.to_csv(index=False),
        file_name="zippto_financial_simulation.csv",
        mime="text/csv",
        width="stretch"
    )