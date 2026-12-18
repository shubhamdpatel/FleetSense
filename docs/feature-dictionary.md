# Feature dictionary: `zone_hour_features`

Built by `make features` (also step 5 of `make pipeline`) from `clean_trips`.
Code: `features/build_features.py`. Tests: `tests/test_features.py`.

- **Grain:** one row per pickup zone per hour.
- **Outputs:** table `zone_hour_features` in the warehouse and
  `data/features/zone_hour_features.parquet` (not in Git).
- **2025 build:** 2,277,600 rows (260 zones x 8,760 hours), 35,002,939 trips,
  data version `71510d29ccbd`, about 40 seconds.
- **Run log:** each build adds a row to `feature_build_log` (period, rows in,
  rows out, zones, trips, data version, duration).

"Known up to" is the furthest forecast horizon at which the value is available
at the forecast origin; a seven-day forecast uses only features known up to
168 hours or more (`features_for_horizon(168)`). See decision
[0003](decisions/0003-feature-look-back-and-leakage.md); grid rules are in
[0004](decisions/0004-feature-grid-zones-time-and-holidays.md).

## Keys, target and lineage

| Column | Type | Description |
|---|---|---|
| `pickup_location_id` | INTEGER | TLC pickup zone (PULocationID). Zones 264 and 265 excluded |
| `pickup_hour` | TIMESTAMP | Start of the hour, New York local clock time |
| `trip_count` | BIGINT | **Target.** Valid trips that started in the zone in the hour; 0 if none |
| `source_covered` | BOOLEAN | The month's source file was loaded, so a 0 is a real zero |
| `data_version` | VARCHAR | 12-character hash of the raw files' checksums (`data/raw/manifest.json`) |

## Calendar and client time blocks (known up to any horizon)

| Column | Type | Description |
|---|---|---|
| `hour` | INTEGER | Hour of day, 0-23 |
| `day_of_week` | INTEGER | ISO day of week, 1 = Monday, 7 = Sunday |
| `day_of_month` | INTEGER | 1-31 |
| `month` | INTEGER | 1-12 |
| `is_weekend` | BOOLEAN | Saturday or Sunday |
| `shift_4h` | INTEGER | Start hour of the CR-2 four-hour shift: 0, 4, 8, 12, 16 or 20 |
| `block` | VARCHAR | Harbourline block: `clinic` (08:00-19:59) or `overnight` (20:00-07:59) |
| `block_date` | DATE | Date the block starts; 00:00-07:59 belongs to the previous day's overnight block |

## Holidays (known up to any horizon)

| Column | Type | Description |
|---|---|---|
| `is_holiday` | BOOLEAN | US federal public holiday, including observed days |
| `is_ny_state_holiday` | BOOLEAN | New York State-only holiday (not federal) |
| `holiday_name` | VARCHAR | Name of the holiday, or NULL. For reading only, not a model input |
| `block_is_holiday` | BOOLEAN | `block_date` is a federal holiday |

## Lags (known up to k hours ahead)

Trips in the same zone k hours earlier. NULL in the first k hours of the grid.

| Column | Known up to |
|---|---|
| `lag_1` | 1 hour |
| `lag_2` | 2 hours |
| `lag_24` | 24 hours |
| `lag_48` | 48 hours |
| `lag_168` | 168 hours (same hour last week; also the seasonal-naive baseline) |
| `lag_336` | 336 hours (same hour two weeks ago) |

## Rolling windows

Computed over the w hours before the row's hour; the current hour is never
included. NULL until the window holds w full hours.

| Column | Known up to | Description |
|---|---|---|
| `roll_mean_24`, `roll_sum_24`, `roll_std_24` | 1 hour | Mean, sum, sample standard deviation over the previous 24 hours |
| `roll_mean_48`, `roll_sum_48`, `roll_std_48` | 1 hour | The same over 48 hours |
| `roll_mean_168`, `roll_sum_168`, `roll_std_168` | 1 hour | The same over 168 hours |
| `roll_mean_24_safe` | 168 hours | Mean over the 24 hours ending 168 hours before (the same day last week) |
| `roll_mean_168_safe` | 168 hours | Mean over the 168 hours ending 168 hours before (the week before last week) |

## Not yet in the table

Design document 7.4 zone features ("zone group", "historical zone demand")
depend on the training period and are computed inside each backtest fold from
training data only, so the test period never leaks into them.
