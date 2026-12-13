
import os
from pathlib import Path

import duckdb
import pandas as pd
import streamlit as st

# --------------------------------------------------
# PAGE CONFIGURATION
# --------------------------------------------------

st.set_page_config(
    page_title="FleetSense - Data Quality",
    page_icon="🛡️",
    layout="wide",
)

st.title("Data Quality")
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
# VALIDATION SUMMARY
# --------------------------------------------------

st.subheader("Validation Summary")

validation_totals = con.execute("""
    SELECT
        SUM(rows_in) AS total_rows_in,
        SUM(rows_loaded) AS total_rows_loaded,
        SUM(rows_quarantined) AS total_rows_quarantined
    FROM validation_log
""").fetchone()

total_rows_in, total_rows_loaded, total_rows_quarantined = (
    validation_totals
)

if total_rows_in is None:
    total_rows_in = 0
    total_rows_loaded = 0
    total_rows_quarantined = 0

quarantine_percentage = (
    total_rows_quarantined / total_rows_in * 100
    if total_rows_in
    else 0
)

col1, col2, col3, col4 = st.columns(4)

col1.metric("Total Rows Processed", f"{total_rows_in:,.0f}")
col2.metric("Rows Loaded", f"{total_rows_loaded:,.0f}")
col3.metric("Rows Quarantined", f"{total_rows_quarantined:,.0f}")
col4.metric("Quarantine Rate", f"{quarantine_percentage:.2f}%")

st.caption(
    "Validation totals include all records reported during ingestion. "
    "The 2025 dashboard analysis excludes 29 records whose pickup "
    "dates fall outside the 2025 reporting period."
)


# --------------------------------------------------
# MONTHLY VALIDATION TREND
# --------------------------------------------------

st.divider()
st.subheader("Monthly Validation Trend")

monthly_data = con.execute("""
    SELECT
        month,
        rows_in,
        rows_loaded,
        rows_quarantined,
        ROUND(
            100.0 * rows_quarantined / NULLIF(rows_in, 0),
            2
        ) AS quarantine_percentage
    FROM validation_log
    ORDER BY month
""").fetchdf()

if not monthly_data.empty:
    monthly_chart = monthly_data.set_index("month")[
        ["rows_loaded", "rows_quarantined"]
    ]

    st.bar_chart(monthly_chart)

    st.dataframe(
        monthly_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No monthly validation data available.")


# --------------------------------------------------
# VALIDATION RULE PERFORMANCE
# --------------------------------------------------

st.divider()
st.subheader("Validation Rule Performance")

rule_data = con.execute("""
    SELECT
        rule_code,
        rejected_rows,
        rejection_percentage,
        excluded_revenue,
        revenue_impact_percentage
    FROM validation_rule_summary
    ORDER BY rejected_rows DESC
""").fetchdf()

if not rule_data.empty:
    rule_chart = rule_data.set_index("rule_code")[
        ["rejected_rows"]
    ]

    st.bar_chart(rule_chart)

    st.dataframe(
        rule_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No validation rule results available.")

st.caption(
    "A trip can violate multiple validation rules. Therefore, "
    "rejected row counts across rules may overlap and should not "
    "be added together."
)



# --------------------------------------------------
# QUARANTINED RECORDS
# --------------------------------------------------

st.divider()
st.subheader("Quarantined Records")

# Check which quarantine tables exist in the selected database
available_tables = {
    row[0]
    for row in con.execute("""
        SELECT table_name
        FROM information_schema.tables
        WHERE table_schema = 'main'
    """).fetchall()
}

# Original database
if "quarantine_trips" in available_tables:
    quarantine_count = con.execute("""
        SELECT COUNT(*)
        FROM quarantine_trips
    """).fetchone()[0]

    quarantine_sample = con.execute("""
        SELECT
            pickup_datetime,
            dropoff_datetime,
            passenger_count,
            trip_distance,
            fare_amount,
            total_amount,
            source_file,
            reason_codes
        FROM quarantine_trips
        LIMIT 100
    """).fetchdf()

# Compact deployment database
elif (
    "quarantine_summary" in available_tables
    and "quarantine_sample" in available_tables
):
    quarantine_count = con.execute("""
        SELECT total_quarantined_records
        FROM quarantine_summary
    """).fetchone()[0]

    quarantine_sample = con.execute("""
        SELECT
            pickup_datetime,
            dropoff_datetime,
            passenger_count,
            trip_distance,
            fare_amount,
            total_amount,
            source_file,
            reason_codes
        FROM quarantine_sample
    """).fetchdf()

else:
    quarantine_count = 0
    quarantine_sample = pd.DataFrame()

st.metric(
    "Total Quarantined Records",
    f"{quarantine_count:,}",
)

st.write("Sample of quarantined records")

if not quarantine_sample.empty:
    st.dataframe(
        quarantine_sample,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No quarantined records available.")

# --------------------------------------------------
# INGESTION MONITORING
# --------------------------------------------------

st.divider()
st.subheader("Data Ingestion Monitoring")

ingestion_summary = con.execute("""
    SELECT
        COUNT(*) AS total_attempts,
        COUNT(DISTINCT source_file) AS unique_files,
        SUM(rows_in) AS total_input_rows,
        SUM(rows_loaded) AS total_loaded_rows,
        SUM(rows_skipped) AS total_skipped_rows
    FROM ingestion_log
""").fetchone()

attempts, unique_files, input_rows, loaded_rows, skipped_rows = (
    ingestion_summary
)

col1, col2 = st.columns(2)

col1.metric("Ingestion Attempts", f"{attempts:,}")
col2.metric("Unique Source Files", f"{unique_files:,}")

ingestion_data = con.execute("""
    SELECT
        source_file,
        rows_in,
        rows_loaded,
        rows_skipped,
        ingestion_timestamp
    FROM ingestion_log
    ORDER BY ingestion_timestamp DESC
""").fetchdf()

if not ingestion_data.empty:
    st.dataframe(
        ingestion_data,
        hide_index=True,
        use_container_width=True,
    )
else:
    st.info("No ingestion history available.")

st.caption(
    "The ingestion log records individual ingestion attempts. "
    "Repeated attempts may show rows skipped because a source file "
    "was already processed. These are not necessarily validation "
    "failures or quarantined records."
)


# --------------------------------------------------
# FOOTNOTE
# --------------------------------------------------

st.divider()

st.caption(
    "Data quality metrics are sourced from validation_log, "
    "validation_rule_summary, quarantine_summary, quarantine_sample, "
    "and ingestion_log."
)

con.close()
