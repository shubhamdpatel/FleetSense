# notebooks/

Exploration only. Nothing in the pipeline, the dashboard or the models may
import from this folder; anything they depend on lives in tested modules
under `pipeline/`, `metrics/` or `sql/`.

| File | Purpose |
|---|---|
| `generate_charts.py` | Phase 1 exploratory charts (seasonality, zones, anomalies, CR-1 revenue). Writes PNGs to `docs/charts/`. Run with `make charts`. |
