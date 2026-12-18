# Client requirements register (FR-2.08, AC-2.5)

Client requirements arrive with the weekly tasks, often from different people.
They are **cumulative**: a new one never replaces an earlier one, and the
v2.0.0 release must deliver all of them. Each needs its own target, evaluation,
automated test and model-card section (AC-2.5). Add new requirements at the
bottom of the table, and keep the status current.

## Requirements

| ID | Received | From | Requirement | Story | Status |
|---|---|---|---|---|---|
| R1 | 13 Dec 2026 | Revathi Callahan, Dispatch Manager, Lantern Roadside Assist | Rank the ten busiest zones for the next shift, return the ranking from the API, and measure how often the predicted top ten matched what really happened in the backtest | S12 | Feature columns ready (`shift_4h`) |
| R2 | Team Workspace, design document section 11 | MetroCab / Team Workspace | A rolling peak-hour ranking; the API returns the top 10 zones for any four-hour shift, checked against the actual top 10 in the backtest | S12 | Feature columns ready (`shift_4h`) |
| R3 | 16 Dec 2026 | Deepa Ravindranath, Head of Dispatch Operations, Harbourline Medical Transfers | Every zone forecast shows the clinic-hours total and the overnight total on their own, because dispatchers staff those blocks differently | S20 (new) | Feature columns ready (`block`, `block_date`) |

Change request CR-2 (four-hour shift forecasts with prediction intervals and
their coverage) is a PRD change request, tracked in story S14, and shares the
shift definition below.

## Shared time definitions

One hourly forecast feeds every requirement, so all of them use the same grid:

| Name | Hours | Used by |
|---|---|---|
| Four-hour shifts | Start at 00, 04, 08, 12, 16, 20 (`shift_4h`) | R1, R2, CR-2 |
| Clinic block | 08:00-19:59 (`block = 'clinic'`) | R3 |
| Overnight block | 20:00-07:59, dated by the day it starts (`block_date`) | R3 |

Each block is exactly three four-hour shifts, so the hourly values sum
consistently to shift totals, block totals and daily totals.

**Assumptions to confirm with the mentor:** the clinic and overnight hours,
the overnight date convention, and that "next shift" in R1 means the next
four-hour shift. They are constants in `features/build_features.py`
(`SHIFT_HOURS`, `CLINIC_START_HOUR`, `CLINIC_END_HOUR`).

## How each requirement will be met

### R1 and R2: top ten zones per shift
- **Target:** forecast trips per zone per four-hour shift; rank zones, top ten.
- **Evaluation:** in every backtest fold and shift, the overlap between the
  predicted and the actual top ten (precision@10), overall and per fold,
  compared with the ranking from the seasonal-naive baseline.
- **API:** an endpoint that returns the ten zones with rank, zone and forecast
  for a requested shift.
- **Tests:** ranking on a fixture returns the known ten in order; precision@10
  is 1.0 for a perfect forecast and 0.0 for a disjoint one; the API returns ten
  zones.
- **Open:** the "rolling peak-hour" ranking score and tie-breaking in R2
  (design document 11, awaiting mentor confirmation).

### R3: clinic and overnight totals
- **Target:** forecast trips per zone per `block_date` and `block`.
- **Evaluation:** backtest error (MAE, WAPE) reported separately for clinic and
  overnight, each against the seasonal-naive baseline; the weaker block is
  named in the model card.
- **API:** the seven-day zone forecast returns `clinic_total` and
  `overnight_total` for every day, alongside the hourly values.
- **Tests:** block totals equal the sum of their hourly forecasts; every hour
  belongs to exactly one block; 00:00-07:59 is dated by the previous day.
- **Board:** add story **S20** (owner: Shubham Patel for the API and
  evaluation report, Shravani Mamile for the block targets and model card),
  with the criteria and tests above.

## Notes for other stories

- **S11 (Priyanka):** the full `make rebuild` was 14.6 minutes before the
  features step; with it (about 40 seconds) the estimate is about 15.2
  minutes, over the 15-minute NFR-05 budget. Ingest (417 s) and validate
  (399 s) are where time can be saved.
- **S05 (Priyanka):** `clean_trips` contains a pickup dated 2007; a pickup
  date-range check belongs in the data-quality suite.
