# CR-2 Impact Assessment

## 1. Change Request

- ID: CR-2
- Requirement: Four-hour shift forecasts with prediction intervals and empirical coverage.
- Related story: S14
- Shared shift definition: 00:00, 04:00, 08:00, 12:00, 16:00 and 20:00.
- Status: Impact assessed; implementation and validation pending.

## 2. Current System

FleetSense currently generates hourly zone-level demand forecasts.

The existing feature pipeline already provides:

- shift_4h
- Hourly demand targets
- Historical lag features
- Rolling statistical features
- Seasonal Naive baseline
- Rolling-origin backtesting
- MLflow experiment tracking

The existing hourly forecast can be aggregated into
four-hour shift totals.

## 3. Required Changes

CR-2 requires the system to provide:

1. Four-hour demand forecasts for each pickup zone.
2. A lower prediction bound for each forecast.
3. An upper prediction bound for each forecast.
4. Empirical prediction interval coverage during backtesting.
5. API output containing the forecast and prediction bounds.

The shared four-hour shift definition must remain consistent
across R1, R2 and CR-2.

## 4. Expected Technical Impact

### Feature Engineering
- Reuse the existing shift_4h feature.
- Aggregate hourly actual demand into four-hour targets.
- Ensure every forecast belongs to exactly one shift.

### Model Development
- Extend the forecasting output to include lower and upper
  prediction bounds.
- Define the prediction interval level before evaluation.
- Ensure the lower bound does not exceed the upper bound.

### Evaluation
- Evaluate four-hour shift forecasts using MAE and WAPE.
- Calculate empirical coverage:

  Coverage = Actual values inside prediction intervals
             / Total evaluated observations

- Report coverage by fold and overall.
- Compare observed coverage with the selected target level.

### API
- Return zone ID, shift start, point forecast,
  lower bound and upper bound.
- Preserve existing API compatibility where possible.

### Testing
- Test four-hour aggregation.
- Test lower bound <= upper bound.
- Test empirical coverage calculation.
- Test API response fields.
- Test that shift boundaries are correct.

## 5. Estimated Effort

| Work area | Estimated effort |
|---|---|
| Requirements and design | 0.5 day |
| Four-hour target preparation | 0.5–1 day |
| Prediction interval implementation | 1–2 days |
| Backtesting and coverage evaluation | 1 day |
| API and automated tests | 1–2 days |
| Documentation and review | 0.5 day |

Preliminary total estimate: 4.5–7 days.

This is a planning estimate, not measured implementation
time. Actual effort depends on the selected interval
method and API integration scope.

## 6. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Prediction intervals are poorly calibrated | Measure empirical coverage on held-out folds |
| Sparse zones produce unstable intervals | Report results by zone and inspect low-volume zones |
| Shift aggregation causes inconsistencies | Test hourly-to-four-hour reconciliation |
| API changes break existing consumers | Preserve existing fields and add tests |
| Data leakage affects coverage | Use rolling-origin evaluation |

## 7. Dependencies

- Existing zone_hour_features table.
- Existing shift_4h feature.
- Historical hourly demand data.
- Seasonal Naive baseline.
- Backtesting framework.
- API implementation and test suite.

## 8. Expected Deliverables

- Four-hour shift target dataset.
- Forecasts with lower and upper prediction bounds.
- Empirical coverage evaluation report.
- Automated tests.
- Updated API response.
- Updated technical design and model documentation.

## 9. Conclusion

CR-2 extends FleetSense from point forecasts to
four-hour shift forecasts with prediction intervals.

The existing shift_4h feature reduces the amount of
additional feature engineering required.

The main implementation effort is expected in
prediction interval generation, empirical coverage
evaluation, API integration and automated testing.

Implementation and production readiness must be
confirmed through testing and review.