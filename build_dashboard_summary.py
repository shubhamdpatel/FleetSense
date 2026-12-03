
from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parent
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "fleetsense.duckdb"

TEMP_DIR = PROJECT_ROOT / "data" / "warehouse" / "duckdb_temp"
TEMP_DIR.mkdir(parents=True, exist_ok=True)


def main():
    print("Connecting to FleetSense warehouse...")

    con = duckdb.connect(
        str(DB_PATH),
        config={
            "threads": "1",
            "memory_limit": "2GB",
            "temp_directory": TEMP_DIR.as_posix(),
            "preserve_insertion_order": "false",
        },
    )

    try:
        # --------------------------------------------------
        # 1. PICKUP-ZONE AND REVENUE SUMMARY
        # --------------------------------------------------

        print("\nBuilding daily and pickup-zone revenue summary...")
        print("This is a one-time calculation and may take some time.")

        con.execute("""
            CREATE OR REPLACE TABLE dashboard_daily_zone_summary AS

            SELECT
                CAST(c.pickup_datetime AS DATE) AS trip_date,
                c.pickup_location_id AS zone_id,
                z.Borough AS borough,
                z.Zone AS zone,

                COUNT(*) AS total_trips,

                SUM(COALESCE(c.fare_amount, 0)) AS base_fare,
                SUM(COALESCE(c.tip_amount, 0)) AS total_tips,

                SUM(COALESCE(c.trip_distance, 0)) AS distance_sum,
                COUNT(c.trip_distance) AS distance_count,

                SUM(COALESCE(f.extra, 0)) AS extra_charges,
                SUM(COALESCE(f.tolls_amount, 0)) AS tolls,
                SUM(COALESCE(f.improvement_surcharge, 0))
                    AS improvement_surcharge,
                SUM(COALESCE(f.congestion_surcharge, 0))
                    AS congestion_surcharge,
                SUM(COALESCE(f.airport_fee, 0)) AS airport_fee,
                SUM(COALESCE(f.cbd_congestion_fee, 0))
                    AS cbd_congestion_fee,

                SUM(
                    COALESCE(c.fare_amount, 0)
                    + COALESCE(f.extra, 0)
                    + COALESCE(f.tolls_amount, 0)
                    + COALESCE(f.improvement_surcharge, 0)
                    + COALESCE(f.congestion_surcharge, 0)
                    + COALESCE(f.airport_fee, 0)
                    + COALESCE(f.cbd_congestion_fee, 0)
                ) AS revenue_with_charges

            FROM clean_trips c

            JOIN fact_trips f
                ON c.trip_hash = f.trip_hash

            LEFT JOIN dim_zones z
                ON c.pickup_location_id = z.LocationID

            WHERE c.pickup_datetime >= TIMESTAMP '2025-01-01'
              AND c.pickup_datetime < TIMESTAMP '2026-01-01'

            GROUP BY
                CAST(c.pickup_datetime AS DATE),
                c.pickup_location_id,
                z.Borough,
                z.Zone
        """)

        print("Pickup and revenue summary created successfully.")

        result = con.execute("""
            SELECT
                SUM(total_trips),
                SUM(base_fare),
                SUM(revenue_with_charges),
                SUM(total_tips),
                SUM(distance_sum) / NULLIF(SUM(distance_count), 0)
            FROM dashboard_daily_zone_summary
        """).fetchone()

        row_count = con.execute("""
            SELECT COUNT(*)
            FROM dashboard_daily_zone_summary
        """).fetchone()[0]

        print("\nPICKUP AND REVENUE SUMMARY VALIDATION")
        print("------------------------------------")
        print(f"Total Trips: {result[0]:,.0f}")
        print(f"Base Fare: ${result[1]:,.2f}")
        print(f"Revenue with Charges: ${result[2]:,.2f}")
        print(f"Total Tips: ${result[3]:,.2f}")
        print(f"Average Trip Distance: {result[4]:,.2f} miles")
        print(f"Pickup Summary Rows: {row_count:,}")

        # --------------------------------------------------
        # 2. DROPOFF-ZONE SUMMARY
        # --------------------------------------------------

        print("\nBuilding daily and drop-off-zone summary...")

        con.execute("""
            CREATE OR REPLACE TABLE dashboard_daily_dropoff_zone_summary AS

            SELECT
                CAST(c.pickup_datetime AS DATE) AS trip_date,
                c.dropoff_location_id AS zone_id,
                z.Borough AS borough,
                z.Zone AS zone,
                COUNT(*) AS total_trips

            FROM clean_trips c

            LEFT JOIN dim_zones z
                ON c.dropoff_location_id = z.LocationID

            WHERE c.pickup_datetime >= TIMESTAMP '2025-01-01'
              AND c.pickup_datetime < TIMESTAMP '2026-01-01'

            GROUP BY
                CAST(c.pickup_datetime AS DATE),
                c.dropoff_location_id,
                z.Borough,
                z.Zone
        """)

        print("Drop-off summary created successfully.")

        dropoff_result = con.execute("""
            SELECT
                SUM(total_trips),
                COUNT(DISTINCT zone_id),
                COUNT(*)
            FROM dashboard_daily_dropoff_zone_summary
        """).fetchone()

        print("\nDROPOFF SUMMARY VALIDATION")
        print("--------------------------")
        print(f"Total Trips: {dropoff_result[0]:,.0f}")
        print(f"Active Drop-off Zones: {dropoff_result[1]:,}")
        print(f"Drop-off Summary Rows: {dropoff_result[2]:,}")

        print("\nBoth dashboard summary tables created successfully.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
