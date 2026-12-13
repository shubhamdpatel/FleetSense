FleetSense – Release Notes

Project: FleetSense – Taxi Operations Analytics Platform
Client: Lanternfield Night Rides
Release Version: 1.0
Release Date: December 2, 2026
Reporting Period: January 1 – December 31, 2025
Release Status: Ready for Final Review

---

1. Executive Summary

FleetSense is a Taxi Operations Analytics Platform developed to analyze NYC Yellow Taxi trip data for the year 2025.

The platform provides insights into taxi demand patterns, revenue trends, pickup and drop-off zone performance, Day and Night shift comparisons, and data quality.

This release includes the data ingestion pipeline, DuckDB warehouse, data validation process, analytical metrics, interactive Streamlit dashboard, and automated testing.

2. Release Highlights

The Version 1.0 release includes:

- Processing of NYC Yellow Taxi monthly Parquet datasets for 2025.
- DuckDB-based analytical warehouse.
- Data validation and clean/quarantine record separation.
- Monthly validation logs and rule-level rejection summaries.
- Day and Night shift demand analysis.
- Pickup and drop-off zone analysis.
- Revenue analysis and CR-1 reporting.
- Interactive Streamlit dashboard.
- Automated testing using Pytest.
- GitHub-based version control and CI workflow.

3. Data Engineering and Warehouse

The platform uses Python, DuckDB, Pandas, and PyArrow for data ingestion and processing.

The warehouse includes the following tables:

Table| Purpose
"fact_trips"| Stores taxi trip records
"clean_trips"| Stores records passing validation
"quarantine_trips"| Stores records failing validation
"dim_zones"| Stores taxi zone reference information
"ingestion_log"| Maintains ingestion information
"validation_log"| Stores monthly validation results
"validation_rule_summary"| Stores rule-level rejection and revenue summaries

The validation process separates valid and invalid records to support reliable downstream analytics.

4. Operational Metrics

FleetSense provides operational analysis through the following metrics:

- Total Trips
- Base Fare Revenue
- Average Fare
- Trip Duration
- Hourly Demand
- Utilization Proxy

Demand analysis includes Day and Night shift comparisons.

Shift Definitions

Shift| Time Range
Day| 06:00–21:59
Night| 22:00–05:59

These definitions are used to analyze demand patterns across different operating periods.

5. Dashboard Features

The FleetSense Streamlit dashboard includes the following pages:

Dashboard Page| Features
App| Overall KPIs, zone demand ranking, hourly demand profile and CR-1 revenue impact
Executive Overview| Overall trip performance, revenue KPIs and daily demand trends
Demand Analysis| Hourly, daily and monthly demand patterns with Day and Night comparisons
Zone Analysis| Pickup and drop-off zone rankings and borough-level demand comparisons
Revenue Analysis| Revenue breakdown, monthly trends, borough comparisons and top revenue-generating zones
Data Quality| Validation summary, monthly trends, rule performance, quarantined records and ingestion monitoring

Live Dashboard:

https://fleetsense-taxi-dashboard.streamlit.app/

6. CR-1 Revenue Reporting

Revenue Impact of Tolls and Surcharges

The CR-1 requirement focuses on comparing revenue with and without tolls and surcharges across pickup zones.

The calculation includes:

- Base fare
- Tolls
- Extra charges
- Improvement surcharge
- Congestion surcharge
- Airport fee
- CBD congestion fee

MTA tax and tips are excluded from this calculation. Tips are reported separately.

Verified Revenue Results

Metric| Amount
Revenue Without Tolls and Surcharges| $694,361,198.46
Revenue With Tolls and Surcharges| $910,191,487.79
Additional Revenue| $215,830,289.33
Pickup Zones Analyzed| 262

The analysis is implemented through "get_zone_revenue_comparison()" in "metrics/metrics.py".

The "zone_revenue_comparison.png" chart presents the top 10 pickup zones ranked by additional revenue.

7. Testing and Data Validation

The platform includes automated tests and a dedicated data validation pipeline.

Seven validation rules are applied:

1. MISSING_PICKUP_TIME
2. MISSING_DROPOFF_TIME
3. INVALID_TRIP_TIME
4. INVALID_PASSENGER_COUNT
5. INVALID_TRIP_DISTANCE
6. INVALID_FARE_AMOUNT
7. INVALID_TOTAL_AMOUNT

Actual Data Validation Results

The latest supplied validation output confirms:

Dataset| Records| Percentage
Fact Trips| 48,722,600| 100.00%
Clean Trips| 35,083,364| 72.01%
Quarantine Trips| 13,639,236| 27.99%

All 12 months, January–December 2025, are represented in the monthly validation log.

Validation Execution Status

The validation process successfully reported:

- Validation rules applied.
- Validation results committed successfully.
- Clean and quarantine tables populated.
- Monthly validation logs generated.
- Per-rule rejection and revenue summaries generated.

The reconciliation check confirmed:

"fact_trips = clean_trips + quarantine_trips"

The reported difference was zero.

8. Technology Stack

Technology| Usage
Python 3.13| Data processing and application development
Pandas| Data manipulation
DuckDB| Analytical database
PyArrow| Parquet processing
Streamlit| Interactive dashboard
Matplotlib| Visualization
Pytest| Automated testing
Git/GitHub| Version control and collaboration

9. Project Deliverables

The FleetSense Version 1.0 project includes:

- Data ingestion pipeline.
- Data validation pipeline.
- DuckDB analytical warehouse.
- Clean and quarantine datasets.
- Monthly validation logs.
- Rule-level rejection and revenue summaries.
- Operational analytics and metric functions.
- Streamlit dashboard.
- CR-1 revenue analysis.
- Analytical charts.
- Automated tests.
- Project documentation and operations runbook.

10. Known Considerations

- Dashboard analysis depends on the availability of the required warehouse and summary tables.
- Quarantined records are kept separate from clean records.
- Rule-level rejection counts may overlap when a trip fails multiple validation rules.
- CR-1 excludes MTA tax and tips from its revenue calculation.
- Raw datasets, DuckDB database files, and temporary warehouse files should not be committed to Git.
- Future data updates require the ingestion, validation, and dashboard summary workflows to be executed again.

11. Final Release Status

FleetSense Version 1.0 brings together data engineering, data validation, operational analytics, revenue reporting, and dashboard visualization in a single platform.

The data validation execution completed successfully, with all 12 months represented in the validation logs and the reported record reconciliation difference equal to zero.

The platform and its documentation are prepared for final project review and live presentation.

Final Status: Ready for Final Review.