"""Rebuild FleetSense from raw data with one command (NFR-01).

    python -m pipeline.run_pipeline            # incremental: adds new months only
    python -m pipeline.run_pipeline --fresh    # delete the warehouse, rebuild all

Steps, in order:
  1. download    TLC Parquet files + zone lookup, integrity-checked
  2. ingest      fact_trips, dim_zones (incremental, no duplicates)
  3. validate    clean_trips / quarantine_trips + validation logs
  4. models      dim_calendar, hourly_demand (sql/warehouse/*.sql)
  5. features    zone_hour_features table + Parquet, reconciled to clean_trips
  6. summary     dashboard summary tables, reconciled to clean_trips
  7. deploy      compact database read by the deployed dashboard

Each step's duration is printed and stored in pipeline_run_log (NFR-05,
NFR-07). The run stops at the first failing step.
"""

import argparse
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from features import build_features  # noqa: E402
from pipeline import (  # noqa: E402
    build_dashboard_summary,
    build_deployment_db,
    download,
    ingest,
    validate,
)

SQL_DIR = PROJECT_ROOT / "sql" / "warehouse"
SQL_MODELS = ["dimensions.sql", "hourly_demand.sql"]

TIME_BUDGET_SECONDS = 15 * 60  # NFR-05


def run_sql_models():
    con = ingest.connect()
    try:
        for name in SQL_MODELS:
            print(f"Running {name}...")
            con.execute((SQL_DIR / name).read_text(encoding="utf-8"))

        calendar_rows, hourly_rows, hourly_trips = con.execute("""
            SELECT
                (SELECT COUNT(*) FROM dim_calendar),
                (SELECT COUNT(*) FROM hourly_demand),
                (SELECT SUM(total_trips) FROM hourly_demand)
        """).fetchone()
        print(f"dim_calendar rows:  {calendar_rows:,}")
        print(f"hourly_demand rows: {hourly_rows:,} ({hourly_trips:,} trips)")
    finally:
        con.close()


def write_run_log(rows):
    """Store (run_id, step, started_at, seconds, status) rows in the warehouse.

    Written once at the end of the run (or on failure), because the
    warehouse may not exist yet while the download step runs.
    """

    if not rows or not ingest.DB_PATH.exists():
        return

    con = ingest.connect()
    try:
        con.execute("""
            CREATE TABLE IF NOT EXISTS pipeline_run_log (
                run_id VARCHAR,
                step VARCHAR,
                started_at TIMESTAMP,
                duration_seconds DOUBLE,
                status VARCHAR
            )
        """)
        con.executemany(
            "INSERT INTO pipeline_run_log VALUES (?, ?, ?, ?, ?)", rows
        )
    finally:
        con.close()


def delete_warehouse():
    for path in (ingest.DB_PATH, ingest.DB_PATH.with_name(ingest.DB_PATH.name + ".wal")):
        if path.exists():
            print(f"Deleting {path}")
            path.unlink()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Rebuild FleetSense from raw data.")
    parser.add_argument("--fresh", action="store_true",
                        help="delete the warehouse first and rebuild everything")
    parser.add_argument("--skip-download", action="store_true",
                        help="use the files already in data/raw")
    parser.add_argument("--start", default=download.DEFAULT_START,
                        help="first month to download, YYYY-MM")
    parser.add_argument("--months", type=int, default=download.DEFAULT_MONTHS,
                        help="number of consecutive months to download")
    args = parser.parse_args(argv)

    steps = [
        ("download", lambda: download.main(
            ["--start", args.start, "--months", str(args.months)])),
        ("ingest", ingest.main),
        ("validate", validate.main),
        ("models", run_sql_models),
        ("features", build_features.main),
        ("summary", build_dashboard_summary.main),
        ("deploy", build_deployment_db.build_deployment_database),
    ]
    if args.skip_download:
        steps = steps[1:]

    if args.fresh:
        delete_warehouse()

    run_id = uuid.uuid4().hex[:8]
    timings = []
    log_rows = []
    run_started = time.perf_counter()

    print(f"FleetSense pipeline run {run_id}")
    print(f"Warehouse:  {ingest.DB_PATH}")
    print(f"Deployment: {build_deployment_db.TARGET_DB}")

    for name, step in steps:
        print(f"\n{'=' * 16} STEP: {name} {'=' * 16}")
        started_at = datetime.now()
        started = time.perf_counter()

        try:
            step()
        except BaseException:
            seconds = time.perf_counter() - started
            log_rows.append((run_id, name, started_at, seconds, "failed"))
            write_run_log(log_rows)
            print(f"\nStep '{name}' failed after {seconds:.1f}s.")
            raise

        seconds = time.perf_counter() - started
        timings.append((name, seconds))
        log_rows.append((run_id, name, started_at, seconds, "ok"))

    write_run_log(log_rows)
    total = time.perf_counter() - run_started

    print(f"\n{'=' * 16} RUN SUMMARY {run_id} {'=' * 16}")
    for name, seconds in timings:
        print(f"  {name:<10} {seconds:8.1f}s")
    print(f"  {'total':<10} {total:8.1f}s  ({total / 60:.1f} min)")

    verdict = "within" if total <= TIME_BUDGET_SECONDS else "OVER"
    print(f"NFR-05: {verdict} the 15-minute budget.")


if __name__ == "__main__":
    main()
