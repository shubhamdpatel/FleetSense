"""Build the pre-aggregated tables the Streamlit dashboard reads.

Source: clean_trips (validated records), 2025 pickups only.

Grain of both summary tables: pickup date x shift x zone.
Shift is part of the grain so Day and Night are never blended
(client rule: Day 06:00-21:59, Night 22:00-05:59, by pickup time).
Dashboard queries that ignore shift simply SUM across it.

Run after pipeline/validate.py, then run pipeline/build_deployment_db.py
to refresh the compact database used by the deployed dashboard.
"""

import os
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.getenv(
    "FLEETSENSE_WAREHOUSE",
    PROJECT_ROOT / "data" / "warehouse" / "fleetsense.duckdb",
))

TEMP_DIR = PROJECT_ROOT / "data" / "warehouse" / "duckdb_temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)

START = "2025-01-01"
END = "2026-01-01"

SHIFT_SQL = """
    CASE
        WHEN EXTRACT(HOUR FROM pickup_datetime) >= 22
          OR EXTRACT(HOUR FROM pickup_datetime) < 6
        THEN 'Night'
        ELSE 'Day'
    END
"""

# Fare components included in CR-1 "revenue with charges".
# MTA tax and tips are excluded; tips are reported separately.
CHARGE_COLUMNS = {
    "extra_charges": "extra",
    "tolls": "tolls_amount",
    "improvement_surcharge": "improvement_surcharge",
    "congestion_surcharge": "congestion_surcharge",
    "airport_fee": "airport_fee",
    "cbd_congestion_fee": "cbd_congestion_fee",
}


def build_pickup_summary(con):
    charge_sums = ",\n".join(
        f"SUM(COALESCE(t.{src}, 0)) AS {name}"
        for name, src in CHARGE_COLUMNS.items()
    )
    revenue_terms = " + ".join(
        f"COALESCE(t.{src}, 0)" for src in CHARGE_COLUMNS.values()
    )

    con.execute(f"""
        CREATE OR REPLACE TABLE dashboard_daily_zone_summary AS
        WITH trips AS (
            SELECT *, {SHIFT_SQL} AS shift
            FROM clean_trips
            WHERE pickup_datetime >= TIMESTAMP '{START}'
              AND pickup_datetime < TIMESTAMP '{END}'
        )
        SELECT
            CAST(t.pickup_datetime AS DATE) AS trip_date,
            t.shift,
            t.pickup_location_id AS zone_id,
            z.Borough AS borough,
            z.Zone AS zone,

            COUNT(*) AS total_trips,

            SUM(COALESCE(t.fare_amount, 0)) AS base_fare,
            SUM(COALESCE(t.tip_amount, 0)) AS total_tips,

            SUM(COALESCE(t.trip_distance, 0)) AS distance_sum,
            COUNT(t.trip_distance) AS distance_count,

            -- Validation guarantees dropoff > pickup in clean_trips;
            -- the guard mirrors metrics.get_metrics_sql exactly.
            SUM(CASE WHEN t.dropoff_datetime > t.pickup_datetime
                     THEN DATE_DIFF('second', t.pickup_datetime,
                                    t.dropoff_datetime) / 60.0
                     ELSE 0 END) AS duration_minutes_sum,
            COUNT(*) FILTER (WHERE t.dropoff_datetime > t.pickup_datetime)
                AS duration_count,

            {charge_sums},

            SUM(COALESCE(t.fare_amount, 0) + {revenue_terms})
                AS revenue_with_charges

        FROM trips t
        LEFT JOIN dim_zones z
            ON t.pickup_location_id = z.LocationID
        GROUP BY ALL
        -- Sorted by date so date-range filters skip row groups.
        ORDER BY trip_date, shift, zone_id
    """)


def build_dropoff_summary(con):
    con.execute(f"""
        CREATE OR REPLACE TABLE dashboard_daily_dropoff_zone_summary AS
        SELECT
            CAST(t.pickup_datetime AS DATE) AS trip_date,
            {SHIFT_SQL} AS shift,
            t.dropoff_location_id AS zone_id,
            z.Borough AS borough,
            z.Zone AS zone,
            COUNT(*) AS total_trips
        FROM clean_trips t
        LEFT JOIN dim_zones z
            ON t.dropoff_location_id = z.LocationID
        WHERE t.pickup_datetime >= TIMESTAMP '{START}'
          AND t.pickup_datetime < TIMESTAMP '{END}'
        GROUP BY ALL
        ORDER BY trip_date, shift, zone_id
    """)


def reconcile(con):
    """Check the summaries against clean_trips and against each other."""

    source = con.execute(f"""
        SELECT COUNT(*), SUM(fare_amount)
        FROM clean_trips
        WHERE pickup_datetime >= TIMESTAMP '{START}'
          AND pickup_datetime < TIMESTAMP '{END}'
    """).fetchone()

    pickup = con.execute("""
        SELECT SUM(total_trips), SUM(base_fare),
               SUM(revenue_with_charges), SUM(total_tips),
               SUM(distance_sum) / NULLIF(SUM(distance_count), 0),
               COUNT(*)
        FROM dashboard_daily_zone_summary
    """).fetchone()

    dropoff_trips, dropoff_rows = con.execute("""
        SELECT SUM(total_trips), COUNT(*)
        FROM dashboard_daily_dropoff_zone_summary
    """).fetchone()

    hourly_trips = con.execute(
        "SELECT SUM(total_trips) FROM hourly_demand"
    ).fetchone()[0]

    print("\nSUMMARY VALIDATION")
    print("------------------")
    print(f"Total Trips:          {pickup[0]:,.0f}")
    print(f"Base Fare:            ${pickup[1]:,.2f}")
    print(f"Revenue with Charges: ${pickup[2]:,.2f}")
    print(f"Total Tips:           ${pickup[3]:,.2f}")
    print(f"Avg Trip Distance:    {pickup[4]:,.2f} miles")
    print(f"Pickup summary rows:  {pickup[5]:,}")
    print(f"Drop-off summary rows:{dropoff_rows:>8,}")

    print("\nBY SHIFT")
    for row in con.execute("""
        SELECT shift,
               SUM(total_trips),
               SUM(base_fare),
               SUM(base_fare) / SUM(total_trips),
               SUM(duration_minutes_sum) / SUM(duration_count),
               SUM(duration_minutes_sum)
        FROM dashboard_daily_zone_summary
        GROUP BY shift ORDER BY shift
    """).fetchall():
        print(f"{row[0]:<6} trips {row[1]:>12,}  base fare ${row[2]:>16,.2f}"
              f"  avg fare ${row[3]:.2f}  avg duration {row[4]:.2f} min"
              f"  total duration {row[5]:,.2f} min")

    checks = {
        "pickup trips = clean_trips 2025": pickup[0] == source[0],
        "drop-off trips = clean_trips 2025": dropoff_trips == source[0],
        "hourly_demand trips = clean_trips 2025": hourly_trips == source[0],
        "base fare = clean_trips 2025": abs(pickup[1] - source[1]) < 0.01,
    }

    print("\nRECONCILIATION")
    for name, ok in checks.items():
        print(f"  [{'PASS' if ok else 'FAIL'}] {name}")

    if not all(checks.values()):
        raise RuntimeError(
            "Dashboard summaries do not reconcile with clean_trips. "
            "If hourly_demand failed, rerun sql/warehouse/hourly_demand.sql."
        )


def main():
    print("Connecting to FleetSense warehouse...")

    con = duckdb.connect(
        str(DB_PATH),
        config={
            "memory_limit": os.getenv("FLEETSENSE_MEMORY_LIMIT", "4GB"),
            "temp_directory": TEMP_DIR.as_posix(),
        },
    )

    try:
        print("Building pickup-zone summary (date x shift x zone)...")
        build_pickup_summary(con)

        print("Building drop-off-zone summary (date x shift x zone)...")
        build_dropoff_summary(con)

        reconcile(con)

        con.execute("CHECKPOINT")
        print("\nDashboard summary tables created successfully.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
