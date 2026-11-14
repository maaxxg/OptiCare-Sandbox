# 008 — In-model hourly hospital capacity in the solver

**Build step:** S4

## Context

Currently in `backend/app/solver.py`, hospital hourly capacity (`hours.slots_per_hour`) is not enforced inside the OR-Tools routing model. Instead, when `n > hours.slots_per_hour`, `solve()` runs an outer `while True:` loop that calls `_solve_once()` with `per_iter = min(0.15, max(0.05, limit / 10))` (150 ms per iteration), inspects which hours exceed `slots_per_hour`, and pushes excess patients' `min_dropoff_s` into later hours (or `forced_drop`).

When there are many patients exceeding hospital capacity (e.g. 20–50 patients with sufficient vehicle capacity), this fails in two ways:
1. With `per_iter = 0.15` s and scattered `min_dropoff_s` constraints, `PARALLEL_CHEAPEST_INSERTION` + `GUIDED_LOCAL_SEARCH` frequently times out with an all-dropped solution (`served = 0`, all patients in `unserved`). Because `by_hour` is then empty, `overflow_hours` is empty and `solve()` immediately returns `0` served patients as a valid plan.
2. Otherwise, pushing patients forward frees earlier slots for other patients, causing hours to keep overflowing until `deadline` (`SOLVER_TIME_LIMIT_S = 5` s) expires and `NoSolution` is raised (HTTP 500 `no_solution` in `main.py`).

## Objective

Enforce the hospital's hourly arrival capacity (`hours.slots_per_hour`) directly inside the OR-Tools `pywrapcp` model so `solver.solve()` runs in a single pass with the full `SOLVER_TIME_LIMIT_S` budget and fills available hospital slots instead of returning `served = 0` or `NoSolution`.

## Scope

### Backend (`backend/app/solver.py`)

- Remove the outer `while True:` overflow-pushing loop (`min_dropoff_s`, `forced_drop`, `per_iter`, `overflow_hours`) and solve in a single call to `_solve_once` (or directly in `solve()`) with the full `limit = config.SOLVER_TIME_LIMIT_S if time_limit_s is None else time_limit_s`.
- Add hourly capacity constraints inside the OR-Tools model for each hospital hour `h` in `range(open_h, close_h)`:
  - Let `h_start = h * 3600` and `h_end = (h + 1) * 3600 - 1` (with the final hour `h == close_h - 1` including `hours.close_s`, matching `verify.py`'s `min(s.time_s // 3600, close_h - 1)` bucketing).
  - For each eligible patient `i` whose dropoff node `d = manager.NodeToIndex(2 * i + 2)` can fall in hour `h` (i.e. `[p_earliest[i], p_latest[i]]` overlaps `[h_start, h_end]`):
    - Create a boolean indicator in `routing.solver()` representing that patient `i` is served (`routing.ActiveVar(d)`) **and** dropped off in hour `h` (`h_start <= time_dim.CumulVar(d) <= h_end`).
    - Add `solver.Add(solver.Sum(hour_indicators) <= hours.slots_per_hour)`.
  - Note: verify that `pywrapcp`'s `PARALLEL_CHEAPEST_INSERTION` + `GUIDED_LOCAL_SEARCH` inserts patients reliably with these constraints at `n = 50` within `SOLVER_TIME_LIMIT_S = 5` s (and does not stall propagation or drop everyone).
- Keep the existing `verify(patients, dur, plan, vehicle_types, hours)` check in `planner.run()` unchanged as the source of truth.

### Tests (`backend/tests/`)

- Add regression tests in `backend/tests/test_solve_validation.py` (or `test_planner.py`) covering hospital-capacity overflow with plenty of vehicle capacity:
  - e.g. `slots_per_hour = 2` (16 total slots) with `n = 30..50` eligible patients and 5 vans (40 seats): `solve` returns a valid plan (no 500 `no_solution`), serves patients up to hospital capacity (never `0` served), no hour exceeds `slots_per_hour`, and excess patients are in `unserved` with `no_capacity` / `no_slot`.
  - Verify `slots_per_hour = 1` with `n = 50` completes within `SOLVER_TIME_LIMIT_S` and passes `verify()`.

## Non-goals / Later

- Changing `verify.py` bucket definitions or `config.Hours` / `models.py` API schema.
- Replacing OR-Tools `pywrapcp` with another solver library.
- Changing how `patient_window`, `own_car`, or `pre-filter` work.

## Constraints / Caveats

- **Verification:** `verify.py` buckets dropoffs via `min(s.time_s // 3600, close_h - 1)`; the in-model hour ranges must match this boundary at `hours.close_s` so a dropoff at `close_h:00` is counted in `close_h - 1`.
- **Performance:** Test `n = 50` with `slots_per_hour = 1, 2, 4, 8` and mixed `patient_windows` / `own_car` to confirm `PARALLEL_CHEAPEST_INSERTION` finds a full-capacity first solution well within the 5 s limit.
- **No silent empty plans:** Never return `served = 0` when eligible patients and hospital slots are available.
- Do not commit.
