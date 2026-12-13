# FleetSense – Team Roles and Responsibilities (Phase 2)

**Phase:** 2, Forecasting Models and Prediction Service (7 Dec 2026 to 7 Jan 2027, release v2.0.0)
**Agreed:** 13 Dec 2026
**Board:** GitHub Projects, "FleetSense Phase 2" (columns To do, Doing, Done)

Roles rotate in Phase 2, so every intern works on data, modelling and platform
tasks across the internship (PRD Section 3). In a team of three the platform
engineer's work is shared (PRD Section 8): Shubham leads it, and each intern
owns one platform slice.

## 1. Role split

| Intern | GitHub | Role | Part owned | Shared responsibility |
|---|---|---|---|---|
| Shubham Patel | @shubhamdpatel | Analyst + Platform engineer (lead) | Metric definitions, exploratory analysis, operations dashboard; CI, API serving, Docker and hosting | Documentation: data dictionary, decision log, findings report. Delivery: Docker, hosting, release |
| Shravani Mamile | @shravanimamile-ctrl | Machine-learning engineer | Features, models, evaluation and backtesting | Experiment tracking (MLflow) and the model card |
| Priyanka | @goudoorpriyanka-dotcom | Data engineer | Ingestion, warehouse models, data-quality checks | Reproducibility: one command rebuilds warehouse, features and results from raw data |

### Platform slices (shared)

| Slice | Owner |
|---|---|
| CI, secret scanning, FastAPI service, Docker, hosting, p95 timing | Shubham Patel |
| Model artefact loading for the API, drift report (Evidently) | Shravani Mamile |
| Scheduled pipeline (Prefect), run logs with row counts | Priyanka |

## 2. Client-specific requirement (FR-2.08)

**Client:** Revathi Callahan, Dispatch Manager, Lantern Roadside Assist.

> My dispatchers do not need every zone number, they need to know which ten
> zones will be busiest in the next shift. Please build the ranking, return it
> from the API, and measure how often our top-ten list matched what really
> happened in the backtest.

| Part | Owner |
|---|---|
| Top-ten metric definition and evaluation report section | Shubham Patel |
| Ranking from the shift forecasts, backtest hit rate, model card section | Shravani Mamile |
| API endpoint returning the ranking | Shubham Patel |

## 3. Ways of working

- Daily asynchronous stand-up in the team chat by 11:00: yesterday, today, blockers.
- Two sprints: Sprint 1 (7 to 20 Dec 2026) and Sprint 2 (21 Dec 2026 to 7 Jan 2027).
- Every story is a GitHub issue created from the **Story** template, so it has an owner, acceptance criteria and a test; the owner is also the assignee.
- Work happens on `feature/*` branches, merged into `development` by pull request with passing CI and one teammate's review. `development` is merged into `main` for the release.
- A 15-minute retrospective every two weeks; notes go in `docs/retros/`.

## 4. Phase 1 roles (for reference)

| Intern | Phase 1 role |
|---|---|
| Shubham Patel | Data engineer and platform owner |
| Shravani Mamile | Analyst |
| Priyanka | Machine-learning engineer |
