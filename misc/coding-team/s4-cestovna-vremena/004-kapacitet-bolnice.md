# 004 — Hospital capacity set by the visitor

**Build step:** S4 (pulled in from the S3 gap by user decision, 2026-11-14)

## Context

`CLAUDE.md` says the visitor sets the hospital's opening hours and appointments per hour. Today these are constants in `config.py`: `HOSPITAL_OPEN = 7*60`, `HOSPITAL_CLOSE = 15*60`, `VEHICLE_START = 6*60`, `VEHICLE_END = 15*60`, `HOSPITAL_SLOTS_PER_HOUR = 8`. They are read directly in `planner.prefilter`, `solver.solve` (time windows, hour buckets, the `n <= slots` shortcut) and `verify.verify`.

## Objective

The visitor sets, for the whole hospital: opening hour, closing hour, and appointments per hour. The plan respects them, the verifier checks them, and changing any of them clears the result.

## Scope

### 1. Contract (`models.py`)

`hospital` gains three optional fields (defaults keep today's behaviour and existing tests):

```json
"hospital": { "lat": 44.5435, "lon": 15.36214, "open_hour": 7, "close_hour": 15, "slots_per_hour": 8 }
```

| Field | Rule | Default |
| --- | --- | --- |
| `open_hour` | int, 6–11 | 7 |
| `close_hour` | int, 13–20 | 15 |
| `slots_per_hour` | int, 1–20 | 8 |

The ranges guarantee both "prijepodne" (before 12:00) and "poslijepodne" (from 12:00) are non-empty; task 005 relies on this. Invalid values → 422.

### 2. Settings object (`config.py`, `planner.py`, `solver.py`, `verify.py`)

- Add a small frozen dataclass, e.g. `Hours(open_s, close_s, vehicle_start_s, vehicle_end_s, slots_per_hour)`, built once in `planner.run` from the request.
- Vehicle window derives from hospital hours: `vehicle_start = open_hour − 1 h`, `vehicle_end = close_hour`. (Today: 06:00–15:00.)
- Pass `Hours` to `prefilter`, `solver.solve` and `verify` instead of reading the constants. Remove `HOSPITAL_OPEN`, `HOSPITAL_CLOSE`, `VEHICLE_START`, `VEHICLE_END`, `HOSPITAL_SLOTS_PER_HOUR` from `config.py` or keep them only as the defaults used by the model.
- Hour buckets in the solver loop and the verifier use `open_hour…close_hour − 1`.

### 3. Frontend

- New section **Bolnica** at the top of the side panel, above **Vozila**:
  - "Radno vrijeme": two selects, "od" (6:00–11:00) and "do" (13:00–20:00), in whole hours.
  - "Termina po satu": stepper 1–20, same look as the vehicle steppers.
- Store the values next to the fleet in `plan.svelte.ts`; send them in the request; any change calls `clearPlan()`. Disable the controls while `plan.status === 'loading'`, like the vehicle steppers.
- Defaults 7:00, 15:00, 8.

### 4. Tests

- Validation: `open_hour` 5 and 12, `close_hour` 12 and 21, `slots_per_hour` 0 and 21 → 422.
- `close_hour = 13`: no dropoff after 13:00 in the response; verifier flags an arrival at 13:30 as a violation.
- `slots_per_hour = 2` through the request (no monkeypatching): no hour has more than 2 arrivals.
- Existing tests that monkeypatch the constants are migrated to request fields.

### 5. `CLAUDE.md`

Record the ranges and the derived vehicle window under "Hospital".

## Non-goals / Later

- Per-department capacity or hours.
- Breaks, different hours per weekday, multi-day.
- Visit durations (task 005).

## Constraints / Caveats

- **Rule 4:** the verifier checks arrivals against the request's hours and slots, not the old constants.
- **Rule 3:** patients who no longer fit because of shorter hours are `not_reachable` (pre-filter) or `no_capacity` (solver), never dropped.
- **Rule 9:** `slots_per_hour = 1` with 50 patients makes the slot loop run many times; it must still stop within the solver time limit (the loop already has a deadline; check it holds).
- **Language:** new labels are Croatian and checked by @croatian-copy.
- Do not commit.
