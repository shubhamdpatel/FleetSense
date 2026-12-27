FleetSense – Taxi Operations Analytics Platform

Operations Runbook

Project: FleetSense – Taxi Operations Analytics Platform
Client: Lanternfield Night Rides
Reporting Period: January–December 2025
Version: 1.0

---

Live Dashboard

🚕 Explore FleetSense:

"Open FleetSense Dashboard" (https://fleetsense-taxi-dashboard.streamlit.app/)

FleetSense is a taxi operations analytics project focused on analyzing NYC Yellow Taxi trip data for 2025. It identifies demand patterns, revenue trends, zone performance, and data quality issues to support better taxi operations and business decisions.

Tech Stack

- Python 3.11 or later (dependencies locked with uv)
- Pandas
- DuckDB
- PyArrow
- Streamlit
- Matplotlib
- Pytest

Project Structure

FleetSense/
├── pipeline/
│   ├── download.py
│   ├── ingest.py
│   ├── validate.py
│   ├── build_dashboard_summary.py
│   ├── build_deployment_db.py
│   └── run_pipeline.py
├── sql/
│   └── warehouse/
│       ├── facts.sql
│       ├── dimensions.sql
│       └── hourly_demand.sql
├── metrics/
│   └── metrics.py
├── features/
│   └── build_features.py
├── notebooks/
│   └── generate_charts.py
├── dashboard/
│   ├── app.py
│   └── pages/
│       ├── Executive_Overview.py
│       ├── Demand_Analysis.py
│       ├── Zone_Analysis.py
│       ├── Revenue_Analysis.py
│       └── Data_Quality.py
├── tests/
├── data/
│   ├── raw/
│   │   └── yellow_taxi/
│   ├── reference/
│   │   └── taxi_zone_lookup.csv
│   └── warehouse/
├── docs/
│   └── charts/
├── .github/
│   └── workflows/
│       └── ci.yml
├── Makefile
├── pyproject.toml
├── uv.lock
├── requirements.txt
├── README.md
└── .gitignore

Prerequisites

- Python 3.11 or later
- Git
- VS Code (recommended)

Getting Started

1. Clone the repository

git clone YOUR_GITHUB_REPOSITORY_URL
cd FleetSense

To work on the active development branch:

git checkout development
git pull origin development

2. Create a virtual environment

Windows (PowerShell):

python -m venv .venv
.venv\Scripts\Activate.ps1

macOS / Linux:

python3 -m venv .venv
source .venv/bin/activate

3. Install dependencies

python -m pip install uv
make install    # uv sync --locked
make help       # lists every command

On Windows, copy make.exe into .venv\Scripts\ first; see the README, step 3.

4. Prepare the dataset

Before running the pipeline, download the NYC Yellow Taxi 2025 monthly Parquet files.

Place the files in:

data/raw/yellow_taxi/

Place the taxi zone lookup CSV file in:

data/reference/taxi_zone_lookup.csv

Make sure the required folders and files are present before starting ingestion.

5. Run data ingestion

From the project root, run:

python pipeline/ingest.py

This step loads the source taxi trip data into the DuckDB warehouse and records ingestion information.

6. Run data validation

After ingestion completes, run:

python pipeline/validate.py

The validation process applies data quality rules and separates records into:

- "clean_trips" – Records that pass all validation rules.
- "quarantine_trips" – Records that fail one or more validation rules.

It also generates:

- Monthly validation logs.
- Rule-level rejection counts.
- Rejection percentages.
- Excluded revenue and revenue impact percentages.

7. Build dashboard summary tables

After validation completes, run:

python -m pipeline.build_dashboard_summary

This creates pre-aggregated DuckDB summary tables used by the dashboard to improve query performance.

Run this script again whenever the underlying data is re-ingested or the summary logic changes.

8. Run automated tests

make test

9. Generate analytical charts (optional)

make charts

This generates charts for demand seasonality, zone comparisons, anomalies, and revenue analysis.

10. Run the Streamlit dashboard

make run

The dashboard will be available at:

http://localhost:8501

Dashboard Features

The FleetSense dashboard includes the following pages:

Page| Description
App| Main dashboard with overall KPIs, zone demand ranking, hourly demand profile, and CR-1 revenue impact.
Executive Overview| Overall trip performance, revenue KPIs, and daily demand trends.
Demand Analysis| Hourly, daily, and monthly demand patterns with Day and Night shift comparisons.
Zone Analysis| Pickup and drop-off zone rankings and borough-level demand comparisons.
Revenue Analysis| Revenue breakdown, monthly trends, borough comparisons, and top revenue-generating zones.
Data Quality| Validation summary, monthly validation trends, rule performance, quarantined records, and ingestion monitoring.

Business Rules and Metrics

Day and Night Shifts

FleetSense separates taxi demand into two shifts:

- Day: 06:00–21:59
- Night: 22:00–05:59

Demand analysis preserves this distinction instead of combining both shifts into a single total.

CR-1: Revenue Impact of Tolls and Surcharges

The CR-1 revenue calculation includes:

- Base fare
- Tolls
- Extra charges
- Improvement surcharge
- Congestion surcharge
- Airport fee
- CBD congestion fee

MTA tax and tips are excluded from this calculation. Tips are reported separately.

Data Management

- "data/raw/" – Original downloaded taxi trip datasets.
- "data/reference/" – Reference data such as the taxi zone lookup CSV.
- "data/warehouse/" – DuckDB database and temporary processing files.
- "docs/charts/" – Generated analytical charts.

Important: Raw datasets, DuckDB database files, and temporary warehouse files should not be committed to Git.

Available Scripts

Script| Description
"pipeline/ingest.py"| Loads source taxi trip data into the warehouse.
"pipeline/validate.py"| Validates trips and creates clean, quarantine, and validation summary tables.
"pipeline/build_dashboard_summary.py"| Builds pre-aggregated dashboard summary tables.
"pipeline/build_deployment_db.py"| Builds the compact database for the deployed dashboard.
"pipeline/run_pipeline.py"| Runs every pipeline step in order ("make pipeline").
"notebooks/generate_charts.py"| Generates analytical charts (exploration).
"metrics/metrics.py"| Contains reusable analytical metric functions.
"dashboard/app.py"| Runs the main Streamlit dashboard.

Git Workflow

We maintain two main branches:

- "main" – Stable and finalized code.
- "development" – Active development and integration.

Always work on the "development" branch for ongoing tasks.

git checkout development
git pull origin development

After completing your work:

git add .
git commit -m "Describe your changes"
git push origin development

Merge into "main" only after testing and review.

Testing and CI

GitHub Actions automatically runs the test suite when code is pushed to or a pull request targets the "main" or "development" branches.

Run tests locally before pushing changes:

make test

Team Development

All team members should:

- Work on the development branch.
- Write clean and reusable code.
- Add tests for new functionality.
- Keep documentation updated.
- Avoid committing raw datasets and generated warehouse files.
- Review changes before merging into main.

---

## Week 3: Scheduled Pipeline Operations

### 1. Rebuild the pipeline from raw data

Install locked dependencies:

    uv sync --locked

Rebuild the warehouse and run all pipeline steps:

    uv run python -m pipeline.run_pipeline --fresh

If raw data is already downloaded:

    uv run python -m pipeline.run_pipeline --fresh --skip-download

The --fresh option rebuilds the warehouse. Use it only when a full rebuild is intended.

### 2. Add a new month of data

Run the incremental pipeline:

    uv run python -m pipeline.run_pipeline

Check the pipeline output and confirm successful ingestion, validation, and feature generation.

Do not use --fresh when adding a new month.

### 3. Roll back a release

1. Identify the last stable Git tag or release.
2. Review the changes introduced by the release being rolled back.
3. Restore the required code changes from the last stable version.
4. Run the checks:

       make lint
       make test

5. Open a pull request targeting development and request a review.
6. After approval, merge and deploy the restored version.

Do not delete raw data or the warehouse database during a code rollback.

### 4. Prefect scheduled pipeline

The scheduled flow is defined in:

    pipeline/scheduled_flow.py

Start the scheduled flow:

    uv run python -m pipeline.scheduled_flow

The configured schedule is the first day of every month at 01:30 UTC (07:00 IST).

Keep the Prefect serving process running for the schedule to remain active.

Check Prefect logs and the scheduled_flow_log table for execution status, row counts, and duration.