"""Unit tests for features/build_features.py (FR-2.01, NFR-03, NFR-06).

Every test uses a small in-memory table with values that can be worked out
by hand, so each expected number is visible in the test.
"""

import json
from datetime import date, datetime

import duckdb
import pytest

from features import build_features as bf


@pytest.fixture
def con():
    connection = duckdb.connect()
    yield connection
    connection.close()


def make_trips(con, rows, name="trips"):
    """rows: (zone, pickup_datetime string, source month 'YYYY-MM')."""

    con.execute(f"""CREATE OR REPLACE TABLE {name} (
        pickup_location_id INTEGER, pickup_datetime TIMESTAMP, source_file VARCHAR)""")
    con.executemany(
        f"INSERT INTO {name} VALUES (?, ?, ?)",
        [(z, ts, f"yellow_tripdata_{m}.parquet") for z, ts, m in rows],
    )


def make_series(con, zones=(1, 2), hours=400, name="grid", value="i"):
    """Complete grid where trip_count = value (an SQL expression of hour index i)."""

    zone_list = ", ".join(str(z) for z in zones)
    con.execute(f"""
        CREATE OR REPLACE TABLE {name} AS
        SELECT z.zone AS pickup_location_id,
               TIMESTAMP '2025-01-01' + INTERVAL (i) HOUR AS pickup_hour,
               CAST({value} AS BIGINT) AS trip_count
        FROM range(0, {hours}) t(i)
        CROSS JOIN (SELECT UNNEST([{zone_list}]) AS zone) z
    """)


def row(con, table, zone, ts, columns):
    return con.execute(
        f"SELECT {columns} FROM {table} WHERE pickup_location_id = ? AND pickup_hour = ?",
        [zone, ts],
    ).fetchone()


# --------------------------------------------------
# data_version and covered_period
# --------------------------------------------------

def test_data_version_is_stable_and_changes_with_input(tmp_path):
    manifest = tmp_path / "manifest.json"
    manifest.write_text(json.dumps({"a.parquet": {"sha256": "111"}, "b.csv": {"sha256": "222"}}))
    first = bf.data_version(manifest)
    assert first == bf.data_version(manifest)
    assert len(first) == 12

    manifest.write_text(json.dumps({"a.parquet": {"sha256": "999"}, "b.csv": {"sha256": "222"}}))
    assert bf.data_version(manifest) != first


def test_covered_period_spans_loaded_months(con):
    make_trips(con, [(1, "2025-01-15 10:00", "2025-01"), (1, "2025-03-02 10:00", "2025-03")])
    assert bf.covered_period(con, "trips") == ("2025-01-01", "2025-04-01")


# --------------------------------------------------
# build_demand_grid
# --------------------------------------------------

def test_demand_grid_fills_every_zone_hour(con):
    make_trips(con, [
        (1, "2025-01-01 00:10", "2025-01"),
        (1, "2025-01-01 00:50", "2025-01"),
        (2, "2025-01-01 02:30", "2025-01"),
    ])
    bf.build_demand_grid(con, "2025-01-01", "2025-01-02", "grid", source="trips", version="v1")

    count, trips, zones = con.execute(
        "SELECT COUNT(*), SUM(trip_count), COUNT(DISTINCT pickup_location_id) FROM grid"
    ).fetchone()
    assert (count, trips, zones) == (2 * 24, 3, 2)
    assert row(con, "grid", 1, "2025-01-01 00:00", "trip_count")[0] == 2
    assert row(con, "grid", 1, "2025-01-01 05:00", "trip_count")[0] == 0
    assert row(con, "grid", 2, "2025-01-01 02:00", "trip_count, data_version") == (1, "v1")


def test_demand_grid_drops_unknown_zones_and_trips_outside_period(con):
    make_trips(con, [
        (1, "2025-01-01 03:00", "2025-01"),
        (264, "2025-01-01 03:00", "2025-01"),   # Unknown
        (265, "2025-01-01 03:00", "2025-01"),   # Outside of NYC
        (1, "2007-12-05 18:45", "2025-01"),     # bad date in a January file
    ])
    bf.build_demand_grid(con, "2025-01-01", "2025-01-02", "grid", source="trips")

    zones = {z for (z,) in con.execute("SELECT DISTINCT pickup_location_id FROM grid").fetchall()}
    assert zones == {1}
    assert con.execute("SELECT SUM(trip_count) FROM grid").fetchone()[0] == 1


def test_demand_grid_marks_months_without_source_data(con):
    make_trips(con, [(1, "2025-01-31 23:30", "2025-01")])
    bf.build_demand_grid(con, "2025-01-31", "2025-02-02", "grid", source="trips")

    assert row(con, "grid", 1, "2025-01-31 12:00", "source_covered")[0] is True
    assert row(con, "grid", 1, "2025-02-01 12:00", "source_covered")[0] is False


# --------------------------------------------------
# add_calendar_features
# --------------------------------------------------

def test_calendar_features_on_known_dates(con):
    make_series(con, zones=(1,), hours=24 * 200)
    bf.add_calendar_features(con, "grid", "cal")

    # 4 July 2025 is a Friday; 5 July is a Saturday.
    assert row(con, "cal", 1, "2025-07-04 15:00",
               "hour, day_of_week, day_of_month, month, is_weekend") == (15, 5, 4, 7, False)
    assert row(con, "cal", 1, "2025-07-05 15:00", "day_of_week, is_weekend") == (6, True)


def test_shift_and_block_boundaries(con):
    make_series(con, zones=(1,), hours=48)
    bf.add_calendar_features(con, "grid", "cal")

    expected = {
        "2025-01-02 03:00": (0, "overnight", date(2025, 1, 1)),
        "2025-01-02 07:00": (4, "overnight", date(2025, 1, 1)),
        "2025-01-02 08:00": (8, "clinic", date(2025, 1, 2)),
        "2025-01-02 19:00": (16, "clinic", date(2025, 1, 2)),
        "2025-01-02 20:00": (20, "overnight", date(2025, 1, 2)),
        "2025-01-02 23:00": (20, "overnight", date(2025, 1, 2)),
    }
    for ts, values in expected.items():
        assert row(con, "cal", 1, ts, "shift_4h, block, block_date") == values, ts


def test_each_day_has_six_shifts_and_twelve_hours_per_block(con):
    make_series(con, zones=(1,), hours=24)
    bf.add_calendar_features(con, "grid", "cal")

    shifts = [s for (s,) in con.execute(
        "SELECT DISTINCT shift_4h FROM cal ORDER BY 1").fetchall()]
    assert shifts == [0, 4, 8, 12, 16, 20]
    blocks = dict(con.execute("SELECT block, COUNT(*) FROM cal GROUP BY 1").fetchall())
    assert blocks == {"clinic": 12, "overnight": 12}


# --------------------------------------------------
# holiday_calendar and add_holiday_flags
# --------------------------------------------------

def test_holiday_calendar_separates_federal_and_new_york_days():
    rows = {day: (name, federal) for day, name, federal in bf.holiday_calendar([2025])}
    assert rows[date(2025, 7, 4)] == ("Independence Day", True)
    assert rows[date(2025, 12, 25)][1] is True
    assert rows[date(2025, 2, 12)] == ("Lincoln's Birthday", False)
    assert date(2025, 3, 10) not in rows
    assert sum(federal for _, federal in rows.values()) == 11


def test_holiday_flags_on_rows(con):
    con.execute("""
        CREATE TABLE cal AS
        SELECT 1 AS pickup_location_id, ts AS pickup_hour, bd AS block_date
        FROM (VALUES
            (TIMESTAMP '2025-12-25 10:00', DATE '2025-12-25'),
            (TIMESTAMP '2025-12-26 03:00', DATE '2025-12-25'),
            (TIMESTAMP '2025-12-26 10:00', DATE '2025-12-26'),
            (TIMESTAMP '2025-02-12 10:00', DATE '2025-02-12')
        ) v(ts, bd)
    """)
    bf.add_holiday_flags(con, "cal", "hol")
    columns = "is_holiday, is_ny_state_holiday, holiday_name, block_is_holiday"

    assert row(con, "hol", 1, "2025-12-25 10:00", columns) == (True, False, "Christmas Day", True)
    # 03:00 on 26 Dec belongs to the Christmas overnight block.
    assert row(con, "hol", 1, "2025-12-26 03:00", columns) == (False, False, None, True)
    assert row(con, "hol", 1, "2025-12-26 10:00", columns) == (False, False, None, False)
    assert row(con, "hol", 1, "2025-02-12 10:00", columns) == (
        False, True, "Lincoln's Birthday", False)
    assert con.execute("SELECT COUNT(*) FROM hol").fetchone()[0] == 4


# --------------------------------------------------
# add_lag_features
# --------------------------------------------------

def test_lags_equal_the_value_k_hours_earlier(con):
    make_series(con, zones=(1,), hours=400)          # trip_count = hour index
    bf.add_lag_features(con, "grid", "lagged")

    at_hour_350 = row(con, "lagged", 1, datetime(2025, 1, 15, 14),  # index 350
                      ", ".join(f"lag_{k}" for k in bf.LAGS))
    assert at_hour_350 == tuple(350 - k for k in bf.LAGS)


def test_lags_are_null_before_history_and_never_cross_zones(con):
    make_series(con, zones=(1, 2), hours=200, value="i + pickup_location_id * 1000")
    bf.add_lag_features(con, "grid", "lagged", lags=(1, 168))

    assert row(con, "lagged", 2, "2025-01-01 00:00", "lag_1, lag_168") == (None, None)
    assert row(con, "lagged", 2, "2025-01-01 01:00", "lag_1")[0] == 2000  # zone 2, not zone 1
    assert row(con, "lagged", 2, datetime(2025, 1, 8, 0), "lag_168")[0] == 2000


def test_lags_refuse_a_grid_with_missing_hours(con):
    make_series(con, zones=(1,), hours=10)
    con.execute("DELETE FROM grid WHERE pickup_hour = TIMESTAMP '2025-01-01 05:00'")
    with pytest.raises(ValueError, match="not a complete hourly grid"):
        bf.add_lag_features(con, "grid", "lagged")


# --------------------------------------------------
# add_rolling_features
# --------------------------------------------------

def test_rolling_window_excludes_the_current_hour(con):
    make_series(con, zones=(1,), hours=30)           # trip_count = hour index
    bf.add_rolling_features(con, "grid", "rolled", windows=(24,), safe_windows=())

    # Hour 24: window is hours 0-23, mean 11.5, sum 276; hour 24 itself excluded.
    mean, total, std = row(con, "rolled", 1, "2025-01-02 00:00",
                           "roll_mean_24, roll_sum_24, roll_std_24")
    assert (mean, total) == (11.5, 276)
    assert std == pytest.approx(7.0711, abs=1e-4)
    # Hour 23 has only 23 hours of history.
    assert row(con, "rolled", 1, "2025-01-01 23:00", "roll_mean_24")[0] is None


def test_safe_window_ends_168_hours_before(con):
    make_series(con, zones=(1,), hours=400)
    bf.add_rolling_features(con, "grid", "rolled", windows=(), safe_windows=(24, 168))

    # Hour 191: 24-hour window ending at hour 23 -> hours 0-23, mean 11.5.
    assert row(con, "rolled", 1, datetime(2025, 1, 8, 23), "roll_mean_24_safe")[0] == 11.5
    # Hour 335: 168-hour window = hours 0-167, mean 83.5; hour 334 lacks history.
    assert row(con, "rolled", 1, datetime(2025, 1, 14, 23), "roll_mean_168_safe")[0] == 83.5
    assert row(con, "rolled", 1, datetime(2025, 1, 14, 22), "roll_mean_168_safe")[0] is None


# --------------------------------------------------
# Leakage and the feature registry
# --------------------------------------------------

def test_features_do_not_change_when_future_demand_changes(con):
    """Raise demand from hour 336 on; no feature at or before hour 336 may move."""

    make_series(con, zones=(1, 2), hours=400, value="(i * 7 + pickup_location_id) % 13")
    names = [s.name for s in bf.FEATURE_SPECS if s.kind in ("lag", "rolling")]
    cutoff = datetime(2025, 1, 15, 0)                # hour 336

    bf.add_lag_features(con, "grid", "lagged")
    bf.add_rolling_features(con, "lagged", "before")
    con.execute("UPDATE grid SET trip_count = trip_count + 500 WHERE pickup_hour >= ?", [cutoff])
    bf.add_lag_features(con, "grid", "lagged")
    bf.add_rolling_features(con, "lagged", "after")

    differs = " OR ".join(f"b.{n} IS DISTINCT FROM a.{n}" for n in names)
    changed = con.execute(f"""
        SELECT COUNT(*)
        FROM before b JOIN after a USING (pickup_location_id, pickup_hour)
        WHERE pickup_hour <= ? AND ({differs})
    """, [cutoff]).fetchone()[0]
    assert changed == 0

    # Sanity check that the test can fail: the next hour's lag_1 does change.
    hour_337 = datetime(2025, 1, 15, 1)
    assert row(con, "before", 1, hour_337, "lag_1") != row(con, "after", 1, hour_337, "lag_1")


def test_features_for_seven_day_horizon_exclude_short_lags():
    safe = bf.features_for_horizon(168)
    assert {"lag_168", "lag_336", "roll_mean_168_safe", "hour", "is_holiday"} <= set(safe)
    assert not {"lag_1", "lag_24", "lag_48", "roll_mean_24"} & set(safe)
    assert "lag_1" in bf.features_for_horizon(1)


# --------------------------------------------------
# build_features (all steps together)
# --------------------------------------------------

def test_build_features_writes_table_and_parquet(con, tmp_path):
    make_trips(con, [(z, f"2025-01-{d:02d} {h:02d}:15", "2025-01")
                     for z in (1, 2) for d in range(1, 22) for h in (8, 21)])
    out = tmp_path / "features.parquet"
    rows = bf.build_features(con, target="feat", parquet_path=out,
                             source="trips", version="test")

    assert rows == 2 * 31 * 24
    assert con.execute("SELECT SUM(trip_count) FROM feat").fetchone()[0] == 2 * 21 * 2
    table_columns = {c for (c,) in con.execute(
        "SELECT column_name FROM (DESCRIBE feat)").fetchall()}
    assert {s.name for s in bf.FEATURE_SPECS} <= table_columns
    parquet_rows = con.execute(
        f"SELECT COUNT(*) FROM read_parquet('{out.as_posix()}')").fetchone()[0]
    assert parquet_rows == rows
    leftovers = con.execute(
        "SELECT COUNT(*) FROM information_schema.tables WHERE table_name LIKE '_f_%'"
    ).fetchone()[0]
    assert leftovers == 0


# --------------------------------------------------
# record_build (run log, NFR-07)
# --------------------------------------------------

def test_record_build_logs_counts_and_stops_on_lost_trips(con):
    make_trips(con, [(1, "2025-01-01 08:15", "2025-01"), (2, "2025-01-01 09:15", "2025-01"),
                     (264, "2025-01-01 09:15", "2025-01")])
    bf.build_features(con, target="feat", source="trips", version="v9")

    entry = bf.record_build(con, "2025-01-01", "2025-02-01", 1.23, target="feat", source="trips")
    assert (entry["rows_in"], entry["rows_out"], entry["zones"], entry["trips"]) == (
        2, 2 * 31 * 24, 2, 2)
    assert entry["data_version"] == "v9"
    logged = con.execute("SELECT rows_in, rows_out, data_version FROM feature_build_log").fetchall()
    assert logged == [(2, 1488, "v9")]

    con.execute("UPDATE feat SET trip_count = 0")
    with pytest.raises(RuntimeError, match="trips"):
        bf.record_build(con, "2025-01-01", "2025-02-01", 1.0, target="feat", source="trips")
