# 0002: Commit the compact dashboard database

- **Date:** 13 Dec 2026
- **Status:** Accepted (revisit when the prediction API is deployed)
- **Requirement:** Engineering rule "no raw data in the repository"; D-2.2 (deployed dashboard)

## Context

The engineering rules keep raw data, model binaries and secrets out of Git.
The deployed Streamlit dashboard, however, runs on Streamlit Community Cloud,
which serves the app straight from the repository and cannot run the
15-minute pipeline over 48.7M trips on each start.

## Decision

Commit exactly one generated file: `data/deployment/fleetsense_dashboard.duckdb`.

- It is built by `pipeline/build_deployment_db.py` at the end of `make pipeline`
  and holds the summary tables the dashboard reads: daily and hourly trip counts
  by date x shift x zone, `dim_zones`, and the ingestion and validation logs.
- The only trip-level rows are `quarantine_sample`: 100 rejected trips shown on
  the Data Quality page, with timestamps, amounts and reason codes but no
  locations and no personal fields. TLC data has no rider or driver identifiers,
  and nothing here is joined to outside data (NFR-08).
- `.gitignore` excludes every other `*.duckdb` file and the whole of
  `data/raw/`, `data/clean/` and `data/warehouse/`; only this file is
  re-included with a `!` rule.
- The file is rebuilt from raw data by the pipeline and is never edited by hand.

## Alternatives considered

- **Build the database when the app starts**: not possible on the free tier in the time and memory available.
- **Host the file elsewhere (object storage)**: adds a paid or credentialed service, which the PRD excludes.

## Consequences

- Each pipeline rebuild changes a binary file in Git (about 15 MB), so it should be committed only when the dashboard data is meant to change.
- If the file grows past what Git handles comfortably, revisit this decision.
