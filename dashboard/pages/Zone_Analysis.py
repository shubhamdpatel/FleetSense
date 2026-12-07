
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
    page_title="FleetSense - Zone Analysis",
    page_icon="📍",
    layout="wide",
)

st.title("Zone Analysis")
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
    except Exception:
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
# CHECK SUMMARY TABLES
# --------------------------------------------------

required_tables = [
    "dashboard_daily_zone_summary",
    "dashboard_daily_dropoff_zone_summary",
]

existing_tables = {
    row[0]
    for row in con.execute("SHOW TABLES").fetchall()
}

missing_tables = [
    table for table in required_tables
    if table not in existing_tables
]

if missing_tables:
    st.error(
        "Required dashboard summary tables are missing: "
        + ", ".join(missing_tables)
        + ". Run build_dashboard_summary.py first."
    )
    con.close()
    st.stop()


# --------------------------------------------------
# DATE FILTER
# --------------------------------------------------

date_result = con.execute("""
    SELECT MIN(trip_date), MAX(trip_date)
    FROM dashboard_daily_zone_summary
""").fetchone()

min_date, max_date = date_result

if min_date is None or max_date is None:
    st.error("No dashboard summary data found for 2025.")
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
# ZONE KPIs
# --------------------------------------------------

kpi_result = con.execute("""
    SELECT
        (
            SELECT COALESCE(SUM(total_trips), 0)
            FROM dashboard_daily_zone_summary
            WHERE trip_date >= ? AND trip_date < ?
        ) AS total_trips,

        (
            SELECT COUNT(DISTINCT zone_id)
            FROM dashboard_daily_zone_summary
            WHERE trip_date >= ? AND trip_date < ?
        ) AS active_pickup_zones,

        (
            SELECT COUNT(DISTINCT zone_id)
            FROM dashboard_daily_dropoff_zone_summary
            WHERE trip_date >= ? AND trip_date < ?
        ) AS active_dropoff_zones
""", [
    start_date,
    end_date_exclusive,
    start_date,
    end_date_exclusive,
    start_date,
    end_date_exclusive,
]).fetchone()

total_trips, active_pickup_zones, active_dropoff_zones = kpi_result

col1, col2, col3 = st.columns(3)

col1.metric("Total Trips", f"{total_trips:,.0f}")
col2.metric("Active Pickup Zones", f"{active_pickup_zones:,}")
col3.metric("Active Drop-off Zones", f"{active_dropoff_zones:,}")


# --------------------------------------------------
# PICKUP DEMAND BY BOROUGH
# --------------------------------------------------

st.divider()
st.subheader("Pickup Demand by Borough")

borough_data = con.execute("""
    SELECT
        borough,
        SUM(total_trips) AS pickup_trips
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY borough
    ORDER BY pickup_trips DESC
""", [start_date, end_date_exclusive]).fetchdf()

if not borough_data.empty:
    borough_chart = borough_data.copy()
    borough_chart["borough"] = borough_chart["borough"].fillna("Unknown")
    borough_chart = borough_chart.set_index("borough")[["pickup_trips"]]

    st.bar_chart(borough_chart)

    st.dataframe(
        borough_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No borough pickup data available.")


# --------------------------------------------------
# TOP 10 PICKUP ZONES
# --------------------------------------------------

st.divider()
st.subheader("Top 10 Pickup Zones")

pickup_data = con.execute("""
    SELECT
        borough,
        zone,
        SUM(total_trips) AS pickup_trips
    FROM dashboard_daily_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY borough, zone
    ORDER BY pickup_trips DESC
    LIMIT 10
""", [start_date, end_date_exclusive]).fetchdf()

if not pickup_data.empty:
    pickup_chart = pickup_data.copy()

    pickup_chart["zone_label"] = (
        pickup_chart["zone"].fillna("Unknown")
        + " ("
        + pickup_chart["borough"].fillna("Unknown")
        + ")"
    )

    pickup_chart = pickup_chart.set_index("zone_label")[["pickup_trips"]]

    st.bar_chart(pickup_chart)

    st.dataframe(
        pickup_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No pickup zone data available.")


# --------------------------------------------------
# TOP 10 DROP-OFF ZONES
# --------------------------------------------------

st.divider()
st.subheader("Top 10 Drop-off Zones")

dropoff_data = con.execute("""
    SELECT
        borough,
        zone,
        SUM(total_trips) AS dropoff_trips
    FROM dashboard_daily_dropoff_zone_summary
    WHERE trip_date >= ?
      AND trip_date < ?
    GROUP BY borough, zone
    ORDER BY dropoff_trips DESC
    LIMIT 10
""", [start_date, end_date_exclusive]).fetchdf()

if not dropoff_data.empty:
    dropoff_chart = dropoff_data.copy()

    dropoff_chart["zone_label"] = (
        dropoff_chart["zone"].fillna("Unknown")
        + " ("
        + dropoff_chart["borough"].fillna("Unknown")
        + ")"
    )

    dropoff_chart = dropoff_chart.set_index("zone_label")[["dropoff_trips"]]

    st.bar_chart(dropoff_chart)

    st.dataframe(
        dropoff_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No drop-off zone data available.")


# --------------------------------------------------
# PICKUP VS DROP-OFF COMPARISON
# --------------------------------------------------

st.divider()
st.subheader("Pickup vs Drop-off Demand by Borough")

comparison_data = con.execute("""
    WITH pickup AS (
        SELECT
            borough,
            SUM(total_trips) AS pickup_trips
        FROM dashboard_daily_zone_summary
        WHERE trip_date >= ?
          AND trip_date < ?
        GROUP BY borough
    ),

    dropoff AS (
        SELECT
            borough,
            SUM(total_trips) AS dropoff_trips
        FROM dashboard_daily_dropoff_zone_summary
        WHERE trip_date >= ?
          AND trip_date < ?
        GROUP BY borough
    )

    SELECT
        COALESCE(p.borough, d.borough) AS borough,
        COALESCE(p.pickup_trips, 0) AS pickup_trips,
        COALESCE(d.dropoff_trips, 0) AS dropoff_trips

    FROM pickup p

    FULL OUTER JOIN dropoff d
        ON p.borough IS NOT DISTINCT FROM d.borough

    ORDER BY pickup_trips DESC
""", [
    start_date,
    end_date_exclusive,
    start_date,
    end_date_exclusive,
]).fetchdf()

if not comparison_data.empty:
    comparison_chart = comparison_data.copy()
    comparison_chart["borough"] = (
        comparison_chart["borough"].fillna("Unknown")
    )

    comparison_chart = comparison_chart.set_index("borough")[
        ["pickup_trips", "dropoff_trips"]
    ]

    st.bar_chart(comparison_chart)

    st.dataframe(
        comparison_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No pickup and drop-off comparison data available.")


# --------------------------------------------------
# FOOTNOTE
# --------------------------------------------------

st.caption(
    "Zone demand is calculated from pre-aggregated daily pickup and "
    "drop-off zone summaries. The date filter uses pickup date."
)

con.close()
