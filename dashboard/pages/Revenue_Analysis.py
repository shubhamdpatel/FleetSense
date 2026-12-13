
import os
from datetime import timedelta
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="FleetSense - Revenue Analysis",
    page_icon="💰",
    layout="wide",
)

st.title("Revenue Analysis")
st.caption("NYC Yellow Taxi | 2025")


# --------------------------------------------------
# DATABASE CONFIGURATION
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parents[2]

# Default database for local development
DEFAULT_DB_PATH = (
    PROJECT_ROOT / "data" / "warehouse" / "fleetsense.duckdb"
)

# Read deployment database path from environment variable
configured_db_path = os.getenv("FLEETSENSE_DB_PATH")

# If not available, check Streamlit secrets
if not configured_db_path:
    try:
        configured_db_path = st.secrets["FLEETSENSE_DB_PATH"]
    except (KeyError, FileNotFoundError):
        configured_db_path = None

# Use configured database or local default
if configured_db_path:
    DB_PATH = Path(configured_db_path)

    if not DB_PATH.is_absolute():
        DB_PATH = PROJECT_ROOT / DB_PATH
else:
    DB_PATH = DEFAULT_DB_PATH

if not DB_PATH.exists():
    st.error(f"Database not found: {DB_PATH}")
    st.stop()


# --------------------------------------------------
# DATABASE CONNECTION
# --------------------------------------------------

TEMP_DIR = PROJECT_ROOT / "data" / "warehouse" / "duckdb_temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

con = duckdb.connect(
    str(DB_PATH),
    read_only=True,
    config={
        "threads": "1",
        "preserve_insertion_order": "false",
        "temp_directory": TEMP_DIR.as_posix(),
        "memory_limit": "2GB",
    },
)


# --------------------------------------------------
# CHECK SUMMARY TABLE
# --------------------------------------------------

table_exists = con.execute("""
    SELECT COUNT(*)
    FROM information_schema.tables
    WHERE table_name = 'dashboard_daily_zone_summary'
""").fetchone()[0]

if not table_exists:
    st.error(
        "Dashboard summary table not found. "
        "Please run build_dashboard_summary.py first."
    )
    con.close()
    st.stop()


# --------------------------------------------------
# DATE FILTER
# --------------------------------------------------

min_date, max_date = con.execute("""
    SELECT MIN(trip_date), MAX(trip_date)
    FROM dashboard_daily_zone_summary
""").fetchone()

if min_date is None or max_date is None:
    st.error("No dashboard summary data found.")
    con.close()
    st.stop()

selected_dates = st.date_input(
    "Select date range",
    value=(min_date, max_date),
    min_value=min_date,
    max_value=max_date,
)

if not isinstance(selected_dates, (tuple, list)) or len(selected_dates) != 2:
    st.info("Please select both a start date and an end date.")
    con.close()
    st.stop()

start_date, end_date = selected_dates

if start_date > end_date:
    st.error("Start date cannot be after end date.")
    con.close()
    st.stop()

end_date_exclusive = end_date + timedelta(days=1)

params = [start_date, end_date_exclusive]


# --------------------------------------------------
# REVENUE KPIs
# --------------------------------------------------

st.subheader("Revenue KPIs")

kpi = con.execute("""
    SELECT
        SUM(total_trips),
        SUM(base_fare),
        SUM(revenue_with_charges),
        SUM(total_tips)
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
""", params).fetchone()

total_trips, base_fare, revenue_with_charges, total_tips = kpi

total_trips = total_trips or 0
base_fare = base_fare or 0
revenue_with_charges = revenue_with_charges or 0
total_tips = total_tips or 0

additional_charges = revenue_with_charges - base_fare

col1, col2, col3 = st.columns(3)

col1.metric("Total Trips", f"{total_trips:,.0f}")
col2.metric("Base Fare", f"${base_fare:,.2f}")
col3.metric("Revenue with Charges", f"${revenue_with_charges:,.2f}")

col4, col5 = st.columns(2)

col4.metric("Additional Charges", f"${additional_charges:,.2f}")
col5.metric("Total Tips", f"${total_tips:,.2f}")


# --------------------------------------------------
# REVENUE BREAKDOWN
# --------------------------------------------------

st.divider()
st.subheader("Revenue Breakdown")

breakdown = con.execute("""
    SELECT
        SUM(base_fare),
        SUM(extra_charges),
        SUM(tolls),
        SUM(improvement_surcharge),
        SUM(congestion_surcharge),
        SUM(airport_fee),
        SUM(cbd_congestion_fee)
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
""", params).fetchone()

breakdown_data = pd.DataFrame({
    "Revenue Component": [
        "Base Fare",
        "Extra Charges",
        "Tolls",
        "Improvement Surcharge",
        "Congestion Surcharge",
        "Airport Fee",
        "CBD Congestion Fee",
    ],
    "Amount": [value or 0 for value in breakdown],
})

st.bar_chart(
    breakdown_data.set_index("Revenue Component")[["Amount"]]
)

st.dataframe(
    breakdown_data,
    hide_index=True,
    use_container_width=True,
)


# --------------------------------------------------
# MONTHLY REVENUE TREND
# --------------------------------------------------

st.divider()
st.subheader("Monthly Revenue Trend")

monthly_data = con.execute("""
    SELECT
        STRFTIME(trip_date, '%Y-%m') AS month,
        SUM(base_fare) AS base_fare,
        SUM(revenue_with_charges) AS revenue_with_charges
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY month
    ORDER BY month
""", params).fetchdf()

if not monthly_data.empty:
    monthly_chart = monthly_data.set_index("month")[
        ["base_fare", "revenue_with_charges"]
    ]

    st.line_chart(monthly_chart)

    st.dataframe(
        monthly_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No monthly revenue data available.")


# --------------------------------------------------
# REVENUE BY BOROUGH
# --------------------------------------------------

st.divider()
st.subheader("Revenue by Borough")

borough_data = con.execute("""
    SELECT
        borough,
        SUM(base_fare) AS base_fare,
        SUM(revenue_with_charges) AS revenue_with_charges
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY borough
    ORDER BY revenue_with_charges DESC
""", params).fetchdf()

if not borough_data.empty:
    borough_chart = borough_data.copy()
    borough_chart["borough"] = borough_chart["borough"].fillna("Unknown")

    st.bar_chart(
        borough_chart.set_index("borough")[["revenue_with_charges"]]
    )

    st.dataframe(
        borough_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No borough revenue data available.")


# --------------------------------------------------
# TOP 10 REVENUE-GENERATING PICKUP ZONES
# --------------------------------------------------

st.divider()
st.subheader("Top 10 Revenue-Generating Pickup Zones")

top_zones = con.execute("""
    SELECT
        borough,
        zone,
        SUM(total_trips) AS total_trips,
        SUM(revenue_with_charges) AS revenue_with_charges
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY borough, zone
    ORDER BY revenue_with_charges DESC
    LIMIT 10
""", params).fetchdf()

if not top_zones.empty:
    zone_chart_data = top_zones.copy()

    zone_chart_data["zone_label"] = (
        zone_chart_data["zone"].fillna("Unknown")
        + " ("
        + zone_chart_data["borough"].fillna("Unknown")
        + ")"
    )

    st.bar_chart(
        zone_chart_data.set_index("zone_label")[["revenue_with_charges"]]
    )

    st.dataframe(
        top_zones,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No pickup zone revenue data available.")


# --------------------------------------------------
# FOOTNOTE
# --------------------------------------------------

st.caption(
    "Revenue with charges includes base fare, extra charges, tolls, "
    "improvement surcharge, congestion surcharge, airport fee, and "
    "CBD congestion fee. Tips are reported separately. MTA tax is excluded."
)

con.close()
