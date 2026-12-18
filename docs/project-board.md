# FleetSense Phase 2 – Project Board

Source for the GitHub Projects board **"FleetSense Phase 2"** (columns To do,
Doing, Done). Card 1 is a note card; every story is a GitHub issue created from
the **Story** template (`.github/ISSUE_TEMPLATE/story.yml`), assigned to its
owner and added to the board. Roles and ownership: [team-roles.md](team-roles.md).

Sprint 1: 7 to 20 Dec 2026. Sprint 2: 21 Dec 2026 to 7 Jan 2027.

---

## Card 1 – Team roles (Phase 2)

| Role (PRD Section 8) | Owner | Part owned | Shared responsibility |
|---|---|---|---|
| Data engineer | Priyanka (@goudoorpriyanka-dotcom) | Ingestion, warehouse models, data-quality checks | Reproducibility: one command rebuilds everything from raw data |
| Analyst | Shubham Patel (@shubhamdpatel) | Metric definitions, exploratory analysis, operations dashboard | Documentation: data dictionary, decision log, findings report |
| Machine-learning engineer | Shravani Mamile (@shravanimamile-ctrl) | Features, models, evaluation and backtesting | Experiment tracking and the model card |
| Platform engineer (shared, team of three) | Lead: Shubham Patel. Slices: Shravani (model loading, drift report), Priyanka (scheduled pipeline, run logs) | Pipelines, CI, API serving, monitoring | Delivery: Docker, hosting, scheduled runs, run logs |

Client requirement (FR-2.08), Lantern Roadside Assist: rank the ten busiest
zones for the next shift, return the ranking from the API, and measure how
often the predicted top ten matched what happened in the backtest.

---

## Stories

### S01 – Repository setup with locked dependencies and CI
- **Owner:** Shubham Patel · **Role:** Platform engineer · **Sprint:** 1 · **Column:** Done
- **Requirement:** PRD Section 7, NFR-06, NFR-08
- **Acceptance criteria:**
  - [x] `pyproject.toml` with Python 3.11 minimum; `uv.lock` committed; a fresh install matches it
  - [x] `make` or `make help` lists every command
  - [x] CI runs ruff, pytest and gitleaks secret scanning, and is green
- **Test:** CI run on PR #18 (lint-and-test on Python 3.11, secret-scan); `uv sync --locked --dry-run` reports no changes

### S02 – Role split and project board
- **Owner:** Shubham Patel (with all) · **Role:** Platform engineer · **Sprint:** 1 · **Column:** Doing
- **Requirement:** PRD Section 8
- **Acceptance criteria:**
  - [ ] Board has one named owner for each of the four roles (Card 1)
  - [ ] Each intern's owned part and shared responsibility are on the board
  - [ ] Every story has acceptance criteria and a test
- **Test:** Review: each story issue's form has Owner, Acceptance criteria and Test filled; `docs/team-roles.md` matches Card 1

### S03 – Phase 2 technical design document (M2.1)
- **Owner:** Shubham Patel · **Role:** Analyst · **Sprint:** 1
- **Requirement:** M2.1, D-2.3
- **Acceptance criteria:**
  - [ ] Defines targets (zone x hour, 7-day horizon), the feature list with the look-back of each feature, the split design, the baseline and the API contract
  - [ ] Defines the shift used for CR-2 and the client top-ten ranking
  - [ ] Approved by the mentor; decisions recorded in `docs/decisions/`
- **Test:** Mentor review; every feature in the list has a look-back of at least 168 hours or is calendar-only (checked again in S06)

### S04 – Complete zone-hour demand grid and holiday calendar
- **Owner:** Priyanka · **Role:** Data engineer · **Sprint:** 1
- **Requirement:** FR-2.01 (inputs), NFR-02
- **Acceptance criteria:**
  - [ ] Hourly demand table has a row for every zone and hour, with zero where no trips occurred
  - [ ] US federal and New York public holidays for 2025 to 2026 in `dim_calendar` as a flag
  - [ ] Built by SQL or tested Python inside `make pipeline`
- **Test:** `tests/test_demand_grid.py`: row count equals zones x hours; zero-fill; trip totals equal `clean_trips`; known holidays (1 Jan, 4 Jul, 25 Dec 2025) flagged

### S05 – Data-quality checks before any downstream step
- **Owner:** Priyanka · **Role:** Data engineer · **Sprint:** 1
- **Requirement:** NFR-02, D-2.4, PRD Section 7 (pandera)
- **Acceptance criteria:**
  - [ ] pandera schemas validate the hourly demand and feature inputs before features are built
  - [ ] Failing records are quarantined with a reason, never silently dropped
  - [ ] Data-quality report updated with checks run and records quarantined
- **Test:** `tests/test_quality_checks.py`: bad rows (negative counts, unknown zone, duplicate key) are quarantined with the right reason; the pipeline stops if a check fails

### S06 – Feature pipeline: lag, rolling and calendar features
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 1
- **Requirement:** FR-2.01, NFR-03, AC-2.2
- **Acceptance criteria:**
  - [ ] Lag (168 h, 336 h), rolling (window ending 168 h or more before target) and calendar features (hour, weekday, month, holiday) per zone and hour
  - [ ] Stored in a feature table; built by tested functions in a module, not a notebook
  - [ ] No feature uses data after the forecast time
- **Test:** `tests/test_features.py`: each lag and rolling feature equals a hand-computed value; a leakage test changes data after the forecast time and asserts the features do not change

### S07 – Time-based split and seasonal-naive baseline
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 1
- **Requirement:** FR-2.02, NFR-03, NFR-04
- **Acceptance criteria:**
  - [ ] Train and test split strictly by time, with no overlap
  - [ ] Seasonal-naive forecast (same hour last week) scored first, with MAE and WAPE
  - [ ] Baseline reported alongside every model
- **Test:** `tests/test_split.py`: every training timestamp is earlier than every test timestamp; `tests/test_baseline.py`: baseline on a known series equals the value from 168 hours before

### S08 – MLflow experiment tracking
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 1
- **Requirement:** FR-2.05, NFR-07
- **Acceptance criteria:**
  - [ ] Every run logs parameters, data version (`uv.lock` hash plus raw data manifest hash), metrics and the model artefact
  - [ ] Random seeds fixed and logged
  - [ ] MLflow runs locally with a file store; `mlruns/` not committed
- **Test:** `tests/test_tracking.py`: a tiny training run logs the expected parameters, metrics and artefact to a temporary MLflow store

### S09 – Two model families trained and compared (M2.3)
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 1
- **Requirement:** FR-2.03, M2.3
- **Acceptance criteria:**
  - [ ] LightGBM (gradient boosting) and one statsmodels time-series model trained on the same split
  - [ ] Sparse zones grouped, and the grouping recorded in `docs/decisions/`
  - [ ] Comparison table against the baseline, logged in MLflow
- **Test:** `tests/test_models.py`: each model fits and predicts the right shape on a small fixture; predictions are non-negative

### S10 – Rolling-origin backtest with error by segment
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 1
- **Requirement:** FR-2.04, NFR-04, AC-2.1
- **Acceptance criteria:**
  - [ ] At least three folds, each training only on data before its origin and forecasting the next 7 days
  - [ ] Error overall, by zone group and by hour band, for every model and the baseline
  - [ ] Segments where the model does not beat the baseline are named
- **Test:** `tests/test_backtest.py`: fold origins are in order, training never reaches past the origin, and the segment errors add up to the overall error

### S11 – One command rebuilds warehouse, features and results
- **Owner:** Priyanka · **Role:** Data engineer (shared: reproducibility) · **Sprint:** 2
- **Requirement:** NFR-01, NFR-05
- **Acceptance criteria:**
  - [ ] `make rebuild` runs download, warehouse, quality checks, features, backtest and results end to end on a clean machine
  - [ ] 12 months processed in under 15 minutes; timing recorded in the release notes
  - [ ] Each step logs row counts in and out
- **Test:** Run `make rebuild` from the release tag on a clean clone; `tests/test_pipeline.py` checks a second run adds no rows

### S12 – Client: top-ten busiest zones for the next shift
- **Owner:** Shubham Patel (metric, API) with Shravani Mamile (ranking, model card) · **Role:** Analyst · **Sprint:** 2
- **Requirement:** FR-2.08, AC-2.5
- **Acceptance criteria:**
  - [ ] The ten zones with the highest forecast demand for the next shift are ranked
  - [ ] Hit rate (overlap of predicted and actual top ten, out of 10) reported per fold and overall, against the seasonal-naive ranking
  - [ ] Ranking returned by the API; its own section in the model card and evaluation report
- **Test:** `tests/test_top_ten.py`: ranking on a fixture returns the known ten zones in order; hit rate is 1.0 for a perfect forecast and 0.0 for a disjoint one; API test returns ten zones

### S13 – Prediction API (FastAPI)
- **Owner:** Shubham Patel · **Role:** Platform engineer · **Sprint:** 2
- **Requirement:** FR-2.06, AC-2.3, NFR-05
- **Acceptance criteria:**
  - [ ] Returns the 7-day hourly forecast for a zone, with input validation (unknown zone gives 422)
  - [ ] `/version` returns model and data version; OpenAPI docs at `/docs`
  - [ ] p95 response time under 300 ms, recorded in the release notes
- **Test:** `tests/test_api.py` (FastAPI TestClient): valid zone returns 168 hourly values; invalid zone gives 422; `/version` matches the MLflow run; a timing test over 100 requests checks p95

### S14 – CR-2: four-hour shift forecasts with prediction intervals
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 2 (issued 21 Dec)
- **Requirement:** CR-2, AC-2.4
- **Acceptance criteria:**
  - [ ] Impact estimate written (what changes, effort, risk) before the work starts
  - [ ] Shift-level forecasts with a prediction interval, served by the API
  - [ ] Interval coverage (how often the actual value fell inside) reported in the backtest
- **Test:** `tests/test_shift_forecast.py`: six 4-hour shifts sum to the daily forecast; lower bound is at most the point forecast and the upper bound at least it; coverage on a fixture equals the hand-computed rate

### S15 – Model card and evaluation report
- **Owner:** Shravani Mamile · **Role:** Machine-learning engineer · **Sprint:** 2
- **Requirement:** FR-2.07, D-2.6, NFR-04
- **Acceptance criteria:**
  - [ ] Intended use, training data, metrics by segment, known weaknesses, when not to trust the forecast
  - [ ] Baseline comparison, backtest folds, client top-ten section, CR-2 coverage
  - [ ] Every number reproducible from the tagged commit
- **Test:** Review against the FR-2.07 checklist; numbers match the MLflow runs from `make rebuild`

### S16 – Dashboard forecast page and documentation
- **Owner:** Shubham Patel · **Role:** Analyst · **Sprint:** 2
- **Requirement:** D-2.2, NFR-09
- **Acceptance criteria:**
  - [ ] Dashboard page showing the zone forecast, the shift top ten and baseline comparison
  - [ ] Data dictionary updated for the feature and forecast tables; decision log current
  - [ ] Short guide for a first-time user
- **Test:** Streamlit AppTest: the forecast page loads with no exceptions and shows ten zones in the top-ten table

### S17 – Scheduled pipeline and run logs
- **Owner:** Priyanka · **Role:** Platform engineer (slice) · **Sprint:** 2
- **Requirement:** NFR-07, D-2.8, PRD Section 7 (Prefect)
- **Acceptance criteria:**
  - [ ] Prefect flow runs the pipeline on a schedule and adds a new month
  - [ ] Each run logs row counts in and out and its duration
  - [ ] Runbook covers rebuild from raw data, adding a new month and rolling back a release
- **Test:** `tests/test_flow.py`: the flow runs on a fixture month and writes a run-log row with matching counts

### S18 – Docker image, hosting and deployed API
- **Owner:** Shubham Patel · **Role:** Platform engineer · **Sprint:** 2
- **Requirement:** D-2.2, NFR-05
- **Acceptance criteria:**
  - [ ] Docker image builds from the lock and starts the API
  - [ ] API deployed on Render and the dashboard on Streamlit Community Cloud, with links in the README
  - [ ] Forecasts for three zones answer within the performance target
- **Test:** CI builds the Docker image; a smoke test calls `/version` and three zone forecasts on the deployed URL and checks p95

### S20 – Client: clinic and overnight totals per zone (Harbourline)
- **Owner:** Shubham Patel (API, evaluation report) with Shravani Mamile (block targets, model card) · **Role:** Analyst · **Sprint:** 2
- **Requirement:** FR-2.08, AC-2.5 (client requirement R3 in [client-requirements.md](client-requirements.md))
- **Acceptance criteria:**
  - [ ] Every zone forecast returns `clinic_total` (08:00-19:59) and `overnight_total` (20:00-07:59, dated by the day it starts) for each day
  - [ ] Backtest error reported separately for clinic and overnight, each against the seasonal-naive baseline
  - [ ] Its own section in the model card naming the weaker block
- **Test:** `tests/test_blocks.py`: block totals equal the sum of their hourly values; every hour is in exactly one block; 00:00-07:59 is dated by the previous day; API test returns both totals for seven days

### S19 – Release v2.0.0
- **Owner:** Shubham Patel (all contribute) · **Role:** Platform engineer · **Sprint:** 2
- **Requirement:** D-2.1 to D-2.9, M2.6
- **Acceptance criteria:**
  - [ ] `development` merged into `main`, tag `v2.0.0` with a green CI run
  - [ ] Release notes (CR-2 impact and outcome, known issues), CHANGELOG, test report with coverage, data-quality report
  - [ ] Each intern's contribution statement with links to their pull requests
- **Test:** CI green on the `v2.0.0` tag; a reviewer verifies the package from links in 15 minutes
