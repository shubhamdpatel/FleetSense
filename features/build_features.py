"""Build the zone x hour feature table from validated trips (FR-2.01).

    python -m features.build_features      # or: make features

Source: clean_trips in the DuckDB warehouse, which ingestion loaded from the
TLC Parquet files and validation checked first (NFR-02). Output:

  * table zone_hour_features in the warehouse
  * data/features/zone_hour_features.parquet (not in Git)

One row per pickup zone per hour. Every feature uses only trips that started
before the row's hour; FEATURE_SPECS records how far ahead each feature is
known, so a model forecasting h hours ahead uses features_for_horizon(h)
(NFR-03, AC-2.2).

Each step is a separate function that reads one table and writes another, so
each can be unit tested on a small table.
"""

import hashlib
import json
import sys
import time
from dataclasses import dataclass
from pathlib import Path

import holidays

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from pipeline import ingest  # noqa: E402

MANIFEST_FILE = PROJECT_ROOT / "data" / "raw" / "manifest.json"
FEATURE_DIR = PROJECT_ROOT / "data" / "features"
FEATURE_TABLE = "zone_hour_features"

# Location IDs that are not places a vehicle can be sent: 264 "Unknown",
# 265 "Outside of NYC" (TLC zone lookup).
EXCLUDED_ZONES = (264, 265)

LAGS = (1, 2, 24, 48, 168, 336)
ROLLING_WINDOWS = (24, 48, 168)

# Windows that end one week before the target hour, so they are known for the
# whole seven-day forecast horizon.
SAFE_OFFSET = 168
SAFE_WINDOWS = (24, 168)

# Client time blocks (see docs/client-requirements.md). CR-2 four-hour shifts
# start at 00, 04, 08, 12, 16 and 20. Harbourline's clinic block is
# 08:00-19:59 and the overnight block 20:00-07:59, dated by the day it starts.
SHIFT_HOURS = 4
CLINIC_START_HOUR = 8
CLINIC_END_HOUR = 20


# --------------------------------------------------
# FEATURE REGISTRY
# --------------------------------------------------

@dataclass(frozen=True)
class FeatureSpec:
    name: str
    kind: str
    # Furthest forecast horizon, in hours, at which the feature is known.
    # None: known for any horizon (calendar facts).
    max_horizon_hours: int | None
    description: str


def _specs() -> list[FeatureSpec]:
    specs = [
        FeatureSpec("hour", "calendar", None, "Hour of day, 0-23"),
        FeatureSpec("day_of_week", "calendar", None, "ISO day of week, 1 = Monday, 7 = Sunday"),
        FeatureSpec("day_of_month", "calendar", None, "Day of month, 1-31"),
        FeatureSpec("month", "calendar", None, "Month, 1-12"),
        FeatureSpec("is_weekend", "calendar", None, "Saturday or Sunday"),
        FeatureSpec("shift_4h", "calendar", None, "Start hour of the CR-2 four-hour shift"),
        FeatureSpec("block", "calendar", None, "Client block: clinic (08-19) or overnight"),
        FeatureSpec("is_holiday", "holiday", None, "US federal public holiday (incl. observed)"),
        FeatureSpec("is_ny_state_holiday", "holiday", None, "New York State-only holiday"),
        FeatureSpec("block_is_holiday", "holiday", None, "The block's date is a federal holiday"),
    ]
    for lag in LAGS:
        specs.append(FeatureSpec(
            f"lag_{lag}", "lag", lag, f"Trips in the same zone {lag} hours earlier"))
    for w in ROLLING_WINDOWS:
        for stat, text in (("mean", "Mean"), ("sum", "Sum"), ("std", "Standard deviation")):
            specs.append(FeatureSpec(
                f"roll_{stat}_{w}", "rolling", 1,
                f"{text} of trips over the {w} hours before the hour"))
    for w in SAFE_WINDOWS:
        specs.append(FeatureSpec(
            f"roll_mean_{w}_safe", "rolling", SAFE_OFFSET,
            f"Mean of trips over the {w} hours ending {SAFE_OFFSET} hours before the hour"))
    return specs


FEATURE_SPECS = _specs()


def features_for_horizon(horizon_hours: int) -> list[str]:
    """Names of the features known when forecasting horizon_hours ahead."""

    return [
        s.name for s in FEATURE_SPECS
        if s.max_horizon_hours is None or s.max_horizon_hours >= horizon_hours
    ]


# --------------------------------------------------
# STEP FUNCTIONS
# --------------------------------------------------

def data_version(manifest_path: Path = MANIFEST_FILE) -> str:
    """Short hash of the raw files' checksums: changes when any input changes."""

    manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    checksums = sorted((name, entry.get("sha256", "")) for name, entry in manifest.items())
    return hashlib.sha256(json.dumps(checksums).encode()).hexdigest()[:12]


def covered_period(con, source: str = "clean_trips") -> tuple[str, str]:
    """First hour and end (exclusive) of the months that have a loaded source file."""

    first, last = con.execute(f"""
        SELECT MIN(month), MAX(month)
        FROM (
            SELECT DISTINCT regexp_extract(source_file, '(\\d{{4}}-\\d{{2}})', 1) AS month
            FROM {source}
        )
    """).fetchone()
    if first is None:
        raise ValueError(f"{source} has no rows with a month in source_file")
    start = f"{first}-01"
    end = con.execute(
        f"SELECT strftime(DATE '{last}-01' + INTERVAL 1 MONTH, '%Y-%m-%d')"
    ).fetchone()[0]
    return start, end


def build_demand_grid(
    con, start: str, end: str, target: str,
    source: str = "clean_trips", version: str = "unversioned",
) -> str:
    """Every zone x hour from start to end (exclusive), with trip_count.

    Hours with no trips get trip_count 0. source_covered is true when a source
    file for that month was loaded, so a zero there is a real zero and not a
    missing month. Zones are those with at least one trip in the period,
    except EXCLUDED_ZONES. Times are local NYC clock times as published.
    """

    excluded = ", ".join(str(z) for z in EXCLUDED_ZONES)
    con.execute(f"""
        CREATE OR REPLACE TABLE {target} AS
        WITH counts AS (
            SELECT
                pickup_location_id,
                date_trunc('hour', pickup_datetime) AS pickup_hour,
                COUNT(*) AS trip_count
            FROM {source}
            WHERE pickup_datetime >= TIMESTAMP '{start}'
              AND pickup_datetime <  TIMESTAMP '{end}'
              AND pickup_location_id IS NOT NULL
              AND pickup_location_id NOT IN ({excluded})
            GROUP BY ALL
        ),
        zones AS (SELECT DISTINCT pickup_location_id FROM counts),
        hours AS (
            SELECT UNNEST(generate_series(
                TIMESTAMP '{start}', TIMESTAMP '{end}' - INTERVAL 1 HOUR, INTERVAL 1 HOUR
            )) AS pickup_hour
        ),
        covered AS (
            SELECT DISTINCT regexp_extract(source_file, '(\\d{{4}}-\\d{{2}})', 1) AS month
            FROM {source}
        )
        SELECT
            z.pickup_location_id,
            h.pickup_hour,
            COALESCE(c.trip_count, 0) AS trip_count,
            strftime(h.pickup_hour, '%Y-%m') IN (SELECT month FROM covered) AS source_covered,
            '{version}' AS data_version
        FROM zones z
        CROSS JOIN hours h
        LEFT JOIN counts c USING (pickup_location_id, pickup_hour)
        ORDER BY z.pickup_location_id, h.pickup_hour
    """)
    return target


def add_calendar_features(con, source: str, target: str) -> str:
    """Hour, weekday, day, month, weekend, CR-2 shift and client block columns."""

    con.execute(f"""
        CREATE OR REPLACE TABLE {target} AS
        SELECT
            *,
            CAST(hour(pickup_hour) AS INTEGER) AS hour,
            CAST(isodow(pickup_hour) AS INTEGER) AS day_of_week,
            CAST(day(pickup_hour) AS INTEGER) AS day_of_month,
            CAST(month(pickup_hour) AS INTEGER) AS month,
            isodow(pickup_hour) >= 6 AS is_weekend,
            CAST(hour(pickup_hour) // {SHIFT_HOURS} * {SHIFT_HOURS} AS INTEGER) AS shift_4h,
            CASE
                WHEN hour(pickup_hour) >= {CLINIC_START_HOUR}
                 AND hour(pickup_hour) <  {CLINIC_END_HOUR} THEN 'clinic'
                ELSE 'overnight'
            END AS block,
            CASE
                WHEN hour(pickup_hour) < {CLINIC_START_HOUR}
                THEN CAST(pickup_hour AS DATE) - INTERVAL 1 DAY
                ELSE CAST(pickup_hour AS DATE)
            END::DATE AS block_date
        FROM {source}
    """)
    return target


def holiday_calendar(years) -> list[tuple]:
    """(date, name, is_federal) for US federal and New York State-only holidays."""

    federal = holidays.country_holidays("US", years=years)
    new_york = holidays.country_holidays("US", subdiv="NY", years=years)
    rows = [(day, name, True) for day, name in federal.items()]
    rows += [(day, name, False) for day, name in new_york.items() if day not in federal]
    return sorted(rows)


def add_holiday_flags(con, source: str, target: str) -> str:
    """is_holiday, is_ny_state_holiday, holiday_name and block_is_holiday."""

    first, last = con.execute(
        f"SELECT year(MIN(pickup_hour)), year(MAX(pickup_hour)) FROM {source}"
    ).fetchone()
    rows = holiday_calendar(range(first - 1, last + 2))

    con.execute("CREATE OR REPLACE TEMP TABLE _holidays (day DATE, name VARCHAR, federal BOOLEAN)")
    con.executemany("INSERT INTO _holidays VALUES (?, ?, ?)", rows)
    con.execute(f"""
        CREATE OR REPLACE TABLE {target} AS
        SELECT
            s.*,
            COALESCE(h.federal, FALSE) AS is_holiday,
            COALESCE(NOT h.federal, FALSE) AS is_ny_state_holiday,
            h.name AS holiday_name,
            COALESCE(b.federal, FALSE) AS block_is_holiday
        FROM {source} s
        LEFT JOIN _holidays h ON h.day = CAST(s.pickup_hour AS DATE)
        LEFT JOIN (SELECT day, federal FROM _holidays WHERE federal) b ON b.day = s.block_date
    """)
    con.execute("DROP TABLE _holidays")
    return target


def _check_complete_grid(con, source: str) -> None:
    """Row-based windows equal hour-based windows only on a gap-free grid."""

    gaps = con.execute(f"""
        SELECT COUNT(*) FROM (
            SELECT pickup_hour - LAG(pickup_hour) OVER (
                PARTITION BY pickup_location_id ORDER BY pickup_hour) AS step
            FROM {source}
        ) WHERE step IS NOT NULL AND step <> INTERVAL 1 HOUR
    """).fetchone()[0]
    if gaps:
        raise ValueError(f"{source} is not a complete hourly grid ({gaps} gaps)")


def add_lag_features(con, source: str, target: str, lags=LAGS) -> str:
    """lag_k: trips in the same zone k hours earlier; NULL before the history starts."""

    _check_complete_grid(con, source)
    columns = ",\n".join(
        f"LAG(trip_count, {k}) OVER zone_time AS lag_{k}" for k in lags
    )
    con.execute(f"""
        CREATE OR REPLACE TABLE {target} AS
        SELECT *, {columns}
        FROM {source}
        WINDOW zone_time AS (PARTITION BY pickup_location_id ORDER BY pickup_hour)
    """)
    return target


def add_rolling_features(
    con, source: str, target: str,
    windows=ROLLING_WINDOWS, safe_windows=SAFE_WINDOWS, safe_offset=SAFE_OFFSET,
) -> str:
    """Rolling mean, sum and std ending one hour before the row, plus "safe" means.

    The current hour is never inside a window. A value is NULL until the
    window holds a full w hours of history.
    """

    _check_complete_grid(con, source)
    parts = []
    for w in windows:
        frame = f"(zone_time ROWS BETWEEN {w} PRECEDING AND 1 PRECEDING)"
        full = f"COUNT(trip_count) OVER {frame} = {w}"
        parts += [
            f"CASE WHEN {full} THEN AVG(trip_count) OVER {frame} END AS roll_mean_{w}",
            f"CASE WHEN {full} THEN SUM(trip_count) OVER {frame} END AS roll_sum_{w}",
            f"CASE WHEN {full} THEN STDDEV_SAMP(trip_count) OVER {frame} END AS roll_std_{w}",
        ]
    for w in safe_windows:
        frame = (f"(zone_time ROWS BETWEEN {safe_offset + w - 1} PRECEDING "
                 f"AND {safe_offset} PRECEDING)")
        parts.append(
            f"CASE WHEN COUNT(trip_count) OVER {frame} = {w} "
            f"THEN AVG(trip_count) OVER {frame} END AS roll_mean_{w}_safe")
    con.execute(f"""
        CREATE OR REPLACE TABLE {target} AS
        SELECT *, {", ".join(parts)}
        FROM {source}
        WINDOW zone_time AS (PARTITION BY pickup_location_id ORDER BY pickup_hour)
    """)
    return target


# --------------------------------------------------
# PIPELINE
# --------------------------------------------------

def build_features(
    con, start: str | None = None, end: str | None = None,
    target: str = FEATURE_TABLE, parquet_path: Path | None = None,
    source: str = "clean_trips", version: str | None = None,
) -> int:
    """Run every step and write the feature table; returns its row count."""

    if start is None or end is None:
        start, end = covered_period(con, source)
    if version is None:
        version = data_version() if MANIFEST_FILE.exists() else "unversioned"

    build_demand_grid(con, start, end, "_f_grid", source=source, version=version)
    add_calendar_features(con, "_f_grid", "_f_calendar")
    add_holiday_flags(con, "_f_calendar", "_f_holiday")
    add_lag_features(con, "_f_holiday", "_f_lag")
    add_rolling_features(con, "_f_lag", target)
    for step in ("_f_grid", "_f_calendar", "_f_holiday", "_f_lag"):
        con.execute(f"DROP TABLE {step}")

    if parquet_path is not None:
        Path(parquet_path).parent.mkdir(parents=True, exist_ok=True)
        con.execute(
            f"COPY (SELECT * FROM {target} ORDER BY pickup_location_id, pickup_hour) "
            f"TO '{Path(parquet_path).as_posix()}' (FORMAT parquet)"
        )
    return con.execute(f"SELECT COUNT(*) FROM {target}").fetchone()[0]


def record_build(con, start: str, end: str, seconds: float,
                 target: str = FEATURE_TABLE, source: str = "clean_trips") -> dict:
    """Reconcile the feature table with its source and log the run (NFR-07).

    Raises if the grid's trip total differs from the source trips in the same
    period and zones, so a silent loss of trips stops the pipeline.
    """

    excluded = ", ".join(str(z) for z in EXCLUDED_ZONES)
    # One source row is one trip, so rows in = trips in.
    rows_in = con.execute(f"""
        SELECT COUNT(*) FROM {source}
        WHERE pickup_datetime >= TIMESTAMP '{start}' AND pickup_datetime < TIMESTAMP '{end}'
          AND pickup_location_id IS NOT NULL AND pickup_location_id NOT IN ({excluded})
    """).fetchone()[0]
    rows_out, zones, trips_out, version = con.execute(f"""
        SELECT COUNT(*), COUNT(DISTINCT pickup_location_id), SUM(trip_count),
               ANY_VALUE(data_version)
        FROM {target}
    """).fetchone()
    if trips_out != rows_in:
        raise RuntimeError(
            f"{target} holds {trips_out:,} trips but {source} has {rows_in:,} for the period")

    entry = {
        "period_start": start, "period_end": end, "rows_in": rows_in,
        "rows_out": rows_out, "zones": zones, "trips": trips_out,
        "data_version": version, "duration_seconds": round(seconds, 1),
    }
    con.execute("""
        CREATE TABLE IF NOT EXISTS feature_build_log (
            run_timestamp TIMESTAMP, period_start DATE, period_end DATE,
            rows_in BIGINT, rows_out BIGINT, zones INTEGER, trips BIGINT,
            data_version VARCHAR, duration_seconds DOUBLE
        )
    """)
    con.execute(
        "INSERT INTO feature_build_log VALUES (now()::TIMESTAMP, ?, ?, ?, ?, ?, ?, ?, ?)",
        list(entry.values()),
    )
    return entry


def main() -> None:
    started = time.perf_counter()
    parquet_path = FEATURE_DIR / f"{FEATURE_TABLE}.parquet"
    con = ingest.connect()
    try:
        start, end = covered_period(con)
        print(f"Building {FEATURE_TABLE} for {start} to {end} (end exclusive)...")
        build_features(con, start, end, parquet_path=parquet_path)
        entry = record_build(con, start, end, time.perf_counter() - started)
        print(f"Rows in (clean trips): {entry['rows_in']:,}")
        print(f"Rows out (zone-hours): {entry['rows_out']:,} ({entry['zones']} zones), "
              f"trips reconciled: {entry['trips']:,}")
        print(f"Data version: {entry['data_version']}")
        print(f"Wrote table {FEATURE_TABLE} and {parquet_path.relative_to(PROJECT_ROOT)}")
    finally:
        con.close()
    print(f"Done in {time.perf_counter() - started:.1f} s")


if __name__ == "__main__":
    main()
