# 002 — Solver, straight-line adapter, plan verification

**Build step:** S2

## Context

Task 001 created `backend/` with `config.py` constants, Pydantic models and `POST /solve` returning 501. The request/response contract is in `001-backend-temelj-i-ugovor.md` and must not change without the architect.

## Objective

`POST /solve` returns a real, verified plan:

- Every eligible patient is either routed or listed as unserved with a reason.
- A plan that fails verification is never returned as valid.

## Scope

1. **Travel-time adapter** (`app/travel.py`).
   - A small interface that S4 will reuse, e.g. `matrix(points) -> (durations_s, distances_m, source)`.
   - The only implementation now is straight-line:
     - distance = haversine × `DETOUR_FACTOR`;
     - duration = distance / `AVG_SPEED_KMH`;
     - `source = "straight_line"`.
   - The solver and the endpoint only talk to the interface.
2. **Pre-filter** (before the solver).
   - `wheelchair` → unserved with `no_wheelchair_vehicle`. `stretcher` → unserved with `no_stretcher_vehicle`. The S2 kombi has no such places (Rule 5).
   - `not_reachable`: a direct trip breaks the limits even with the vehicle alone. That is, either
     - the direct home → hospital ride exceeds `MAX_RIDE_MIN`, or
     - leaving the hospital at `VEHICLE_START` cannot reach the hospital again by `HOSPITAL_CLOSE`.
   - `walks` and `cane` each use one seat.
3. **Solver** (`app/solver.py`), OR-Tools routing, pickup and delivery.
   - **Nodes.**
     - Node 0 is the depot (the hospital).
     - For each eligible patient there are two nodes: a pickup at home and a dropoff, a separate node at the hospital's coordinates.
     - Because every dropoff is its own node, one vehicle can make several trips in the day.
   - **Pairs.** `AddPickupAndDelivery`, same vehicle, pickup before dropoff.
   - **Capacity dimension.** +1 at pickup, −1 at dropoff, capacity `VEHICLE_SEATS`.
   - **Time dimension** (seconds).
     - Transit = travel time + `BOARDING_MIN` at pickups. Dropoffs take 0.
     - Allow waiting (slack).
     - Vehicle start and end windows are [`VEHICLE_START`, `VEHICLE_END`].
     - Dropoff windows are [`HOSPITAL_OPEN`, `HOSPITAL_CLOSE`].
   - **Maximum ride time.** Ride time = arrival at hospital − (pickup arrival + boarding). Add the constraint `cumul(dropoff) − cumul(pickup) ≤ (MAX_RIDE_MIN + BOARDING_MIN) min`.
   - **Optional pairs.** Make each pair droppable with one disjunction covering both nodes. Use a penalty larger than any possible route cost, so the solver serves as many patients as it can. Dropped pairs become `no_capacity`.
   - **Cost.** Arc cost = distance in metres.
   - **Search.** `PATH_CHEAPEST_ARC` plus `GUIDED_LOCAL_SEARCH`, with a time limit of `SOLVER_TIME_LIMIT_S`. Make the limit overridable so tests run fast (about 1 s).
   - **Output.** Build the contract response. Round times to whole minutes only at output.
4. **Verifier** (`app/verify.py`). Pure and independent of OR-Tools. It works on the internal plan in seconds plus the travel matrix, and returns a list of violations. It checks:
   - every request patient id appears exactly once in served or unserved (Rule 3);
   - no `wheelchair` or `stretcher` patient is served (Rule 5);
   - seats on board ≤ `VEHICLE_SEATS` at every point along each route;
   - each pickup comes before its dropoff, on the same vehicle;
   - arrival ∈ [`HOSPITAL_OPEN`, `HOSPITAL_CLOSE`], and vehicle start and end lie in the vehicle window;
   - ride time ≤ `MAX_RIDE_MIN`;
   - time consistency: `time[next] ≥ time[prev] + service(prev) + travel(prev → next)`.
5. **Endpoint.**
   - `/solve`: pre-filter → adapter → solver → verifier → response.
   - Any violation returns 500 `plan_verification_failed`. Log the violations; never return the plan.
   - No solution returns 500 `no_solution`.
   - If no patient is eligible, skip the solver and return an empty `routes` list with everything in `unserved`.
6. **Tests** (high-ROI only, no network):
   - **Verifier:** hand-built invalid plans are each caught: over capacity, ride too long, arrival outside hours, wheelchair served, missing patient, duplicated patient, dropoff before pickup.
   - **Unserved guarantee:** a mixed scenario with all four mobilities and a far patient. Every id appears exactly once, and the reasons are correct.
   - **End-to-end:** a small solve passes the verifier, and the endpoint returns 200 in the contract shape.
   - **Verification failure:** monkeypatch the solver to return a bad plan; the endpoint returns 500 `plan_verification_failed`.
   - **Adapter:** haversine sanity check on one known distance.

## Non-goals / Later

- OpenRouteService and its fallback (S4). Keep only the interface ready.
- Wheelchair or stretcher places, the vehicle catalogue, appointments per hour, per-patient time windows and visit types (S3).
- Patient return trips home, and vehicle bases other than the hospital.
- Frontend (task 003).

## Constraints / Caveats

- **Rule 3:** no patient disappears silently. The invariant is enforced in code and checked by the verifier.
- **Rule 4:** the output is verified against seats, mobility, time windows and maximum ride time before it is returned. An invalid plan is never returned as valid.
- **Rule 5:** wheelchair and stretcher patients are never in the kombi.
- **Rule 6:** all times and distances come from the solution and the adapter. `travel_time_source` says it is an estimate.
- **Rule 8:** travel times go through the adapter only.
- **Rule 9:** a time limit on the solver. The caps are already enforced by the request models.
- `GUIDED_LOCAL_SEARCH` runs until the time limit, so each solve takes about 5 s. That is expected.
- Do not commit.
