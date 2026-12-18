# Changelog

All notable changes to FleetSense are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and versions follow
[Semantic Versioning](https://semver.org/).

## [Unreleased]

Phase 2 work towards v2.0.0.

### Added
- `pyproject.toml` (Python 3.11 or later) and `uv.lock` with exact pins for every package; development tools in a separate `dev` group.
- Makefile as the single entry point; `make` or `make help` lists every command.
- ruff linting, configured in `pyproject.toml`.
- CI checks that `uv.lock` and `requirements.txt` are in sync, installs from the lock on Python 3.11, then runs ruff and pytest.
- Secret scanning with gitleaks over the full Git history in CI.
- `.env.example`, `docs/decisions/` and this changelog.
- `make charts` to regenerate the exploration charts.
- Feature pipeline (`features/`, `make features`, pipeline step `features`): zone x hour table `zone_hour_features` with lag, rolling, calendar and public-holiday features, CR-2 four-hour shift and client clinic/overnight block columns, written to the warehouse and to Parquet (FR-2.01).
- Feature look-back registry (`FEATURE_SPECS`, `features_for_horizon`) so a seven-day forecast only uses features known at the forecast origin (NFR-03).
- `feature_build_log` table: rows in, rows out, trips and data version for every feature build (NFR-07).
- Unit tests for every feature function, including a leakage test.
- `holidays` package for US federal and New York State holidays.
- Decision records 0003 and 0004, feature dictionary, client requirements register.

### Changed
- `requirements.txt` is now exported from `uv.lock` (runtime packages only).
- `build_dashboard_summary.py` and `build_deployment_db.py` moved into `pipeline/`; `generate_charts.py` moved into `notebooks/`; charts moved to `docs/charts/`.

### Fixed
- Dashboard pages no longer hide unexpected errors while reading the database path from Streamlit secrets.
- Tests can import project modules however pytest is started.

## [1.0.0] - 2026-12-02

Phase 1 release: data foundation and operations dashboard.

### Added
- Download, ingestion and validation of 12 months of NYC TLC yellow taxi trips into DuckDB, with quarantined records and per-rule validation logs.
- Warehouse models: `fact_trips`, `dim_zones`, `dim_calendar`, `hourly_demand`.
- Day and Night shift metrics, seasonality, zone and anomaly analysis.
- CR-1: revenue with and without tolls and surcharges, by zone.
- Streamlit dashboard, deployed on Streamlit Community Cloud.
- One-command rebuild from raw data (`python -m pipeline.run_pipeline --fresh`).

[Unreleased]: https://github.com/shubhamdpatel/FleetSense/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/shubhamdpatel/FleetSense/releases/tag/v1.0.0
