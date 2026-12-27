
"""Prefect scheduled pipeline for FleetSense."""

import time
import uuid
from datetime import datetime

from prefect import flow

from pipeline import ingest
from pipeline.run_pipeline import main as run_pipeline


def get_ingestion_totals():
    """Return cumulative input and loaded row counts."""
    if not ingest.DB_PATH.exists():
        return 0, 0

    con = ingest.connect()
    try:
        exists = con.execute("""
            SELECT COUNT(*)
            FROM information_schema.tables
            WHERE table_name = 'ingestion_log'
        """).fetchone()[0]

        if not exists:
            return 0, 0

        return con.execute("""
            SELECT
                COALESCE(SUM(rows_in), 0),
                COALESCE(SUM(rows_loaded), 0)
            FROM ingestion_log
        """).fetchone()
    finally:
        con.close()


@flow(name="FleetSense Scheduled Pipeline")
def scheduled_pipeline():
    """Run the incremental pipeline and record execution metrics."""

    run_id = uuid.uuid4().hex[:8]
    started_at = datetime.now()
    started = time.perf_counter()

    before_in, before_out = get_ingestion_totals()
    rows_in = 0
    rows_out = 0
    status = "failed"

    try:
        run_pipeline()
        after_in, after_out = get_ingestion_totals()

        rows_in = after_in - before_in
        rows_out = after_out - before_out
        status = "ok"

    finally:
        duration = time.perf_counter() - started

        if ingest.DB_PATH.exists():
            con = ingest.connect()
            try:
                con.execute("""
                    CREATE TABLE IF NOT EXISTS scheduled_flow_log (
                        run_id VARCHAR,
                        started_at TIMESTAMP,
                        rows_in BIGINT,
                        rows_out BIGINT,
                        duration_seconds DOUBLE,
                        status VARCHAR
                    )
                """)
                con.execute("""
                    INSERT INTO scheduled_flow_log
                    VALUES (?, ?, ?, ?, ?, ?)
                """, [
                    run_id, started_at, rows_in,
                    rows_out, duration, status
                ])
            finally:
                con.close()

        print(f"Rows in: {rows_in}")
        print(f"Rows out: {rows_out}")
        print(f"Duration: {duration:.2f} seconds")
        print(f"Status: {status}")


if __name__ == "__main__":
    scheduled_pipeline.serve(
        name="fleetsense-monthly",
        cron="30 1 1 * *",
    )
