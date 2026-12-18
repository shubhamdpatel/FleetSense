# 0004: Feature grid scope, local time, holidays and client time blocks

- **Date:** 18 Dec 2026
- **Status:** Proposed. The client time blocks need mentor confirmation.
- **Requirement:** FR-2.01, NFR-02, FR-2.08, CR-2; design document sections 6.2 and 6.3

## Decisions

### Source
Features are built from `clean_trips` (validated trips), not from the raw
Parquet files, as design document 6.2 requires. In January 2025, 19% of the
raw rows were quarantined; building from raw files would inflate demand.

### Zones
The grid holds every zone with at least one pickup in the period, **except
264 "Unknown" and 265 "Outside of NYC"** (80,396 trips in 2025): no vehicle can
be sent there. That gives **260 zones** in 2025. Zones 103, 104 and 110 had no
pickups all year and are absent.

### Complete grid and zero demand
Every zone has a row for every hour, with `trip_count = 0` where no trip
started. Lags and rolling windows therefore count real hours, not rows.
`source_covered` is true when the month's source file was loaded, so a zero in
a covered month is a real zero, not missing data (design document 6.2, step 7).
The build stops if the grid's trip total differs from `clean_trips` for the
same period and zones.

### Local clock time
TLC timestamps are New York local clock time without a time zone, and the grid
uses them as published:

- On 9 Mar 2025 the clock skipped 02:00, so that hour exists with 0 trips.
- On 2 Nov 2025 the clock repeated 01:00, so that hour holds about two hours of
  trips (6,530, against 4,617 at 00:00 and 2,181 at 02:00).

These two hours a year are kept as they are and named in the model card as a
known weakness.

### Holidays
The `holidays` package (pinned in `uv.lock`) gives US federal and New York State
holidays, including observed days.

- `is_holiday`: the 11 US federal holidays, when most offices and schools close.
- `is_ny_state_holiday`: New York State-only days (Lincoln's Birthday, Susan B.
  Anthony Day, Election Day). Most people work, so they are kept separate.
- `block_is_holiday`: the block's date is a federal holiday, so the overnight
  block that starts on Christmas evening counts as Christmas.

### Client time blocks (needs mentor confirmation)
CR-2 four-hour shifts start at 00, 04, 08, 12, 16 and 20 (`shift_4h`).
Harbourline's clinic block is **08:00-19:59** and the overnight block
**20:00-07:59**, dated by the day it starts (`block`, `block_date`). Each block
is exactly three CR-2 shifts. The hours are constants at the top of
`features/build_features.py`, so a change is one edit.
See [client-requirements.md](../client-requirements.md).

## Consequences

- 57% of zone-hours are zero; 169 of 260 zones have no trips in at least half
  their hours, and 52 zones in at least 90%. The models must group or treat
  sparse zones (PRD risk "sparse zones produce unstable forecasts").
- One `clean_trips` row has a 2007 pickup date. It falls outside the grid and
  is ignored, but a date-range check belongs in the data-quality work (S05).
