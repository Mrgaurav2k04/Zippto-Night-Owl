
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import hashlib

from components.assistant import render_ask
from components.customers import render_customers
from components.forecast import render_forecast
from components.decision import render_decision
from components.experiment import render_experiment
from components.operations import (
    render_profitability,
    render_demand,
    render_store_drilldown
)
from pathlib import Path

# =====================================================
# 1. PAGE CONFIGURATION
# =====================================================

st.set_page_config(
    page_title="Night Owl Intelligence",
    page_icon="🌙",
    layout="wide",
    initial_sidebar_state="expanded"
)

BASE_DIR = Path(__file__).resolve().parent

DATA_DIR = BASE_DIR / "data"

ASSETS_DIR = BASE_DIR / "assets"

LIME = "#C9F755"
PURPLE = "#A78BFA"
CORAL = "#FB7185"
WHITE = "#F8FAFC"
BLUE = "#60A5FA"


# =====================================================
# 2. LOAD CSS
# =====================================================

css_path = ASSETS_DIR / "style.css"

if css_path.exists():

    st.html(
        f"<style>{css_path.read_text(encoding='utf-8')}</style>",
        
    )


# =====================================================
# 3. LOAD DATA
# =====================================================

@st.cache_data
def load_data():

    df = pd.read_parquet(
        DATA_DIR / "dashboard_facts.parquet"
    )

    df["order_date"] = pd.to_datetime(
        df["order_date"]
    )

    return df


if not (DATA_DIR / "dashboard_facts.parquet").exists():

    st.error("Dashboard data not found.")

    st.stop()

df = load_data()


# =====================================================
# 4. HELPER FUNCTIONS
# =====================================================

def money(value):

    sign = "-" if value < 0 else ""

    value = abs(value)

    if value >= 10000000:

        return (
            f"{sign}₹{value / 10000000:.2f} Cr"
        )

    if value >= 100000:

        return (
            f"{sign}₹{value / 100000:.2f} L"
        )

    if value >= 1000:

        return (
            f"{sign}₹{value / 1000:.2f} K"
        )

    return f"{sign}₹{value:,.2f}"


def kpi_card(
    label,
    value,
    description,
    color=WHITE,
    highlight=False
):

    card_class = (
        "kpi-card kpi-highlight"
        if highlight
        else "kpi-card"
    )

    value_color = (
        "#101421" if highlight else color
    )

    st.html(

        f"""
        <div class="{card_class}">

            <div class="kpi-label">
                {label}
            </div>

            <div class="kpi-value"
                 style="color:{value_color};">

                {value}

            </div>

            <div class="kpi-description">
                {description}
            </div>

        </div>
        """,

        
    )


def style_chart(fig, height=350):

    fig.update_layout(

        template="plotly_dark",

        paper_bgcolor="rgba(0,0,0,0)",

        plot_bgcolor="rgba(0,0,0,0)",

        font=dict(
            color="#CBD5E1",
            size=12
        ),

        title_font=dict(
            size=18,
            color=WHITE
        ),

        margin=dict(
            l=20, r=20, t=55, b=25
        ),

        height=height,

        legend=dict(
            orientation="h",
            y=1.05,
            x=0
        ),

        xaxis=dict(
            gridcolor="#252C3D"
        ),

        yaxis=dict(
            gridcolor="#252C3D"
        )
    )
    fig.update_layout(

    transition=dict(

        duration=450,

        easing="cubic-in-out"
        )
    )
    return fig


# =====================================================
# 5. SIDEBAR FILTERS
# =====================================================

with st.sidebar:

    st.html(

        '<div class="brand">nightowl.</div>'
        '<div class="brand-subtitle">'
        'ZIP P TO INTELLIGENCE'
        '</div>',

        
    )

    st.divider()

    st.subheader("Dashboard filters")

    cities = sorted(df["city"].unique())

    selected_cities = st.multiselect(
        "City",
        options=cities,
        default=cities
    )

    selected_band = st.radio(
        "Hour band",
        ["Night", "Day", "Both"],
        index=0
    )

    weeks = sorted(df["launch_week"].unique())

    selected_weeks = st.multiselect(
        "Week",
        options=weeks,
        default=weeks
    )

    selected_groups = st.multiselect(

        "Experiment group",

        ["control", "free_delivery"],

        default=["control", "free_delivery"],

        format_func=lambda x: (
            "Control"
            if x == "control"
            else "Free delivery"
        )
    )

    st.divider()

    st.caption("Analysis period")

    st.write("28 Sep - 22 Nov 2026")

    st.caption("All timestamps in IST")


# =====================================================
# 6. FILTER DATA
# =====================================================

filtered = df.loc[

    df["city"].isin(selected_cities)

    & df["launch_week"].isin(selected_weeks)

    & df["experiment_group"].isin(
        selected_groups
    )

].copy()

if selected_band != "Both":

    filtered = filtered.loc[
        filtered["hour_band"] == selected_band
    ]

if filtered.empty:

    st.warning(
        "No orders match the selected filters."
    )

    st.stop()


# =====================================================
# 7. CALCULATE KPIs
# =====================================================

orders = filtered["total_orders"].sum()

gmv = filtered["gross_gmv"].sum()

net_gmv = filtered["net_gmv"].sum()

total_cm = filtered["contribution_margin"].sum()

aov = gmv / orders

cm_per_order = total_cm / orders

on_time = (
    100 * filtered["on_time_orders"].sum()
    / orders
)

refund_rate = (
    100 * filtered["refunds"].sum() / gmv
)

customer_orders = (
    filtered.groupby("customer_key")["total_orders"]
    .sum()
)

repeat_rate = (

    100 * (customer_orders >= 2).sum()

    / len(customer_orders)
)



# =====================================================
# 8. TOP NAVIGATION
# =====================================================

page = st.radio(

    "Dashboard navigation",

    options=[

        "Overview",

        "Profitability",

        "City & Stores",

        "Demand Analytics",

        "Experiment Lab",

        "Decision Lab",

        "Forecast Studio",

        "Customer Intelligence",

        "Ask NightOwl"
    ],

    horizontal=True,

    label_visibility="collapsed",

    key="active_page"
)


# Create a page key based on current filters.
# A changed key helps remount the visual container.

view_state = (

    page,

    tuple(sorted(selected_cities)),

    selected_band,

    tuple(sorted(selected_weeks)),

    tuple(sorted(selected_groups))
)

view_hash = hashlib.md5(

    str(view_state).encode("utf-8")

).hexdigest()[:12]


# =====================================================
# 9. OVERVIEW PAGE
# =====================================================

def render_overview():

    st.html(
        """
        <div class="hero-banner">

            <div class="hero-kicker">
                ZIPPTO INTELLIGENCE / 2026
            </div>

            <div class="hero-title">

                Beyond midnight.<br>

                <span class="accent">
                    Beyond the numbers.
                </span>

            </div>

            <div class="hero-description">

                Discover the relationship between
                customer demand, operational efficiency
                and the profitability of rapid delivery.

            </div>

        </div>
        """
    )

    st.caption(

        f"{selected_band} orders | "

        f"{len(selected_cities)} cities | "

        f"{len(selected_weeks)} weeks selected"
    )


    # KPI Cards

    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "TOTAL ORDERS",

            f"{orders:,.0f}",

            "Delivered transactions",

            highlight=True
        )

    with c2:

        kpi_card(

            "GROSS GMV",

            money(gmv),

            "Total merchandise value"
        )

    with c3:

        kpi_card(

            "CONTRIBUTION MARGIN",

            money(total_cm),

            "After operating costs",

            LIME if total_cm >= 0 else CORAL
        )


    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "AVERAGE ORDER VALUE",

            f"₹{aov:.2f}",

            "Gross GMV per order"
        )

    with c2:

        kpi_card(

            "MARGIN PER ORDER",

            money(cm_per_order),

            "Fully allocated contribution",

            LIME if cm_per_order >= 0 else CORAL
        )

    with c3:

        kpi_card(

            "ON-TIME DELIVERY",

            f"{on_time:.2f}%",

            "Delivered within promised time",

            LIME
        )


    c1, c2, c3 = st.columns(3)

    with c1:

        kpi_card(

            "REPEAT RATE",

            f"{repeat_rate:.2f}%",

            "2+ orders within current selection",

            PURPLE
        )

    with c2:

        kpi_card(

            "NET GMV",

            money(net_gmv),

            "After reconciled refunds"
        )

    with c3:

        kpi_card(

            "REFUND RATE",

            f"{refund_rate:.2f}%",

            "Refunded GMV / Gross GMV"
        )


    # Weekly performance

    st.subheader("The midnight pulse")

    weekly = (

        filtered.groupby(

            ["launch_week", "hour_band"],

            as_index=False
        )

        .agg(

            orders=("total_orders", "sum"),

            cm=("contribution_margin", "sum")
        )

        .sort_values("launch_week")
    )

    weekly["cm_per_order"] = (

        weekly["cm"] / weekly["orders"]
    )

    colors = {

        "Night": PURPLE,

        "Day": LIME
    }

    c1, c2 = st.columns(2)

    with c1:

        fig = px.area(

            weekly,

            x="launch_week",

            y="orders",

            color="hour_band",

            color_discrete_map=colors,

            title="Weekly Order Demand",

            labels={

                "launch_week": "Week",

                "orders": "Orders",

                "hour_band": "Hour band"
            }
        )

        fig.update_traces(

            line=dict(width=3)
        )

        fig.update_xaxes(dtick=1)

        st.plotly_chart(

            style_chart(fig),

            width="stretch",

            key="overview_demand"
        )

    with c2:

        fig = px.line(

            weekly,

            x="launch_week",

            y="cm_per_order",

            color="hour_band",

            markers=True,

            color_discrete_map=colors,

            title="Weekly Margin per Order",

            labels={

                "launch_week": "Week",

                "cm_per_order": "Margin (₹)",

                "hour_band": "Hour band"
            }
        )

        fig.add_hline(

            y=0,

            line_dash="dash",

            line_color=CORAL
        )

        fig.update_xaxes(dtick=1)

        st.plotly_chart(

            style_chart(fig),

            width="stretch",

            key="overview_margin"
        )


# =====================================================
# 10. CITY INTELLIGENCE PAGE
# =====================================================

def render_city_intelligence():

    st.title("City intelligence")

    st.caption(
        "Compare markets and investigate "
        "individual store performance."
    )

    city_summary = (

        filtered.groupby(

            "city",

            as_index=False
        )

        .agg(

            orders=("total_orders", "sum"),

            gmv=("gross_gmv", "sum"),

            cm=("contribution_margin", "sum")
        )
    )

    city_summary["cm_per_order"] = (

        city_summary["cm"]

        / city_summary["orders"]
    )

    city_summary = city_summary.sort_values(

        "cm_per_order"
    )

    c1, c2 = st.columns(2)

    with c1:

        fig = go.Figure(go.Bar(

            x=city_summary["cm_per_order"],

            y=city_summary["city"],

            orientation="h",

            marker_color=[

                LIME if value >= 0 else CORAL

                for value
                in city_summary["cm_per_order"]

            ],

            text=[

                f"₹{value:.2f}"

                for value
                in city_summary["cm_per_order"]

            ],

            textposition="outside",

            constraintext="none",

            cliponaxis=False,

            textfont=dict(
                size=13,
                color="#F8FAFC"
            )
        ))
        fig = style_chart(fig)
        fig.update_layout(

            title="Contribution Margin per City",

            xaxis_title="Margin per order (₹)",

            transition=dict(duration=0),

            uniformtext_minsize=12,

            uniformtext_mode="show",

            margin=dict(l=110, r=70, t=60, b=50)
        )
        fig.update_xaxes(

            zeroline=True,

            zerolinecolor="#64748B",

            zerolinewidth=1

        )
        st.plotly_chart(

            fig,

            width="stretch",

            key="city_margin"
        )

    with c2:

        fig = px.bar(

            city_summary,

            x="city",

            y="orders",

            title="Orders by City",

            color="city",

            color_discrete_sequence=[

                LIME, PURPLE, BLUE, CORAL
            ]
        )

        fig.update_layout(

            showlegend=False
        )

        st.plotly_chart(

            style_chart(fig),

            width="stretch",

            key="city_orders"
        )

    worst_city = city_summary.iloc[0]

    st.html(

        f"""
        <div class="insight-card">

            <div class="insight-label">
                MARKET INTELLIGENCE
            </div>

            {worst_city['city']} has the lowest
            contribution margin among the selected
            cities, at
            ₹{worst_city['cm_per_order']:.2f} per order.

        </div>
        """
    )

    render_store_drilldown(

        filtered,

        style_chart,

        money
    )


# =====================================================
# 11. PAGE ROUTER
# =====================================================

with st.container(key=f"view_{view_hash}"):

    if page == "Overview":

        render_overview()


    elif page == "Profitability":

        st.title("Profitability intelligence")

        st.caption(
            "Understand revenue, costs "
            "and contribution margins."
        )

        c1, c2, c3 = st.columns(3)

        with c1:

            kpi_card(

                "NET REVENUE",

                money(
                    filtered["net_revenue"].sum()
                ),

                "Revenue from goods and delivery",

                highlight=True
            )

        with c2:

            kpi_card(

                "VARIABLE CONTRIBUTION",

                money(
                    filtered["variable_cm"].sum()
                ),

                "Before fixed operating costs"
            )

        with c3:

            kpi_card(

                "CONTRIBUTION MARGIN",

                money(total_cm),

                "After allocated fixed costs",

                LIME if total_cm >= 0 else CORAL
            )

        render_profitability(

            filtered,

            style_chart,

            money
        )


    elif page == "City & Stores":

        render_city_intelligence()


    elif page == "Demand Analytics":

        st.title("Demand intelligence")

        st.caption(

            "Explore when customers order "

            "and how demand changes across weeks."
        )

        render_demand(

            filtered,

            style_chart
        )
    elif page == "Experiment Lab":

        render_experiment(

            DATA_DIR,

            style_chart,

            kpi_card,

            money
        )
    elif page == "Decision Lab":

        render_decision(
            DATA_DIR,
            style_chart,
            kpi_card,
            money
        )
    elif page == "Forecast Studio":

        render_forecast(
            DATA_DIR,
            style_chart,
            kpi_card,
            money
        )
    elif page == "Customer Intelligence":

        render_customers(
            DATA_DIR,
            style_chart,
            kpi_card,
            money
        )
    elif page == "Ask NightOwl":

        render_ask(DATA_DIR)
# =====================================================
# 12. FOOTER
# =====================================================

st.divider()

st.caption(

    "Night Owl Intelligence • "

    "Zippto Data Analytics Project • "

    "All financial values in INR"

)
