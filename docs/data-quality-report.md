FleetSense – Data Quality Report

Project: FleetSense – Taxi Operations Analytics Platform
Client: Lanternfield Night Rides
Reporting Period: January 1 – December 31, 2025
Validation Run: December 5, 2026 – 13:40:28
Database Path: "data/warehouse/fleetsense.duckdb"
Report Status: Completed

---

1. Executive Summary

This report presents the data quality assessment of the FleetSense 2025 NYC Yellow Taxi dataset. The assessment evaluates data completeness, validity, consistency, and reliability before using the data for operational analytics and dashboard reporting.

The validation process successfully processed all 12 months of 2025 data and classified records into clean and quarantined datasets using seven validation rules.

A total of 48,722,600 records were assessed. Of these, 35,083,364 records (72.01%) passed validation, while 13,639,236 records (27.99%) were quarantined.

The validation results were successfully committed to the database, and monthly validation logs and rule-level rejection and revenue summaries were generated.

2. Database and Project Configuration

The validation script uses the following database configuration:

from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent

DB_PATH = (
    PROJECT_ROOT
    / "data"
    / "warehouse"
    / "fleetsense.duckdb"
)

Database file: "fleetsense.duckdb"
Database directory: "data/warehouse/"

The project root is determined dynamically using the location of the validation script.

3. Overall Data Quality Results

Dataset| Total Records| Percentage
Fact Trips| 48,722,600| 100.00%
Clean Trips| 35,083,364| 72.01%
Quarantine Trips| 13,639,236| 27.99%

Key observations:

- 72.01% of records passed the validation checks.
- 27.99% of records were quarantined.
- Clean and quarantined records together account for the complete fact table.
- Invalid records were separated to prevent them from affecting downstream analytics.

4. Monthly Validation Summary

All 12 monthly datasets, from January to December 2025, were represented in the validation log.

Month| Rows In| Clean Records| Quarantined Records
January| 3,475,226| 2,816,161| 659,065
February| 3,577,543| 2,657,400| 920,143
March| 4,145,257| 3,080,161| 1,065,096
April| 3,970,553| 3,058,872| 911,681
May| 4,591,845| 3,192,863| 1,398,982
June| 4,322,959| 2,911,754| 1,411,205
July| 3,898,962| 2,674,659| 1,224,303
August| 3,574,091| 2,512,063| 1,062,028
September| 4,251,015| 2,989,997| 1,261,018
October| 4,428,699| 3,240,370| 1,188,329
November| 4,181,444| 3,001,817| 1,179,627
December| 4,305,006| 2,947,247| 1,357,759
Total| 48,722,600| 35,083,364| 13,639,236

Monthly findings:

- All 12 months were represented in the validation log.
- Monthly input, clean, and quarantined counts reconcile to the overall totals.
- Monthly counts match the corresponding source-file counts in "fact_trips".

5. Technical Validation Methodology

The validation process is implemented in "pipeline/validate.py" using Python and DuckDB.

The process follows these stages:

1. Database Connection: Connects to the configured DuckDB database.
2. Validation Table Creation: Creates the clean, quarantine, monthly validation log, and rule summary tables if they do not already exist.
3. Rule Application: Evaluates each trip against seven data quality rules.
4. Reason Code Generation: Uses "CONCAT_WS" and "NULLIF" to identify and combine validation failure reasons.
5. Record Classification: Separates valid records from invalid records using the generated reason codes.
6. Monthly Logging: Groups validation results by month using the source file name.
7. Rule-Level Reporting: Calculates rejected records, rejection percentages, excluded revenue, and revenue impact percentages for each rule.
8. Transaction Management: Commits the validation results when successful and rolls back changes if an error occurs.

Database Tables Used

Table| Purpose
"fact_trips"| Source trip records
"clean_trips"| Records that pass all validation rules
"quarantine_trips"| Records that fail one or more validation rules
"validation_log"| Monthly validation summary
"validation_rule_summary"| Rule-wise rejection and revenue impact summary

6. Data Validation Rules

Seven validation rules were applied to identify records that did not meet the project's data quality requirements.

No.| Validation Rule| Validation Condition
1| MISSING_PICKUP_TIME| Pickup datetime is NULL
2| MISSING_DROPOFF_TIME| Drop-off datetime is NULL
3| INVALID_TRIP_TIME| Drop-off datetime is less than or equal to pickup datetime
4| INVALID_PASSENGER_COUNT| Passenger count is NULL or less than or equal to zero
5| INVALID_TRIP_DISTANCE| Trip distance is NULL or less than or equal to zero
6| INVALID_FARE_AMOUNT| Fare amount is NULL or negative
7| INVALID_TOTAL_AMOUNT| Total amount is NULL or negative

Rule-Level Rejection Results

No.| Validation Rule| Rejected Records| % of Total Rows
1| MISSING_PICKUP_TIME| 0| 0.00%
2| MISSING_DROPOFF_TIME| 0| 0.00%
3| INVALID_TRIP_TIME| 546,304| 1.12%
4| INVALID_PASSENGER_COUNT| 11,871,956| 24.37%
5| INVALID_TRIP_DISTANCE| 1,402,956| 2.88%
6| INVALID_FARE_AMOUNT| 2,848,620| 5.85%
7| INVALID_TOTAL_AMOUNT| 973,721| 2.00%

Key findings:

- No records were rejected under the missing pickup time or missing drop-off time rules.
- Invalid passenger count was the largest rejection category.
- Invalid fare amount affected 2,848,620 records.
- Invalid trip distance affected 1,402,956 records.
- Invalid trip time affected 546,304 records.

Note: A single trip can fail multiple validation rules. Therefore, rule-level rejection counts overlap and must not be added together to calculate total quarantined records.

7. Revenue Impact Analysis

The validation process also generated a rule-level excluded revenue summary.

Validation Rule| Excluded Revenue| Revenue Impact
MISSING_PICKUP_TIME| $0.00| 0.00%
MISSING_DROPOFF_TIME| $0.00| 0.00%
INVALID_TRIP_TIME| $14,361,672.83| 1.08%
INVALID_PASSENGER_COUNT| $267,218,640.43| 20.00%
INVALID_TRIP_DISTANCE| $38,397,453.38| 2.87%
INVALID_FARE_AMOUNT| $8,076,486.38| 0.60%
INVALID_TOTAL_AMOUNT| $0.00| 0.00%

Revenue impact observations:

- Invalid passenger count represents the largest reported rule-level revenue impact.
- Invalid trip distance and invalid trip time also contribute to excluded revenue.
- "INVALID_TOTAL_AMOUNT" reports zero excluded revenue because the calculation includes only positive "total_amount" values.
- Rule-level revenue impacts can overlap and should not be summed as a unique total.

8. Data Reconciliation and Integrity Checks

A reconciliation check was performed to confirm that every fact trip was classified into either the clean or quarantine dataset.

Reconciliation Metric| Records
Total Fact Trips| 48,722,600
Clean Trips + Quarantine Trips| 48,722,600
Difference| 0

Reconciliation Status: PASS

Additional integrity checks:

- No "trip_hash" was found in both "clean_trips" and "quarantine_trips".
- No duplicate "trip_hash" values were found in "fact_trips".

These checks confirm that the reported clean and quarantined datasets account for the complete fact table without overlap.

9. Validation Execution Results

The validation script completed successfully.

Starting data validation...
Validation rules applied.
Validation results committed successfully.
Clean and quarantine tables populated.
Monthly validation logs generated.
Per-rule rejection and revenue summaries generated.

Data validation completed successfully.

Execution outcomes:

- Validation rules applied successfully.
- Validation results committed to the database.
- Clean and quarantine tables populated.
- Monthly validation logs generated.
- Per-rule rejection and revenue summaries generated.

10. Recommendations

Based on the validation findings, the following actions are recommended:

- Investigate the high number of invalid passenger count records.
- Review source data for invalid trip distance, fare, and total amount values.
- Retain quarantined records separately for further investigation.
- Continue maintaining monthly validation logs.
- Run validation checks whenever new data is ingested.
- Monitor rule-level rejection counts and revenue impact during future data refreshes.
- Preserve reconciliation checks to ensure clean and quarantined records account for the full fact dataset.

11. Conclusion

The FleetSense data validation process was completed successfully for the January–December 2025 dataset.

A total of 48,722,600 records were assessed. Of these, 35,083,364 records were classified as clean and 13,639,236 records were quarantined.

All 12 months were represented in the monthly validation log, and the reconciliation check confirmed that clean and quarantined records accounted for the complete fact table.

The validation process also generated rule-level rejection summaries, revenue impact summaries, and monthly validation logs.

The resulting clean dataset provides the validated record set for downstream FleetSense analytics and dashboard reporting, while quarantined records remain separated for further investigation.

Final Status: Data validation completed successfully.