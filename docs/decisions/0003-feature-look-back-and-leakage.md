# 0003: Record each feature's look-back so no feature leaks into the forecast

- **Date:** 18 Dec 2026
- **Status:** Proposed (for mentor review with the Phase 2 design document)
- **Requirement:** FR-2.01, NFR-03, AC-2.2; design document sections 7.1, 7.2 and 7.6

## Context

FleetSense forecasts hourly demand per zone for the **next seven days** (168
hours). A feature may only use information available at the forecast origin.

The design document lists `lag_1`, `lag_2`, `lag_24` and `lag_48` and rolling
windows over the previous 24, 48 and 168 hours. When forecasting hour 100 of
the week, demand 1, 2, 24 or 48 hours earlier has not happened yet. Fed
directly into a seven-day forecast, these features would use the future: the
leakage that AC-2.2 forbids. Section 7.6 leaves open whether forecasting is
recursive or direct by horizon.

## Decision

1. **Build every feature in the design document**, plus `lag_336` and two
   "safe" rolling means (`roll_mean_24_safe`, `roll_mean_168_safe`) whose
   windows end 168 hours before the target hour.
2. **Every feature is defined relative to its own row's hour** and uses only
   hours strictly before it. Rolling windows never include the current hour.
3. **A registry, `FEATURE_SPECS` in `features/build_features.py`, records each
   feature's `max_horizon_hours`**: the furthest horizon at which its value is
   known at the forecast origin.

   | Feature | Known up to |
   |---|---|
   | `lag_k` | k hours ahead |
   | `roll_*_24`, `roll_*_48`, `roll_*_168` | 1 hour ahead |
   | `roll_mean_24_safe`, `roll_mean_168_safe` | 168 hours ahead |
   | Calendar, shift, block and holiday columns | Any horizon |

4. **Models select features with `features_for_horizon(h)`.** A direct
   seven-day model uses `features_for_horizon(168)`: calendar, holidays,
   `lag_168`, `lag_336` and the two safe means. Short lags are only usable in a
   recursive model that feeds its own forecasts back in, or for horizons
   shorter than the lag.
5. **A unit test guards this.** `test_features_do_not_change_when_future_demand_changes`
   raises demand from hour 336 onward and asserts that no lag or rolling
   feature at or before hour 336 changes. It was checked by deliberately
   introducing leaks (a window that includes the current hour, `LEAD` instead of
   `LAG`); the test failed on each.

## Alternatives considered

- **Drop all lags under 168 hours**: simpler, but throws away features the
  modelling work may use in a recursive model or a short-horizon check.
- **Keep the short lags without a registry**: rejected; nothing would stop a
  model from using `lag_1` for a 168-hour forecast.

## Consequences

- The ML engineer chooses recursive or direct forecasting (design document 7.6)
  in the modelling task; the feature table supports both.
- Zone features from design document 7.4 ("zone group", "historical zone
  demand") are not in the table yet: computed over the whole year they would
  use the test period. They are built inside each backtest fold from training
  data only (stories S07, S09).
