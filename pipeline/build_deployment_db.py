"""Copy the dashboard's tables into the small database the deployed app reads."""

import os
from pathlib import Path

import duckdb

PROJECT_ROOT = Path(__file__).resolve().parent.parent

SOURCE_DB = Path(os.getenv(
    "FLEETSENSE_WAREHOUSE",
    PROJECT_ROOT / "data" / "warehouse" / "fleetsense.duckdb",
))

TARGET_DB = Path(os.getenv(
    "FLEETSENSE_DEPLOYMENT_DB",
    PROJECT_ROOT / "data" / "deployment" / "fleetsense_dashboard.duckdb",
))
DEPLOYMENT_DIR = TARGET_DB.parent

QUARANTINE_SAMPLE_SIZE = 100


def build_deployment_database():
    DEPLOYMENT_DIR.mkdir(parents=True, exist_ok=True)

    # Build into a temporary file and swap it in only on success,
    # so a failed run never leaves a half-built deployment database.
    build_db = TARGET_DB.with_suffix(".building.duckdb")
    build_db.unlink(missing_ok=True)

    print("Creating deployment database connection...")

    con = duckdb.connect(str(build_db))

    source_path = SOURCE_DB.as_posix().replace("'", "''")

    try:
        print("Attaching original database as read-only...")

        con.execute(
            f"ATTACH '{source_path}' AS source_db (READ_ONLY)"
        )

        tables = [
            "dashboard_daily_zone_summary",
            "dashboard_daily_dropoff_zone_summary",
            "hourly_demand",
            "dim_zones",
            "validation_log",
            "validation_rule_summary",
            "ingestion_log",
        ]

        for table in tables:
            print(f"Copying {table}...")

            con.execute(
                f"""
                CREATE TABLE {table} AS
                SELECT *
                FROM source_db.main.{table}
                """
            )

            count = con.execute(
                f"SELECT COUNT(*) FROM {table}"
            ).fetchone()[0]

            print(f"  Copied {count:,} rows")

        print("Saving quarantine record count...")

        quarantine_count = con.execute("""
            SELECT COUNT(*)
            FROM source_db.main.quarantine_trips
        """).fetchone()[0]

        con.execute("""
            CREATE TABLE quarantine_summary (
                total_quarantined_records BIGINT
            )
        """)

        con.execute(
            "INSERT INTO quarantine_summary VALUES (?)",
            [quarantine_count],
        )

        print("Copying quarantine sample...")

        con.execute(
            f"""
            CREATE TABLE quarantine_sample AS
            SELECT
                pickup_datetime,
                dropoff_datetime,
                passenger_count,
                trip_distance,
                fare_amount,
                total_amount,
                source_file,
                reason_codes
            FROM source_db.main.quarantine_trips
            LIMIT {QUARANTINE_SAMPLE_SIZE}
            """
        )

        sample_count = con.execute(
            "SELECT COUNT(*) FROM quarantine_sample"
        ).fetchone()[0]

        print(f"  Quarantine total: {quarantine_count:,}")
        print(f"  Sample records: {sample_count:,}")

        con.execute("CHECKPOINT")

    except BaseException:
        con.close()
        build_db.unlink(missing_ok=True)
        raise

    con.close()
    build_db.replace(TARGET_DB)

    print("\nDeployment database created successfully.")
    print(f"\nOutput: {TARGET_DB}")


if __name__ == "__main__":
    build_deployment_database()
