# 001 — Backend foundation and `/solve` contract

**Build step:** S2

## Context

There is no backend yet. Agreed with the user:

- `uv`, FastAPI, Pydantic, OR-Tools, pytest.
- The frontend calls the backend through a Vite proxy (`/api` → `localhost:8000`).
- There is no mock: the backend comes first, then the frontend (task 003).
- S2 has one generic vehicle type (a kombi with 8 seats, no wheelchair or stretcher places). The visitor only sets the count.
- Hospital hours and the other parameters are fixed constants in S2.

`uv` is **not installed** on the user's machine; the user installs it with `brew install uv`. If it is missing when you start, stop and ask the user to install it. Do not install it yourself or switch tools.

This brief defines the **`/solve` contract** that tasks 002 and 003 rely on. Do not change it without the architect's approval.

## Objective

A runnable FastAPI app in `backend/` with `GET /health` and `POST /solve`. In this task `/solve` validates the request and returns 501 (the solver comes in 002). The request validation tests pass. The page itself is unchanged.

## Scope

- **Project setup.**
  - `backend/pyproject.toml` via `uv init`. Use Python `>=3.12`.
  - Dependencies: `fastapi[standard]`, `pydantic`, `ortools`.
  - Dev dependency: `pytest`.
  - Commit `uv.lock`. Add a `.gitignore` for `.venv`, `__pycache__` and `.pytest_cache`.
- **Layout** (keep it flat):
  ```
  backend/app/main.py      FastAPI app, routes
  backend/app/models.py    Pydantic request/response models (contract below)
  backend/app/config.py    S2 constants (below)
  backend/tests/
  ```
- **Constants** in `config.py`. These are plain module constants. S3 moves some of them into the request.

  | Constant | Value |
  | --- | --- |
  | `MAX_PATIENTS` | 50 |
  | `MAX_VEHICLES` | 10 |
  | `VEHICLE_SEATS` | 8 |
  | `HOSPITAL_OPEN` | 07:00 |
  | `HOSPITAL_CLOSE` | 15:00 |
  | `VEHICLE_START` | 06:00 |
  | `VEHICLE_END` | 15:00 |
  | `BOARDING_MIN` | 5 |
  | `MAX_RIDE_MIN` | 90 |
  | `SOLVER_TIME_LIMIT_S` | 5 |
  | `DETOUR_FACTOR` | 1.3 |
  | `AVG_SPEED_KMH` | 60 |

  Store times as minutes since midnight, local time `Europe/Zagreb`.
- **Routes.**
  - `GET /health` returns `{"ok": true}`.
  - `POST /solve` validates the request and returns HTTP 501 for now.
  - No CORS: the dev server uses the Vite proxy, and production CORS is decided together with hosting.
- **Tests.** Request validation tests only:
  - a valid request,
  - more than 50 patients,
  - a vehicle count of 0 or 11,
  - duplicate patient ids,
  - an unknown mobility value,
  - coordinates outside the sanity box,
  - an empty patient list.
- **`CLAUDE.md`.**
  - Fill in the backend commands: `uv sync`, `uv run fastapi dev app/main.py` on port 8000, `uv run pytest`, all run from `backend/`.
  - Note in **Stack** that the Python package manager is `uv`.
  - Mention the `brew install uv` prerequisite.

## The `/solve` contract

Field names are snake_case. Times are integer **minutes since midnight**, local time. Distances are in metres.

### Request

```json
{
  "hospital": { "lat": 44.5435, "lon": 15.36214 },
  "vehicle_count": 2,
  "patients": [
    { "id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks", "day": 0 }
  ]
}
```

Validation (any failure returns 422, using FastAPI's default):

| Field | Rule |
| --- | --- |
| `vehicle_count` | integer, 1–`MAX_VEHICLES` |
| `patients` | 1–`MAX_PATIENTS` items; `id` values unique, positive integers |
| `mobility` | one of `walks`, `cane`, `wheelchair`, `stretcher` |
| `day` | integer ≥ 0, default 0; ignored in S2 |
| all `lat` / `lon` (hospital and patients) | inside the sanity box lat 43.5–45.8, lon 14.0–16.8 |

### Response (HTTP 200)

```json
{
  "travel_time_source": "straight_line",
  "routes": [
    {
      "vehicle": 1,
      "stops": [
        { "kind": "start",   "patient_id": null, "lat": 44.5435, "lon": 15.36214, "time": 400 },
        { "kind": "pickup",  "patient_id": 1,    "lat": 44.71,   "lon": 15.17,    "time": 430 },
        { "kind": "dropoff", "patient_id": 1,    "lat": 44.5435, "lon": 15.36214, "time": 470 },
        { "kind": "end",     "patient_id": null, "lat": 44.5435, "lon": 15.36214, "time": 470 }
      ]
    }
  ],
  "served": [
    { "patient_id": 1, "vehicle": 1, "pickup_time": 430, "arrival_time": 470 }
  ],
  "unserved": [
    { "patient_id": 2, "reason": "no_wheelchair_vehicle" }
  ]
}
```

- `travel_time_source` is `"straight_line"` in S2. S4 adds `"road"`.
- `routes` lists only vehicles that serve at least one patient. `vehicle` is a number from 1 to `vehicle_count`. Stops are in driving order.
  - A `dropoff` stop means arrival at the hospital.
  - There is one `dropoff` per patient, so several dropoffs can share a time and a location.
- `pickup_time` is the arrival at the patient's home. `arrival_time` is the arrival at the hospital, which is the appointment time in S2.
- `reason` takes one of these values:

  | Reason | Meaning |
  | --- | --- |
  | `no_wheelchair_vehicle` | no vehicle has a wheelchair place |
  | `no_stretcher_vehicle` | no vehicle has a stretcher place |
  | `not_reachable` | even a direct trip breaks the hours or the maximum ride time |
  | `no_capacity` | not enough vehicles or time in the day |
- **Invariant:** every request patient id appears **exactly once**, in either `served` or `unserved`.

### Errors

- 422: validation failed.
- 500 with `{"detail": "plan_verification_failed"}`: the solver produced a plan that failed independent verification (task 002).
- 500 with `{"detail": "no_solution"}`: the solver returned nothing.

## Non-goals / Later

- Solver, travel-time adapter and plan verification (task 002).
- Frontend changes (task 003).
- OpenRouteService (S4). Catalogue, capacities and time windows (S3).
- Production CORS and hosting. Linters.

## Constraints / Caveats

- **Rule 9:** the solve is bounded. The caps on patients and vehicles are enforced here, in the request models.
- **Rule 2:** the request carries no names or personal data. Do not add any.
- Tests never touch the network.
- Do not commit.
