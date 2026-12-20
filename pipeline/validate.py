"""Validate fact_trips and split it into clean_trips and quarantine_trips.

Every row of fact_trips lands in exactly one of the two tables; a
quarantined row carries comma-separated reason codes. The monthly
validation_log satisfies AC-1.2: rows_in = rows_loaded + rows_quarantined.

All outputs are rebuilt in one transaction, so a failed run leaves the
previous results in place.
"""

try:
    from pipeline.ingest import DB_PATH, connect
except ImportError:  # run as: python pipeline/validate.py
    from ingest import DB_PATH, connect


RULES = {
    "MISSING_PICKUP_TIME": "pickup_datetime IS NULL",
    "MISSING_DROPOFF_TIME": "dropoff_datetime IS NULL",
    "INVALID_TRIP_TIME": (
        "pickup_datetime IS NOT NULL AND dropoff_datetime IS NOT NULL "
        "AND dropoff_datetime <= pickup_datetime"
    ),
    "INVALID_PASSENGER_COUNT": "passenger_count IS NULL OR passenger_count <= 0",
    "INVALID_TRIP_DISTANCE": "trip_distance IS NULL OR trip_distance <= 0",
    "INVALID_FARE_AMOUNT": "fare_amount IS NULL OR fare_amount < 0",
    "INVALID_TOTAL_AMOUNT": "total_amount IS NULL OR total_amount < 0",
        "INVALID_PICKUP_ZONE": (
        "pickup_location_id IS NULL OR NOT EXISTS "
        "(SELECT 1 FROM dim_zones z "
        "WHERE z.LocationID = fact_trips.pickup_location_id)"
    ),
    "INVALID_DROPOFF_ZONE": (
        "dropoff_location_id IS NULL OR NOT EXISTS "
        "(SELECT 1 FROM dim_zones z "
        "WHERE z.LocationID = fact_trips.dropoff_location_id)"
    ),
}

REASON_CODES_SQL = (
    "NULLIF(CONCAT_WS(',', "
    + ", ".join(
        f"CASE WHEN {condition} THEN '{code}' END"
        for code, condition in RULES.items()
    )
    + "), '')"
)


def validate_trips(con):
    """Rebuild clean, quarantine and summary tables from fact_trips."""

    print("Starting data validation...")

    con.execute("BEGIN TRANSACTION")

    try:
        con.execute(f"""
            CREATE OR REPLACE TABLE clean_trips AS
            SELECT *, CAST(NULL AS VARCHAR) AS reason_codes
            FROM fact_trips
            WHERE {REASON_CODES_SQL} IS NULL
        """)

        con.execute(f"""
            CREATE OR REPLACE TABLE quarantine_trips AS
            SELECT *
            FROM (
                SELECT *, {REASON_CODES_SQL} AS reason_codes
                FROM fact_trips
            )
            WHERE reason_codes IS NOT NULL
        """)

        print("Clean and quarantine tables populated.")

        con.execute("""
            CREATE OR REPLACE TABLE validation_log AS
            WITH source AS (
                SELECT source_file, COUNT(*) AS rows_in
                FROM fact_trips
                GROUP BY source_file
            ),
            quarantined AS (
                SELECT source_file, COUNT(*) AS rows_quarantined
                FROM quarantine_trips
                GROUP BY source_file
            )
            SELECT
                REGEXP_EXTRACT(
                    s.source_file,
                    'yellow_tripdata_([0-9]{4}-[0-9]{2})',
                    1
                ) AS month,
                s.rows_in,
                s.rows_in - COALESCE(q.rows_quarantined, 0) AS rows_loaded,
                COALESCE(q.rows_quarantined, 0) AS rows_quarantined,
                CURRENT_TIMESTAMP AS run_timestamp
            FROM source s
            LEFT JOIN quarantined q USING (source_file)
            ORDER BY month
        """)

        print("Monthly validation logs generated.")

        # A trip failing several rules is counted once under each rule.
        # Revenue impact uses positive total_amount values only.
        rule_values = ", ".join(f"('{code}')" for code in RULES)

        con.execute(f"""
            CREATE OR REPLACE TABLE validation_rule_summary AS
            WITH all_rules(rule_code) AS (
                VALUES {rule_values}
            ),
            totals AS (
                SELECT
                    COUNT(*) AS total_rows,
                    COALESCE(SUM(CASE WHEN total_amount > 0
                                      THEN total_amount ELSE 0 END), 0)
                        AS total_revenue
                FROM fact_trips
            ),
            failures AS (
                SELECT
                    UNNEST(STRING_SPLIT(reason_codes, ',')) AS rule_code,
                    total_amount
                FROM quarantine_trips
            ),
            rule_stats AS (
                SELECT
                    rule_code,
                    COUNT(*) AS rejected_rows,
                    SUM(CASE WHEN total_amount > 0
                             THEN total_amount ELSE 0 END)
                        AS excluded_revenue
                FROM failures
                GROUP BY rule_code
            )
            SELECT
                r.rule_code,
                COALESCE(s.rejected_rows, 0) AS rejected_rows,
                ROUND(COALESCE(s.rejected_rows, 0) * 100.0
                      / NULLIF(t.total_rows, 0), 2) AS rejection_percentage,
                COALESCE(s.excluded_revenue, 0) AS excluded_revenue,
                ROUND(COALESCE(s.excluded_revenue, 0) * 100.0
                      / NULLIF(t.total_revenue, 0), 2)
                    AS revenue_impact_percentage,
                CURRENT_TIMESTAMP AS run_timestamp
            FROM all_rules r
            LEFT JOIN rule_stats s USING (rule_code)
            CROSS JOIN totals t
            ORDER BY r.rule_code
        """)

        print("Per-rule rejection and revenue summaries generated.")

        reconcile(con)

        con.execute("COMMIT")
        print("Validation results committed successfully.")

    except Exception:
        con.execute("ROLLBACK")
        raise


def reconcile(con):
    """Fail the run unless every fact row is in exactly one output table."""

    fact, clean, quarantined, bad_months = con.execute("""
        SELECT
            (SELECT COUNT(*) FROM fact_trips),
            (SELECT COUNT(*) FROM clean_trips),
            (SELECT COUNT(*) FROM quarantine_trips),
            (SELECT COUNT(*) FROM validation_log
             WHERE rows_in <> rows_loaded + rows_quarantined)
    """).fetchone()

    print(f"\nFact trips:       {fact:,}")
    print(f"Clean trips:      {clean:,} ({clean / max(fact, 1):.2%})")
    print(f"Quarantine trips: {quarantined:,} ({quarantined / max(fact, 1):.2%})")

    if clean + quarantined != fact or bad_months:
        raise RuntimeError(
            f"Reconciliation failed: {clean:,} clean + {quarantined:,} "
            f"quarantined != {fact:,} fact rows "
            f"({bad_months} months out of balance)"
        )

    print("Reconciliation: PASS (rows in = loaded + quarantined)")


def main():
    print(f"Warehouse: {DB_PATH}")
    con = connect()

    try:
        validate_trips(con)
        print("\nData validation completed successfully.")

    finally:
        con.close()


if __name__ == "__main__":
    main()
