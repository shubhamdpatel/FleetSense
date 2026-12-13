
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
    page_title="FleetSense - Executive Overview",
    page_icon="🚕",
    layout="wide",
)

st.title("Executive Overview")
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
    SELECT
        MIN(trip_date),
        MAX(trip_date)
    FROM dashboard_daily_zone_summary
""").fetchone()

if min_date is None or max_date is None:
    st.error("No 2025 trip data found.")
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
# EXECUTIVE KPIs
# --------------------------------------------------

kpis = con.execute("""
    SELECT
        COALESCE(SUM(total_trips), 0) AS total_trips,
        COALESCE(SUM(base_fare), 0) AS base_fare,
        COALESCE(SUM(revenue_with_charges), 0) AS revenue_with_charges,
        CASE
            WHEN SUM(distance_count) > 0
            THEN SUM(distance_sum) / SUM(distance_count)
            ELSE 0
        END AS avg_trip_distance
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
""", params).fetchone()

total_trips, base_fare, revenue, avg_distance = kpis

st.subheader("Business Overview")

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Trips", f"{total_trips:,.0f}")
col2.metric("Base Fare", f"${base_fare:,.2f}")
col3.metric("Revenue with Charges", f"${revenue:,.2f}")
col4.metric("Average Trip Distance", f"{avg_distance:,.2f} miles")


# --------------------------------------------------
# DAILY TRIP TREND
# --------------------------------------------------

st.divider()
st.subheader("Daily Trip Demand")

daily_data = con.execute("""
    SELECT
        trip_date,
        SUM(total_trips) AS total_trips
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY trip_date
    ORDER BY trip_date
""", params).fetchdf()

if not daily_data.empty:
    daily_data["trip_date"] = pd.to_datetime(daily_data["trip_date"])
    daily_data = daily_data.set_index("trip_date")

    st.line_chart(daily_data["total_trips"])
else:
    st.info("No trips found for the selected date range.")


# --------------------------------------------------
# FOOTNOTE
# --------------------------------------------------

st.caption(
    "Revenue with charges includes base fare, tolls, extra, "
    "improvement surcharge, congestion surcharge, airport fee, "
    "and CBD congestion fee. Tips and MTA tax are excluded."
)

con.close()
