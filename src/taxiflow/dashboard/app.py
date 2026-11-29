"""Streamlit dashboard for NYC Yellow Taxi warehouse analytics."""

from pathlib import Path

import duckdb
import plotly.express as px
import requests
import streamlit as st

GITHUB_RELEASE_DB_URL = ""
PROJECT_ROOT = Path(__file__).resolve().parents[3]
LOCAL_DB_PATH = PROJECT_ROOT / "db" / "dev.duckdb"
METRIC_CARD_STYLES = """
<style>
[data-testid="stMetric"] {
    padding: 1rem;
    border: 1px solid #dfe5ec;
    border-radius: 0.75rem;
    background: #ffffff;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
}
</style>
"""


@st.cache_resource
def get_db_connection() -> duckdb.DuckDBPyConnection:
    """Open or download the local DuckDB warehouse and return a read-only connection."""
    if not LOCAL_DB_PATH.exists():
        with st.spinner("Downloading latest DuckDB warehouse from GitHub Releases..."):
            response = requests.get(GITHUB_RELEASE_DB_URL, stream=True, timeout=120)
            response.raise_for_status()
            with open(LOCAL_DB_PATH, "wb") as database_file:
                for chunk in response.iter_content(chunk_size=8192):
                    database_file.write(chunk)
    return duckdb.connect(str(LOCAL_DB_PATH), read_only=True)


def render_page_header() -> None:
    """Render the dashboard title and shared metric styling."""
    st.markdown(
        "<h1 style='text-align: center;'>NYC Yellow Taxi Analytics Dashboard</h1>",
        unsafe_allow_html=True,
    )
    st.markdown(METRIC_CARD_STYLES, unsafe_allow_html=True)


def render_dataset_summary() -> None:
    """Display the dashboard's data and transformation summary."""
    info_columns = st.columns(3)
    for column, label, value in zip(
        info_columns,
        ("Dataset", "Warehouse", "Transformations"),
        ("NYC Yellow Taxi", "DuckDB", "dbt"),
    ):
        with column:
            with st.container(border=False):
                st.metric(label, value)


def select_pickup_boroughs(connection: duckdb.DuckDBPyConnection) -> list[str]:
    """Prompt for and validate one or more pickup borough filters."""
    st.sidebar.header("Dashboard filters")
    st.sidebar.caption("Choose the pickup boroughs to include in the analysis.")
    boroughs = [
        row[0]
        for row in connection.execute(
            "SELECT DISTINCT pickup_borough FROM dev.marts.fct_daily_revenue ORDER BY 1"
        ).fetchall()
    ]
    if not boroughs:
        st.warning("No pickup boroughs are available in the warehouse.")
        st.stop()

    selected_boroughs = st.sidebar.multiselect(
        "Pickup Borough", boroughs, default=boroughs[0]
    )
    if not selected_boroughs:
        st.warning("Select at least one borough in the sidebar.")
        st.stop()
    return selected_boroughs


def load_revenue_data(
    connection: duckdb.DuckDBPyConnection,
    selected_boroughs: list[str],
):
    """Load filtered daily revenue facts as a pandas DataFrame."""
    placeholders = ",".join(["?"] * len(selected_boroughs))
    return connection.execute(
        f"""
        SELECT
            pickup_date,
            pickup_borough,
            payment_type_description,
            total_trips,
            total_revenue,
            total_tip_revenue,
            avg_duration_minutes
        FROM dev.marts.fct_daily_revenue
        WHERE pickup_borough IN ({placeholders})
        """,
        selected_boroughs,
    ).df()


def format_compact_metric(value: float, currency: bool = False) -> str:
    """Format a metric with compact K, M, or B suffixes."""
    sign = "-" if value < 0 else ""
    prefix = "$" if currency else ""
    magnitude = abs(value)
    # Use K, M, and B suffixes at 1 thousand, 1 million, and 1 billion.
    for scale, suffix in ((1_000_000_000, "B"), (1_000_000, "M"), (1_000, "K")):
        if magnitude >= scale:
            return f"{sign}{prefix}{magnitude / scale:,.2f}{suffix}"
    return f"{sign}{prefix}{magnitude:,.2f}" if currency else f"{sign}{magnitude:,.0f}"


def render_metrics(data) -> None:
    """Render headline trip, revenue, tip, and duration metrics."""
    col1, col2, col3, col4 = st.columns(4)
    total_trips = data["total_trips"].sum()
    total_revenue = data["total_revenue"].sum()
    total_tips = data["total_tip_revenue"].sum()
    col1.metric(
        "Total Trips",
        format_compact_metric(total_trips),
        help=f"Exact total: {total_trips:,.0f}",
    )
    col2.metric(
        "Total Revenue",
        format_compact_metric(total_revenue, currency=True),
        help=f"Exact total: ${total_revenue:,.2f}",
    )
    col3.metric(
        "Total Tips",
        format_compact_metric(total_tips, currency=True),
        help=f"Exact total: ${total_tips:,.2f}",
    )
    col4.metric("Avg Trip Duration", f"{data['avg_duration_minutes'].mean():.1f} min")


def render_daily_revenue_chart(data) -> None:
    """Render daily revenue trends by pickup borough."""
    daily = data.groupby(["pickup_date", "pickup_borough"], as_index=False)[
        "total_revenue"
    ].sum()
    fig_line = px.line(
        daily,
        x="pickup_date",
        y="total_revenue",
        color="pickup_borough",
        markers=True,
        color_discrete_sequence=px.colors.qualitative.Safe,
    )
    fig_line.update_traces(line={"width": 3}, marker={"size": 6})
    fig_line.update_layout(
        title={"text": "Daily revenue trend", "x": 0.04, "xanchor": "left"},
        template="plotly_white",
        height=390,
        margin={"l": 16, "r": 16, "t": 64, "b": 16},
        legend={"title": None, "orientation": "h", "y": -0.2},
        hovermode="x unified",
        xaxis={"title": None, "showgrid": False},
        yaxis={"title": None, "tickprefix": "$", "tickformat": ",.0f", "gridcolor": "#edf1f7"},
        font={"family": "sans-serif", "color": "#334155"},
    )
    st.plotly_chart(fig_line, use_container_width=True)


def render_payment_type_chart(data) -> None:
    """Render trip volume by payment type."""
    payment_totals = (
        data.groupby("payment_type_description", as_index=False)["total_trips"]
        .sum()
        .sort_values("total_trips", ascending=True)
    )
    fig_bar = px.bar(
        payment_totals,
        x="total_trips",
        y="payment_type_description",
        orientation="h",
        text="total_trips",
        color_discrete_sequence=["#f59e0b"],
    )
    fig_bar.update_traces(
        texttemplate="%{text:,.0f}",
        textposition="outside",
        marker={"cornerradius": 8},
        cliponaxis=False,
    )
    fig_bar.update_layout(
        title={"text": "Trips by payment type", "x": 0.04, "xanchor": "left"},
        template="plotly_white",
        height=390,
        margin={"l": 16, "r": 48, "t": 64, "b": 16},
        showlegend=False,
        xaxis={"title": None, "showgrid": True, "gridcolor": "#edf1f7", "rangemode": "tozero"},
        yaxis={"title": None, "showgrid": False},
        font={"family": "sans-serif", "color": "#334155"},
    )
    st.plotly_chart(fig_bar, use_container_width=True)


def render_charts(data) -> None:
    """Render the dashboard chart section."""
    st.markdown("### Performance at a glance")
    revenue_column, payment_column = st.columns(2)
    with revenue_column:
        render_daily_revenue_chart(data)
    with payment_column:
        render_payment_type_chart(data)


def main() -> None:
    """Configure and run the Streamlit dashboard."""
    st.set_page_config(page_title="NYC Taxi Analytics", page_icon="", layout="wide")
    render_page_header()
    render_dataset_summary()

    connection = get_db_connection()
    selected_boroughs = select_pickup_boroughs(connection)
    data = load_revenue_data(connection, selected_boroughs)

    st.caption(f"Showing data for {len(selected_boroughs)} borough(s)")
    render_metrics(data)
    render_charts(data)


if __name__ == "__main__":
    main()
