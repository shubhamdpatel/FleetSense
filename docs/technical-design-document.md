FLEETSENSE

Phase 2 – Technical Design Document

Forecasting Models and Prediction Service

Organization: LogicVeda Technologies
Project: FleetSense – Demand Forecasting and Operations Analytics Platform
Client: MetroCab (Fictional Client)
Prepared by: Shravani Mamile
Mentor: Chandan Mishra
Phase: Phase 2
Version: 2.0 – Technical Design
PRD Reference: LV-DS-FLEETSENSE-P2 – Version 1.0
Project Duration: 7 December 2026 – 7 January 2027
Target Release: v2.0.0
Document Status: Draft for Mentor Review and Approval

---

Document Control

Field| Details
Document Name| FleetSense Phase 2 Technical Design
Project Owner| FleetSense Team
Prepared By| Shravani Mamile
Mentor| Chandan Mishra
Version| 2.0
Release Version| v2.0.0
Review Status| Pending Mentor Approval

Revision History

Version| Description
1.0| Phase 1 Technical Design
2.0| Phase 2 Forecasting and Prediction Service Design

---

1. Executive Summary

FleetSense is a taxi demand forecasting and operations analytics platform designed to help transportation companies understand demand patterns and improve operational planning.

Phase 1 established the data foundation using NYC Yellow Taxi trip records, Parquet, DuckDB, Python and Streamlit.

Phase 2 extends this foundation by introducing forecasting models and a prediction service.

The main objective is to forecast hourly taxi demand for individual pickup zones for the next seven days. These forecasts will help MetroCab dispatchers identify areas with higher expected demand and make better vehicle allocation decisions.

The Phase 2 implementation includes:

- Historical data processing and feature engineering.
- Seasonal-naive baseline forecasting.
- Comparison of at least two model families.
- Rolling-origin backtesting.
- Top-10 pickup-zone ranking for four-hour shifts.
- Prediction intervals and coverage evaluation.
- MLflow experiment tracking.
- FastAPI prediction service.
- Model documentation and evaluation reports.

The system will use a reproducible and testable architecture, ensuring that forecasting results are reliable and that future information does not leak into model training.

2. Project Overview

2.1 Background

Taxi demand changes based on time, location, weekdays, weekends, holidays and other operational conditions.

Without accurate demand forecasts, dispatchers may find it difficult to identify where vehicles will be needed during upcoming shifts.

FleetSense addresses this challenge by analysing historical trip records and forecasting future hourly demand by pickup zone.

2.2 Business Problem

MetroCab operates taxi and ride-hailing services in New York City.

The operations team needs to understand:

- Which pickup zones will have high demand?
- Which areas will require more vehicles?
- How will demand change during different hours?
- Which zones will be busiest during upcoming four-hour shifts?
- How reliable are the forecasts?

The platform will provide forecast information to support these decisions.

2.3 Project Objectives

1. Forecast taxi demand for each pickup zone.
2. Generate forecasts for the next seven days.
3. Compare machine learning models with a seasonal-naive baseline.
4. Evaluate forecast accuracy using chronological backtesting.
5. Identify the Top-10 busiest zones for four-hour shifts.
6. Provide prediction intervals to communicate uncertainty.
7. Track experiments and model versions.
8. Develop a prediction API using FastAPI.

2.4 Success Criteria

The project will be considered ready for release when:

- The feature pipeline is tested.
- The seasonal-naive baseline is evaluated.
- At least two model families are compared.
- At least three backtesting folds are completed.
- Experiments are tracked in MLflow.
- The prediction API returns validated seven-day forecasts.
- Top-10 rankings are checked against actual results.
- CR-2 interval coverage is evaluated.
- CI checks pass on the release tag.

3. Project Scope

3.1 In Scope

- Data preparation and feature engineering.
- Lag and rolling-window calculations.
- Calendar and public-holiday features.
- Baseline forecasting.
- Machine learning model comparison.
- Rolling-origin backtesting.
- Zone-level forecasting.
- Four-hour shift aggregation.
- Top-10 zone ranking.
- Prediction intervals.
- MLflow tracking.
- FastAPI development.
- Automated testing.
- Documentation and release preparation.

3.2 Out of Scope

- Deep-learning models.
- Real-time streaming data ingestion.
- Paid cloud forecasting services.
- Driver-level personal performance tracking.
- Individual passenger identification.

4. Functional Requirements

ID| Requirement| Description
FR-2.01| Feature Pipeline| Build tested lag, rolling and calendar features per zone and hour, including public-holiday flags.
FR-2.02| Baselines| Score a seasonal-naive baseline first and report it beside every model.
FR-2.03| Models| Compare at least two model families.
FR-2.04| Backtesting| Perform rolling-origin evaluation over at least three folds.
FR-2.05| Experiment Tracking| Log parameters, data version, metrics and model artefacts in MLflow.
FR-2.06| Prediction API| Develop a FastAPI service returning a seven-day hourly forecast for a zone.
FR-2.07| Model Card| Document intended use, training data, performance and known weaknesses.
FR-2.08| Client Requirement| Return the Top-10 zones for a four-hour shift and compare them against actual Top-10 zones.
CR-2| Change Request| Provide shift-level forecasts with prediction intervals and report empirical coverage.

5. System Architecture

5.1 Architecture Overview

FleetSense Phase 2 will extend the Phase 1 data pipeline with forecasting and model-serving components.

Main Components

1. Data Source Layer
2. Data Processing Layer
3. Feature Engineering Layer
4. Forecasting Layer
5. Model Evaluation Layer
6. Experiment Tracking Layer
7. Prediction API Layer
8. Dashboard and Reporting Layer

5.2 Architecture Flow

NYC TLC Parquet Data

↓

Python Data Ingestion

↓

DuckDB Warehouse and Validated Data

↓

Feature Engineering

↓

Seasonal-Naive Baseline and Candidate Models

↓

Rolling-Origin Backtesting

↓

MLflow Experiment Tracking

↓

Selected Model Artefact

↓

FastAPI Prediction Service

↓

Streamlit Dashboard and Operations Reports

5.3 Technology Stack

Component| Technology
Programming Language| Python
Data Processing| Pandas
Data Storage| Parquet
Query Engine| DuckDB
SQL Processing| SQL
Feature Engineering| Python and DuckDB SQL
Baseline and ML Models| Approved statistical and machine learning libraries
Gradient Boosting Candidate| LightGBM or approved alternative
Experiment Tracking| MLflow
API Framework| FastAPI
Dashboard| Streamlit
Testing| Pytest
Code Quality| Ruff
Version Control| Git and GitHub
CI/CD| GitHub Actions

6. Data Sources and Data Preparation

6.1 Data Sources

The project uses the following datasets:

1. NYC TLC Yellow Taxi Trip Records

Monthly Parquet files containing:

- Pickup datetime.
- Drop-off datetime.
- Pickup location ID.
- Drop-off location ID.
- Passenger count.
- Trip distance.
- Fare amount.
- Tip amount.
- Tolls and surcharge information.

2. NYC TLC Data Dictionary

Used to understand source-column meanings and data definitions.

3. NYC Taxi Zone Lookup

Used to map location IDs to boroughs, zone names and service zones.

6.2 Data Preparation

The following steps will be performed:

1. Read validated trip data from the Phase 1 warehouse.
2. Check the required columns.
3. Convert timestamps to the agreed hourly convention.
4. Aggregate valid trips by pickup zone and hour.
5. Build a continuous hourly index for each zone.
6. Identify missing hourly records.
7. Distinguish confirmed zero-demand periods from missing source coverage.
8. Store processed features in a reproducible format.

6.3 Forecast Target

The target variable is:

"trip_count"

It represents the number of valid taxi trips beginning in a particular pickup zone during a particular hour.

Field| Description
pickup_hour| Hourly pickup timestamp
PULocationID| Pickup zone identifier
trip_count| Number of valid trips
data_version| Source data version

Forecast Horizon: 168 hourly steps, equivalent to seven days.

7. Feature Engineering

Feature engineering converts historical demand and calendar information into model inputs.

All features must use information available at the forecast origin.

7.1 Lag Features

Lag features represent previous demand values.

Feature| Description
lag_1| Demand one hour earlier
lag_2| Demand two hours earlier
lag_24| Demand 24 hours earlier
lag_48| Demand 48 hours earlier
lag_168| Demand one week earlier

7.2 Rolling Features

Rolling features summarize historical demand.

- Previous 24-hour average.
- Previous 48-hour average.
- Previous 168-hour average.
- Rolling sum.
- Rolling standard deviation.

The target series must be shifted appropriately before calculating rolling features to prevent leakage.

7.3 Calendar Features

- Hour of the day.
- Day of the week.
- Day of the month.
- Month.
- Weekend indicator.
- Public-holiday indicator.

7.4 Zone Features

- Pickup Zone ID.
- Zone group.
- Historical zone demand.

7.5 Feature Validation

Automated tests must verify:

- Correct lag alignment.
- Rolling-window boundaries.
- Calendar feature values.
- Holiday flags.
- Missing-value handling.
- Zone grouping.
- No future information in features.

7.6 Multi-Step Forecasting

The forecasting pipeline must define how future lag and rolling features are generated when actual future demand is unavailable.

Possible approaches include:

- Recursive forecasting.
- Direct forecasting by horizon.

The selected approach must be documented and evaluated using the same chronological backtesting procedure.


7.7 Implementation (Week 2)

The feature table `zone_hour_features` is built by `make features` from `clean_trips` with DuckDB (`features/build_features.py`); every column is described in docs/feature-dictionary.md.

- All features in 7.1 to 7.3 are built, plus `lag_336` and two rolling means whose windows end 168 hours before the target hour.
- Lags of 1, 2, 24 and 48 hours are not known for a seven-day forecast. A registry records how far ahead each feature is known, and models select features with `features_for_horizon(h)`. See docs/decisions/0003-feature-look-back-and-leakage.md.
- Zone group and historical zone demand (7.4) are computed inside each backtest fold from training data only.
- Grid scope, local time, holidays and the client time blocks: docs/decisions/0004-feature-grid-zones-time-and-holidays.md and docs/client-requirements.md.

8. Baseline Forecasting

8.1 Seasonal-Naive Baseline

The required baseline predicts demand using the same hour from the previous week.

For example:

If the system needs to forecast demand for Monday at 10:00 AM, it uses the demand observed for the previous Monday at 10:00 AM.

This provides a simple reference against which more advanced models can be compared.

8.2 Baseline Evaluation

The baseline will be evaluated using:

- MAE.
- RMSE.
- WAPE, with documented handling of zero denominators.
- Segment-level forecasting errors.

The baseline must be reported beside every candidate model.

9. Machine Learning Models

At least two model families must be compared.

9.1 Model 1 – Gradient Boosting

A gradient-boosting model such as LightGBM may be evaluated.

Potential inputs:

- Lag features.
- Rolling features.
- Calendar features.
- Zone features.

Advantages:

- Can capture nonlinear relationships.
- Works with structured tabular features.
- Supports complex interactions between features.

9.2 Model 2 – Statistical Time-Series Model

A separate statistical forecasting model family will be evaluated.

The selected method must be appropriate for hourly seasonal demand and the available history.

The exact model and configuration require mentor approval.

9.3 Model Comparison

All models must be evaluated using:

- The same forecast target.
- The same time-based folds.
- The same forecast horizon.
- The same evaluation metrics.
- The same segment definitions.

The selected model should be based on reproducible evaluation results, not a single favourable validation period.

10. Backtesting and Model Evaluation

10.1 Why Backtesting Is Required

Forecasting models must be evaluated using historical periods that occur after their training periods.

Random train-test splitting is not appropriate for this time-series evaluation.

10.2 Rolling-Origin Evaluation

At least three chronological folds will be used.

Fold| Training Period| Validation Period
Fold 1| History before Origin 1| Next seven days
Fold 2| History before Origin 2| Next seven days
Fold 3| History before Origin 3| Next seven days

Exact dates must be selected from complete available history and recorded in experiment metadata.

10.3 Evaluation Metrics

Metric| Meaning
MAE| Average absolute difference between actual and predicted demand.
RMSE| Error measure that gives greater weight to large misses.
WAPE| Aggregate absolute error relative to actual demand.
Precision@10| Share of predicted Top-10 zones also present in the actual Top 10.

10.4 Segment-Level Evaluation

Results will be reported:

- Overall.
- By zone group.
- By hour band.
- By high-, medium- and low-volume zone groups, where defined.

The evaluation report must identify where a model performs worse than the baseline.

11. Client-Specific Requirement – Top-10 Zone Ranking

The Team Workspace specifies the following business rule:

Forecasts must be produced as a rolling peak-hour ranking for each zone. The API must return the Top-10 zones for any given four-hour shift, and the ranking must be checked against the actual Top 10 in backtesting.

11.1 Ranking Process

1. Generate hourly forecasts for eligible pickup zones.
2. Group forecast hours into the requested four-hour shift.
3. Calculate the approved ranking score for each zone.
4. Sort zones by forecast score.
5. Return the Top 10 zones.
6. Compare the predicted ranking against the actual Top 10 during backtesting.

11.2 Ranking Output

Field| Description
rank| Position of the zone
zone_id| Pickup zone ID
forecast_score| Approved ranking score
shift_start| Four-hour shift start
shift_end| Four-hour shift end

11.3 Ranking Validation

The team will evaluate:

- Predicted Top-10 zones.
- Actual Top-10 zones.
- Overlap count.
- Precision@10.
- Missed high-demand zones.

Important: The exact rolling peak-hour definition, shift boundaries, timezone and tie-breaking method require mentor confirmation before implementation.

12. CR-2 – Prediction Intervals and Shift Forecasts

CR-2 requires shift-level forecasts with prediction intervals.

12.1 Shift-Level Forecasting

Hourly forecasts will be aggregated into the approved four-hour shift windows.

The output will include:

- Point forecast.
- Lower prediction bound.
- Upper prediction bound.
- Shift identifier.
- Pickup zone.

12.2 Prediction Intervals

Prediction intervals communicate the uncertainty around a forecast.

For example, a forecast may provide:

- Lower bound: 80 trips.
- Point forecast: 100 trips.
- Upper bound: 125 trips.

These values are illustrative only, not actual FleetSense results.

The interval-generation method must be selected and validated.

12.3 Interval Coverage

For each evaluated shift, the team will check whether the actual demand falls between the lower and upper bounds.

The report will include:

- Nominal interval level.
- Empirical coverage.
- Interval width.
- Coverage by zone group.
- Coverage by hour band.

The nominal interval level and method require mentor approval.

13. MLflow Experiment Tracking

MLflow will be used to track forecasting experiments.

13.1 Information to Track

Item| Information
Experiment ID| Unique experiment reference
Run ID| Individual execution reference
Model Type| Model family
Parameters| Model configuration
Data Version| Source dataset reference
Feature Version| Feature-generation reference
Metrics| MAE, RMSE, WAPE and segment results
Backtesting| Fold definitions and results
Model Artefact| Saved trained model
Code Commit| Git commit reference

13.2 Benefits

- Reproducible experiments.
- Model comparison.
- Parameter tracking.
- Version management.
- Evaluation history.
- Model artefact traceability.

Large model binaries should not be committed directly to Git.

14. Prediction API Design

FastAPI will expose forecasting functionality to the dashboard and other approved consumers.

14.1 API Endpoints

Endpoint| Method| Purpose
"/health"| GET| Health check
"/version"| GET| API and model version
"/forecast/{zone_id}"| GET| Seven-day hourly forecast
"/forecast/top-zones"| GET| Top-10 zones for a four-hour shift

These are proposed endpoint paths and should be confirmed during implementation.

14.2 Forecast Response Fields

Field| Description
zone_id| Pickup zone identifier
forecast_origin| Forecast generation time
timestamp| Forecast hour or shift time
horizon| Forecast step
predicted_demand| Predicted trip count
lower_bound| Lower prediction bound
upper_bound| Upper prediction bound
model_version| Model version
data_version| Data version
rank| Zone ranking
score| Ranking score

14.3 Input Validation

The API must validate:

- Zone identifiers.
- Timestamp format.
- Shift parameters.
- Forecast horizon.
- Model availability.

Invalid requests must return clear error messages.

14.4 Performance Requirement

The PRD sets a target of less than 300 milliseconds at p95 for API response latency.

Performance must be measured and documented in the test report.

14.5 API Documentation

FastAPI will provide OpenAPI documentation describing:

- Available endpoints.
- Request parameters.
- Response fields.
- Validation rules.
- Error responses.

15. Streamlit Dashboard Integration

The Phase 1 Streamlit dashboard will be extended to support Phase 2 forecasting results.

Proposed features:

- Forecast date selection.
- Pickup-zone selection.
- Seven-day demand forecast.
- Hourly demand chart.
- Four-hour shift forecast.
- Top-10 zone ranking.
- Prediction intervals.
- Model version information.
- Forecast evaluation summary.

The dashboard must distinguish historical actual demand from future predicted demand.

16. Testing Strategy

Testing is required throughout the Phase 2 development process.

16.1 Unit Testing

Unit tests will cover:

- Feature calculations.
- Lag features.
- Rolling features.
- Calendar features.
- Holiday flags.
- Forecast output generation.
- Ranking calculations.
- Prediction interval calculations.
- API input validation.

16.2 Integration Testing

Integration tests will verify:

- Warehouse-to-feature pipeline.
- Feature-to-model pipeline.
- Model-to-API integration.
- API-to-dashboard integration.
- MLflow tracking.

16.3 Backtesting Tests

The evaluation pipeline will verify:

- Chronological fold order.
- No overlap of future information into training.
- Correct forecast horizon.
- Baseline comparison.
- Segment-level reporting.

16.4 API Testing

The API will be tested for:

- Valid zone requests.
- Invalid zone requests.
- Missing parameters.
- Unsupported forecast horizons.
- Response structure.
- Prediction interval fields.
- Version endpoint.
- Health endpoint.

17. CI/CD and Release Management

GitHub Actions will be used for automated checks.

17.1 CI Checks

The workflow should include:

1. Automated tests using Pytest.
2. Code quality checks using Ruff.
3. Feature and metric validation.
4. Secret scanning.
5. Build and integration checks where configured.

17.2 Git Workflow

- "main": Stable release branch.
- "development": Active integration branch.
- Feature branches: Individual task development.
- Pull requests: Review and merge changes.

The release tag "v2.0.0" must have passing CI.

17.3 Release Deliverables

- Source code.
- Model artefacts and references.
- Evaluation report.
- Model card.
- Updated technical design.
- Data quality report.
- Test report.
- Runbook.
- Release notes.
- Dashboard and API links.

18. Non-Functional Requirements

ID| Requirement| Acceptance Evidence
NFR-01| Reproducibility| One command rebuilds required data and features.
NFR-02| Data Quality| Validation before model processing.
NFR-03| No Leakage| Time-based split and feature tests.
NFR-04| Honest Evaluation| Baseline and segment comparison.
NFR-05| Performance| 12 months processed under 15 minutes; API p95 under 300 ms.
NFR-06| Testing| Unit tests for every transformation and feature.
NFR-07| Traceability| Data versions and MLflow records.
NFR-08| Security| No secrets in Git.
NFR-09| Documentation| Model card, runbook, data dictionary and release notes.

Performance targets must be measured in a documented environment.

19. Risks and Mitigation

Risk| Impact| Mitigation
Data Leakage| Misleading model accuracy| Chronological splits and leakage tests
Sparse Zones| Unstable forecasts| Zone grouping and documented limi