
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
    page_title="FleetSense - Demand Analysis",
    page_icon="📊",
    layout="wide",
)

st.title("Demand Analysis")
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
# DATE FILTER
# --------------------------------------------------

min_date, max_date = con.execute("""
    SELECT MIN(trip_date), MAX(trip_date)
    FROM hourly_demand
    WHERE trip_date >= DATE '2025-01-01'
      AND trip_date < DATE '2026-01-01'
""").fetchone()

if min_date is None or max_date is None:
    st.error("No hourly demand data found for 2025.")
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


# --------------------------------------------------
# LOAD ALL DEMAND SUMMARIES IN ONE QUERY
# --------------------------------------------------

with st.spinner("Loading demand analysis..."):

    summary_data = con.execute("""
        WITH filtered AS MATERIALIZED (
            SELECT
                trip_date,
                trip_hour,
                shift,
                total_trips,
                STRFTIME(trip_date, '%Y-%m') AS month
            FROM hourly_demand
            WHERE trip_date >= ?
              AND trip_date < ?
        ),

        summaries AS (

            -- KPI SUMMARY
            SELECT
                'kpi' AS section,
                NULL::VARCHAR AS label,
                SUM(total_trips) AS total_trips,
                COUNT(DISTINCT trip_date) AS active_days,
                AVG(total_trips) AS average_demand
            FROM filtered

            UNION ALL

            -- HOURLY SUMMARY
            SELECT
                'hourly',
                CAST(trip_hour AS VARCHAR),
                SUM(total_trips),
                NULL::BIGINT,
                NULL::DOUBLE
            FROM filtered
            GROUP BY trip_hour

            UNION ALL

            -- SHIFT SUMMARY
            SELECT
                'shift',
                shift,
                SUM(total_trips),
                NULL::BIGINT,
                NULL::DOUBLE
            FROM filtered
            GROUP BY shift

            UNION ALL

            -- DAILY SUMMARY
            SELECT
                'daily',
                CAST(trip_date AS VARCHAR),
                SUM(total_trips),
                NULL::BIGINT,
                NULL::DOUBLE
            FROM filtered
            GROUP BY trip_date

            UNION ALL

            -- MONTHLY SUMMARY
            SELECT
                'monthly',
                month,
                SUM(total_trips),
                NULL::BIGINT,
                NULL::DOUBLE
            FROM filtered
            GROUP BY month
        )

        SELECT *
        FROM summaries
    """, [start_date, end_date_exclusive]).fetchdf()


# --------------------------------------------------
# PREPARE DATASETS
# --------------------------------------------------

kpi_data = summary_data[
    summary_data["section"] == "kpi"
].iloc[0]

total_trips = kpi_data["total_trips"] or 0
active_days = kpi_data["active_days"] or 0
average_demand = kpi_data["average_demand"] or 0

hourly_data = summary_data[
    summary_data["section"] == "hourly"
].copy()

shift_data = summary_data[
    summary_data["section"] == "shift"
].copy()

daily_data = summary_data[
    summary_data["section"] == "daily"
].copy()

monthly_data = summary_data[
    summary_data["section"] == "monthly"
].copy()


# --------------------------------------------------
# DEMAND KPIs
# --------------------------------------------------

peak_hour_result = None

if not hourly_data.empty:
    hourly_data["trip_hour"] = hourly_data["label"].astype(int)

    peak_hour_result = hourly_data.loc[
        hourly_data["total_trips"].idxmax()
    ]

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Trips", f"{total_trips:,.0f}")
col2.metric("Active Days", f"{active_days:,.0f}")
col3.metric(
    "Average Hourly Zone Demand",
    f"{average_demand:,.0f}",
)

if peak_hour_result is not None:
    peak_hour = int(peak_hour_result["trip_hour"])
    peak_trips = peak_hour_result["total_trips"]

    col4.metric(
        "Peak Demand Hour",
        f"{peak_hour:02d}:00",
        f"{peak_trips:,.0f} trips",
    )
else:
    col4.metric("Peak Demand Hour", "N/A")


# --------------------------------------------------
# HOURLY DEMAND
# --------------------------------------------------

st.divider()
st.subheader("Hourly Taxi Demand")

if not hourly_data.empty:
    hourly_data = hourly_data.sort_values("trip_hour")

    hourly_data["Hour"] = hourly_data["trip_hour"].map(
        lambda hour: f"{hour:02d}:00"
    )

    hourly_chart = hourly_data.set_index("Hour")[["total_trips"]]

    st.bar_chart(hourly_chart)
else:
    st.info("No hourly demand data available.")


# --------------------------------------------------
# DAY VS NIGHT DEMAND
# --------------------------------------------------

st.divider()
st.subheader("Day vs Night Demand")

if not shift_data.empty:
    shift_chart = shift_data.set_index("label")[["total_trips"]]

    st.bar_chart(shift_chart)

    st.dataframe(
        shift_data[["label", "total_trips"]].rename(
            columns={
                "label": "Shift",
                "total_trips": "Total Trips",
            }
        ),
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No shift demand data available.")


# --------------------------------------------------
# DAILY DEMAND TREND
# --------------------------------------------------

st.divider()
st.subheader("Daily Demand Trend")

if not daily_data.empty:
    daily_data["trip_date"] = pd.to_datetime(daily_data["label"])

    daily_chart = daily_data.set_index("trip_date")[["total_trips"]]

    st.line_chart(daily_chart)
else:
    st.info("No daily demand data available.")


# --------------------------------------------------
# MONTHLY DEMAND TREND
# --------------------------------------------------

st.divider()
st.subheader("Monthly Demand Trend")

if not monthly_data.empty:
    monthly_chart = monthly_data.set_index("label")[["total_trips"]]

    st.bar_chart(monthly_chart)
else:
    st.info("No monthly demand data available.")


# --------------------------------------------------
# FOOTNOTE
# --------------------------------------------------

st.caption(
    "Demand figures are aggregated from the hourly_demand table. "
    "Hourly and shift totals combine demand across all zones."
)

con.close()
