# Decision records

One file per decision that could reasonably be questioned: a tool, a filter, a
metric or a model choice. Name new files `NNNN-short-title.md`, numbered in order,
with the date, status, context, decision, alternatives and consequences.

| No. | Decision | Status |
|---|---|---|
| [0001](0001-uv-for-dependency-locking.md) | Use uv to lock dependencies | Accepted |
| [0002](0002-committed-deployment-database.md) | Commit the compact dashboard database | Accepted |
| [0003](0003-feature-look-back-and-leakage.md) | Record each feature's look-back so no feature leaks into the forecast | Proposed |
| [0004](0004-feature-grid-zones-time-and-holidays.md) | Feature grid scope, local time, holidays and client time blocks | Proposed |

Phase 1 analytical decisions (seasonality, zones, anomalies, CR-1) are recorded
in [`../decision-log.md`](../decision-log.md).
