# FleetSense – Taxi Operations Analytics Platform

## Live Dashboard

🚕 Explore FleetSense:
[Open FleetSense Dashboard](https://fleetsense-taxi-dashboard.streamlit.app/)

FleetSense is a taxi operations analytics project focused on analyzing NYC Yellow Taxi trip data for 2025. It identifies demand patterns, revenue trends, zone performance, and data quality issues to support better taxi operations and business decisions.

## Tech Stack

- Python 3.13
- Pandas
- DuckDB
- PyArrow
- Streamlit
- Matplotlib
- Pytest

## Project Structure

```text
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
```

## Prerequisites

- Python 3.13 or higher
- Git
- VS Code (recommended)

## Getting Started

### 1. Clone the repository

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd FleetSense
```

To work on the active development branch:

```bash
git checkout development
git pull origin development
```

### 2. Create a virtual environment

**Windows (PowerShell):**

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
```

**macOS / Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

### Rebuild everything with one command

From the project root:

```bash
python -m pipeline.run_pipeline            # incremental: loads only new data
python -m pipeline.run_pipeline --fresh    # delete the warehouse, rebuild from raw data
```

(`make pipeline` and `make rebuild` run the same commands where `make` is installed.)

The command runs, in order: download (with integrity checks) → ingest →
validate → SQL models (`dim_calendar`, `hourly_demand`) → dashboard summaries →
deployment database. Each step's duration is printed and stored in the
`pipeline_run_log` table; the run stops at the first failing step.

To add a new month, run it with that month, for example
`python -m pipeline.run_pipeline --start 2026-01 --months 1`.
Months already loaded are skipped, so a second run adds no rows.

Measured on 13 Dec 2026 (4-core laptop, 12 GB RAM, 5400 rpm hard disk), full
`--fresh` rebuild of 12 months / 48.7M trips: **14.6 minutes**
(ingest 417 s, validate 399 s, models 20 s, summaries 32 s, download check 9 s).

Steps 4–7 below describe what the command does, if you need to run one step on its own.

### 4. Prepare the dataset

Run `python -m pipeline.download` to download the NYC Yellow Taxi 2025 monthly
Parquet files and the zone lookup. Each file's size, Parquet row count and
SHA-256 checksum are verified and recorded in `data/raw/manifest.json`.
Files placed by hand are verified and kept instead of being downloaded again.

Place the files in:

```text
data/raw/yellow_taxi/
```

Place the taxi zone lookup CSV file in:

```text
data/reference/taxi_zone_lookup.csv
```

Make sure the required folders and files are present before starting ingestion.

### 5. Run data ingestion

From the project root, run:

```bash
python pipeline/ingest.py
```

This step loads the source taxi trip data into the DuckDB warehouse and records ingestion information.

### 6. Run data validation

After ingestion completes, run:

```bash
python pipeline/validate.py
```

The validation process applies data quality rules and separates records into:

- `clean_trips` – Records that pass all validation rules.
- `quarantine_trips` – Records that fail one or more validation rules.

It also generates:

- Monthly validation logs.
- Rule-level rejection counts.
- Rejection percentages.
- Excluded revenue and revenue impact percentages.

### 7. Build dashboard summary tables

After validation completes, run:

```bash
python -m pipeline.build_dashboard_summary
```

This creates pre-aggregated DuckDB summary tables used by the dashboard to improve query performance.

Run this script again whenever the underlying data is re-ingested or the summary logic changes.

### 8. Run automated tests

```bash
python -m pytest tests/ -v
```

### 9. Generate analytical charts (optional)

```bash
make charts
```

This generates charts for demand seasonality, zone comparisons, anomalies, and revenue analysis.

### 10. Run the Streamlit dashboard

```bash
python -m streamlit run dashboard/app.py
```

The dashboard will be available at:

```text
http://localhost:8501
```

## Dashboard Features

The FleetSense dashboard includes the following pages:

| Page | Description |
|---|---|
| App | Main dashboard with overall KPIs, zone demand ranking, hourly demand profile, and CR-1 revenue impact. |
| Executive Overview | Overall trip performance, revenue KPIs, and daily demand trends. |
| Demand Analysis | Hourly, daily, and monthly demand patterns with Day and Night shift comparisons. |
| Zone Analysis | Pickup and drop-off zone rankings and borough-level demand comparisons. |
| Revenue Analysis | Revenue breakdown, monthly trends, borough comparisons, and top revenue-generating zones. |
| Data Quality | Validation summary, monthly validation trends, rule performance, quarantined records, and ingestion monitoring. |

## Business Rules and Metrics

### Day and Night Shifts

FleetSense separates taxi demand into two shifts:

- **Day:** 06:00–21:59
- **Night:** 22:00–05:59

Demand analysis preserves this distinction instead of combining both shifts into a single total.

### CR-1: Revenue Impact of Tolls and Surcharges

The CR-1 revenue calculation includes:

- Base fare
- Tolls
- Extra charges
- Improvement surcharge
- Congestion surcharge
- Airport fee
- CBD congestion fee

MTA tax and tips are excluded from this calculation. Tips are reported separately.

## Data Management

- `data/raw/` – Original downloaded taxi trip datasets.
- `data/reference/` – Reference data such as the taxi zone lookup CSV.
- `data/warehouse/` – DuckDB database and temporary processing files.
- `docs/charts/` – Generated analytical charts.

**Important:** Raw datasets, DuckDB database files, and temporary warehouse files should not be committed to Git.

## Available Scripts

| Script | Description |
|---|---|
| `pipeline/ingest.py` | Loads source taxi trip data into the warehouse. |
| `pipeline/validate.py` | Validates trips and creates clean, quarantine, and validation summary tables. |
| `pipeline/build_dashboard_summary.py` | Builds pre-aggregated dashboard summary tables. |
| `pipeline/build_deployment_db.py` | Builds the compact database for the deployed dashboard. |
| `pipeline/run_pipeline.py` | Runs every pipeline step in order (`make pipeline`). |
| `notebooks/generate_charts.py` | Generates analytical charts (exploration). |
| `metrics/metrics.py` | Contains reusable analytical metric functions. |
| `dashboard/app.py` | Runs the main Streamlit dashboard. |

## Git Workflow

We maintain two main branches:

- `main` – Stable and finalized code.
- `development` – Active development and integration.

Always work on the `development` branch for ongoing tasks.

```bash
git checkout development
git pull origin development
```

After completing your work:

```bash
git add .
git commit -m "Describe your changes"
git push origin development
```

Merge into `main` only after testing and review.

## Testing and CI

GitHub Actions automatically runs the test suite when code is pushed to or a pull request targets the `main` or `development` branches.

Run tests locally before pushing changes:

```bash
python -m pytest tests/ -v
```

## Team Development

All team members should:

- Work on the development branch.
- Write clean and reusable code.
- Add tests for new functionality.
- Keep documentation updated.
- Avoid committing raw datasets and generated warehouse files.
- Review changes before merging into main.