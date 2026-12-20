"""Tests for ingestion, validation and download helpers (AC-1.1, AC-1.2)."""

import duckdb
import pytest

from pipeline import download, ingest, validate


def write_month(path, rows):
    """Write a tiny TLC-shaped Parquet file."""

    con = duckdb.connect()
    values = ", ".join(rows)
    con.execute(f"""
        COPY (
            SELECT * FROM (VALUES {values}) AS t(
                tpep_pickup_datetime, tpep_dropoff_datetime,
                passenger_count, trip_distance, PULocationID, DOLocationID,
                fare_amount, tip_amount, tolls_amount, total_amount,
                extra, mta_tax, improvement_surcharge, congestion_surcharge,
                Airport_fee, cbd_congestion_fee
            )
        ) TO '{path.as_posix()}' (FORMAT PARQUET)
    """)
    con.close()


def trip(pickup, dropoff, passengers=1, distance=2.0, fare=10.0, total=12.0):
    return (
        f"(TIMESTAMP '{pickup}', TIMESTAMP '{dropoff}', {passengers}, "
        f"{distance}, 100, 200, {fare}, 1.0, 0.0, {total}, "
        f"0.5, 0.5, 1.0, 2.5, 0.0, 0.0)"
    )


GOOD = trip("2025-01-01 10:00:00", "2025-01-01 10:20:00")
GOOD_2 = trip("2025-01-01 23:00:00", "2025-01-01 23:15:00", fare=15.0)
NO_PASSENGERS = trip("2025-01-02 09:00:00", "2025-01-02 09:10:00", passengers=0)
BACKWARDS = trip("2025-01-02 09:00:00", "2025-01-02 08:00:00", distance=0.0)


@pytest.fixture
def con():
    connection = duckdb.connect(":memory:")
    ingest.create_database(connection)
    connection.execute("CREATE TABLE dim_zones (LocationID INTEGER)")
    connection.execute("INSERT INTO dim_zones VALUES (100), (200)")
    yield connection
    connection.close()


def test_second_run_adds_no_rows(con, tmp_path):
    month = tmp_path / "yellow_tripdata_2025-01.parquet"
    write_month(month, [GOOD, GOOD_2, NO_PASSENGERS])

    assert ingest.load_monthly_data(con, month) == (3, 3, 0)
    assert ingest.load_monthly_data(con, month) == (3, 0, 3)

    assert con.execute("SELECT COUNT(*) FROM fact_trips").fetchone()[0] == 3
    assert con.execute(
        "SELECT COUNT(*), SUM(rows_loaded) FROM ingestion_log"
    ).fetchone() == (2, 3)


def test_duplicates_inside_one_file_are_loaded_once(con, tmp_path):
    month = tmp_path / "yellow_tripdata_2025-01.parquet"
    write_month(month, [GOOD, GOOD, GOOD_2])

    assert ingest.load_monthly_data(con, month) == (3, 2, 1)


def test_trip_repeated_in_a_later_file_is_skipped(con, tmp_path):
    january = tmp_path / "yellow_tripdata_2025-01.parquet"
    february = tmp_path / "yellow_tripdata_2025-02.parquet"
    write_month(january, [GOOD])
    write_month(february, [GOOD, GOOD_2])

    ingest.load_monthly_data(con, january)

    assert ingest.load_monthly_data(con, february) == (2, 1, 1)


def test_validation_accounts_for_every_row(con, tmp_path):
    month = tmp_path / "yellow_tripdata_2025-01.parquet"
    write_month(month, [GOOD, GOOD_2, NO_PASSENGERS, BACKWARDS])
    ingest.load_monthly_data(con, month)

    validate.validate_trips(con)

    assert con.execute("SELECT COUNT(*) FROM clean_trips").fetchone()[0] == 2

    reasons = dict(con.execute("""
        SELECT CAST(pickup_datetime AS VARCHAR) || '|' || passenger_count,
               reason_codes
        FROM quarantine_trips
    """).fetchall())
    assert reasons == {
        "2025-01-02 09:00:00|0.0": "INVALID_PASSENGER_COUNT",
        "2025-01-02 09:00:00|1.0": "INVALID_TRIP_TIME,INVALID_TRIP_DISTANCE",
    }

    assert con.execute(
        "SELECT month, rows_in, rows_loaded, rows_quarantined FROM validation_log"
    ).fetchall() == [("2025-01", 4, 2, 2)]

    rules = dict(con.execute(
        "SELECT rule_code, rejected_rows FROM validation_rule_summary"
    ).fetchall())
    assert len(rules) == 7
    assert rules["INVALID_TRIP_TIME"] == 1
    assert rules["INVALID_PASSENGER_COUNT"] == 1
    assert rules["MISSING_PICKUP_TIME"] == 0


def test_validation_rerun_replaces_previous_results(con, tmp_path):
    month = tmp_path / "yellow_tripdata_2025-01.parquet"
    write_month(month, [GOOD, NO_PASSENGERS])
    ingest.load_monthly_data(con, month)

    validate.validate_trips(con)
    validate.validate_trips(con)

    assert con.execute(
        "SELECT (SELECT COUNT(*) FROM clean_trips), "
        "(SELECT COUNT(*) FROM quarantine_trips), "
        "(SELECT COUNT(*) FROM validation_log)"
    ).fetchone() == (1, 1, 1)


def test_month_range_crosses_year_end():
    assert download.month_range("2025-11", 3) == ["2025-11", "2025-12", "2026-01"]
    assert len(download.month_range("2025-01", 12)) == 12


def test_parquet_row_count_rejects_corrupt_file(tmp_path):
    good = tmp_path / "good.parquet"
    write_month(good, [GOOD, GOOD_2])
    assert download.parquet_row_count(good) == 2

    truncated = tmp_path / "truncated.parquet"
    truncated.write_bytes(good.read_bytes()[:-20])
    with pytest.raises(duckdb.Error):
        download.parquet_row_count(truncated)
