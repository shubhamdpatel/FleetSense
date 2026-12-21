"""Load monthly yellow-taxi Parquet files into fact_trips, incrementally.

Re-running is safe: a trip whose trip_hash is already in fact_trips is
skipped, and duplicates inside one file are loaded once. Each file's
rows in / loaded / skipped and run time are written to ingestion_log.

Deduplication uses an anti-join on trip_hash rather than a PRIMARY KEY
constraint: maintaining a unique index over ~50M 64-character keys made
every month slower than the last (47 s for January, 9.5 min for December).
"""

import os
import time
from pathlib import Path

import duckdb

# --------------------------------------------------
# 1. PROJECT PATHS
# --------------------------------------------------

PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_DIR = PROJECT_ROOT / "data" / "raw" / "yellow_taxi"
REFERENCE_FILE = PROJECT_ROOT / "data" / "reference" / "taxi_zone_lookup.csv"

DB_DIR = PROJECT_ROOT / "data" / "warehouse"
DB_PATH = Path(os.getenv("FLEETSENSE_WAREHOUSE", DB_DIR / "fleetsense.duckdb"))
TEMP_DIR = DB_DIR / "duckdb_temp"

# Kept under the 8 GB laptop assumed by the requirements document.
MEMORY_LIMIT = os.getenv("FLEETSENSE_MEMORY_LIMIT", "4GB")


def connect(db_path: Path = None) -> duckdb.DuckDBPyConnection:
    """Open the warehouse with the settings every pipeline step shares."""

    db_path = Path(db_path or DB_PATH)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    TEMP_DIR.mkdir(parents=True, exist_ok=True)

    return duckdb.connect(
        str(db_path),
        config={
            "memory_limit": MEMORY_LIMIT,
            "temp_directory": TEMP_DIR.as_posix(),
        },
    )

# DB_PATH = DB_DIR / "fleetsense_fresh.duckdb"

# --------------------------------------------------
# 2. DATABASE SETUP
# --------------------------------------------------

def create_database(con):
    """Create the required tables if they do not exist yet."""

    con.execute("""
        CREATE TABLE IF NOT EXISTS fact_trips (
            trip_hash VARCHAR,
            pickup_datetime TIMESTAMP,
            dropoff_datetime TIMESTAMP,
            passenger_count DOUBLE,
            trip_distance DOUBLE,
            pickup_location_id INTEGER,
            dropoff_location_id INTEGER,
            fare_amount DOUBLE,
            tip_amount DOUBLE,
            tolls_amount DOUBLE,
            total_amount DOUBLE,
            source_file VARCHAR,
            extra DOUBLE,
            mta_tax DOUBLE,
            improvement_surcharge DOUBLE,
            congestion_surcharge DOUBLE,
            airport_fee DOUBLE,
            cbd_congestion_fee DOUBLE
        )
    """)

    con.execute("""
        CREATE TABLE IF NOT EXISTS ingestion_log (
            source_file VARCHAR,
            rows_in BIGINT,
            rows_loaded BIGINT,
            rows_skipped BIGINT,
            ingestion_timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    # Older warehouses have no timing column.
    con.execute(
        "ALTER TABLE ingestion_log "
        "ADD COLUMN IF NOT EXISTS duration_seconds DOUBLE"
    )


# --------------------------------------------------
# 3. MONTHLY DATA INGESTION
# --------------------------------------------------

# The trip_hash formula must not change: existing rows were hashed with it,
# and changing it would let the same trip be loaded twice.
MONTHLY_SELECT = """
    SELECT
        sha256(concat_ws('|',
            coalesce(CAST(tpep_pickup_datetime AS VARCHAR), '<NULL>'),
            coalesce(CAST(tpep_dropoff_datetime AS VARCHAR), '<NULL>'),
            coalesce(CAST(passenger_count AS VARCHAR), '<NULL>'),
            coalesce(CAST(trip_distance AS VARCHAR), '<NULL>'),
            coalesce(CAST(PULocationID AS VARCHAR), '<NULL>'),
            coalesce(CAST(DOLocationID AS VARCHAR), '<NULL>'),
            coalesce(CAST(fare_amount AS VARCHAR), '<NULL>'),
            coalesce(CAST(tip_amount AS VARCHAR), '<NULL>'),
            coalesce(CAST(tolls_amount AS VARCHAR), '<NULL>'),
            coalesce(CAST(total_amount AS VARCHAR), '<NULL>')
        )) AS trip_hash,

        CAST(tpep_pickup_datetime AS TIMESTAMP) AS pickup_datetime,
        CAST(tpep_dropoff_datetime AS TIMESTAMP) AS dropoff_datetime,
        CAST(passenger_count AS DOUBLE) AS passenger_count,
        CAST(trip_distance AS DOUBLE) AS trip_distance,
        CAST(PULocationID AS INTEGER) AS pickup_location_id,
        CAST(DOLocationID AS INTEGER) AS dropoff_location_id,
        CAST(fare_amount AS DOUBLE) AS fare_amount,
        CAST(tip_amount AS DOUBLE) AS tip_amount,
        CAST(tolls_amount AS DOUBLE) AS tolls_amount,
        CAST(total_amount AS DOUBLE) AS total_amount,
        ? AS source_file,
        CAST(extra AS DOUBLE) AS extra,
        CAST(mta_tax AS DOUBLE) AS mta_tax,
        CAST(improvement_surcharge AS DOUBLE) AS improvement_surcharge,
        CAST(congestion_surcharge AS DOUBLE) AS congestion_surcharge,
        CAST(Airport_fee AS DOUBLE) AS airport_fee,
        CAST(cbd_congestion_fee AS DOUBLE) AS cbd_congestion_fee
    FROM read_parquet(?)
"""

FACT_COLUMNS = """
    trip_hash, pickup_datetime, dropoff_datetime, passenger_count,
    trip_distance, pickup_location_id, dropoff_location_id, fare_amount,
    tip_amount, tolls_amount, total_amount, source_file, extra, mta_tax,
    improvement_surcharge, congestion_surcharge, airport_fee,
    cbd_congestion_fee
"""


def load_monthly_data(con, file_path):
    """Insert the file's trips that are not already in fact_trips."""

    print(f"\nProcessing: {file_path.name}")
    started = time.perf_counter()

    con.execute(
        "CREATE OR REPLACE TEMP TABLE monthly_data AS " + MONTHLY_SELECT,
        [file_path.name, str(file_path)],
    )

    rows_in = con.execute("SELECT COUNT(*) FROM monthly_data").fetchone()[0]

    # Duplicates inside this file are loaded once.
    con.execute("""
        CREATE OR REPLACE TEMP TABLE new_trips AS
        SELECT *
        FROM monthly_data
        QUALIFY ROW_NUMBER() OVER (
            PARTITION BY trip_hash
            ORDER BY pickup_datetime
        ) = 1
    """)

    # Find trips already in the warehouse. The join is written so the
    # hash table is built from this month's rows (a few million) and
    # fact_trips is only scanned; NOT EXISTS built it from all of
    # fact_trips instead (86 s for December vs 2-4 s). pickup_datetime
    # is part of trip_hash, so equal hashes always have equal pickups.
    con.execute("""
        CREATE OR REPLACE TEMP TABLE already_loaded AS
        SELECT existing.trip_hash
        FROM fact_trips AS existing
        SEMI JOIN new_trips
            ON existing.pickup_datetime
                   IS NOT DISTINCT FROM new_trips.pickup_datetime
           AND existing.trip_hash = new_trips.trip_hash
    """)

    rows_loaded = con.execute(f"""
        INSERT INTO fact_trips ({FACT_COLUMNS})
        SELECT {FACT_COLUMNS}
        FROM new_trips
        ANTI JOIN already_loaded
            ON already_loaded.trip_hash = new_trips.trip_hash
    """).fetchone()[0]

    rows_skipped = rows_in - rows_loaded
    duration = time.perf_counter() - started

    con.execute(
        """
        INSERT INTO ingestion_log
            (source_file, rows_in, rows_loaded, rows_skipped, duration_seconds)
        VALUES (?, ?, ?, ?, ?)
        """,
        [file_path.name, rows_in, rows_loaded, rows_skipped, duration],
    )

    for table in ("monthly_data", "new_trips", "already_loaded"):
        con.execute(f"DROP TABLE IF EXISTS {table}")

    print(f"Rows in source file: {rows_in:,}")
    print(f"New rows inserted:   {rows_loaded:,}")
    print(f"Rows skipped:        {rows_skipped:,}")
    print(f"Time:                {duration:.1f}s")

    return rows_in, rows_loaded, rows_skipped


# --------------------------------------------------
# 4. ZONE LOOKUP INGESTION
# --------------------------------------------------

def load_zone_lookup(con):
    """Load NYC taxi zone reference data."""

    if not REFERENCE_FILE.exists():
        raise FileNotFoundError(
            f"Zone lookup file not found: {REFERENCE_FILE}"
        )

    con.execute("""
        CREATE OR REPLACE TABLE dim_zones AS
        SELECT *
        FROM read_csv_auto(?)
    """, [str(REFERENCE_FILE)])

    zone_count = con.execute("""
        SELECT COUNT(*) FROM dim_zones
    """).fetchone()[0]

    print(f"\nZone lookup records loaded: {zone_count:,}")


# --------------------------------------------------
# 5. MAIN INGESTION PROCESS
# --------------------------------------------------

def main():

    print("========== FLEETSENSE DATA INGESTION ==========")
    print(f"Warehouse: {DB_PATH}")

    con = connect()

    try:
        create_database(con)

        files = sorted(
            RAW_DIR.glob("yellow_tripdata_*.parquet")
        )

        if not files:
            raise FileNotFoundError(
                f"No Parquet files found in {RAW_DIR}. "
                "Run: python -m pipeline.download"
            )

        total_input = 0
        total_loaded = 0
        total_skipped = 0

        print(f"\nMonthly files found: {len(files)}")

        for file_path in files:

            rows_in, rows_loaded, rows_skipped = (
                load_monthly_data(con, file_path)
            )

            total_input += rows_in
            total_loaded += rows_loaded
            total_skipped += rows_skipped

        load_zone_lookup(con)

        total_database_rows = con.execute("""
            SELECT COUNT(*) FROM fact_trips
        """).fetchone()[0]

        print("\n========== INGESTION SUMMARY ==========")

        print(f"Files processed:       {len(files)}")
        print(f"Total source rows:     {total_input:,}")
        print(f"New rows inserted:     {total_loaded:,}")
        print(f"Rows skipped:          {total_skipped:,}")
        print(f"Total database rows:   {total_database_rows:,}")

        print("\nIngestion completed successfully.")

    finally:
        con.close()


if __name__ == "__main__":
    main()