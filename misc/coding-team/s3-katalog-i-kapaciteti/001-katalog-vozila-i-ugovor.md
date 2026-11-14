# 001 — Vehicle catalogue and updated `/solve` contract

**Build step:** S3

## Context

S2 has one hardcoded vehicle type: a "kombi" with 8 seats, no wheelchair places, no stretcher places. The count (1–10) is the only thing the visitor sets. Wheelchair and stretcher patients are always prefiltered as unserved.

S3 introduces a **vehicle catalogue**: a small set of named vehicle types, each with seats, wheelchair places and stretcher places. The visitor picks vehicles from the catalogue instead of entering a plain count. The request carries the full vehicle list so the solver knows what each vehicle can do.

This task updates the **`/solve` contract**, the **Pydantic models**, the **config**, and the **pre-filter**. The solver and verifier are updated in task 002. The frontend is updated in task 003.

## Objective

`POST /solve` accepts a list of vehicles (each with a type drawn from the catalogue) instead of a plain `vehicle_count`. The pre-filter uses the new vehicle capabilities to decide wheelchair and stretcher eligibility. The request validation tests pass. The solver still works (it receives the per-vehicle capacities from this layer).

## Scope

### 1. Vehicle catalogue (`config.py`)

Define the catalogue as a list of vehicle-type descriptors. Each has:

| Field | Type | Meaning |
| --- | --- | --- |
| `key` | `str` | Machine name (e.g. `kombi`, `kombi_wc`, `sanitet`) |
| `label_hr` | `str` | Croatian display name |
| `seats` | `int` | Regular seats (for `walks` and `cane` patients) |
| `wheelchair` | `int` | Wheelchair places |
| `stretcher` | `int` | Stretcher places |

Initial catalogue (agreed with the vehicle types that make sense for a rural Croatian county hospital):

| `key` | `label_hr` | `seats` | `wheelchair` | `stretcher` |
| --- | --- | --- | --- | --- |
| `kombi` | Kombi (8 sjedala) | 8 | 0 | 0 |
| `kombi_wc` | Kombi s rampom (6+1) | 6 | 1 | 0 |
| `sanitet` | Sanitetsko vozilo | 1 | 0 | 1 |

Rules for occupancy (unchanged from the deferred list; now enforced):

- A `walks` or `cane` patient uses **one seat**.
- A `wheelchair` patient uses **one wheelchair place**. They do not consume a regular seat.
- A `stretcher` patient uses **one stretcher place**. They do not consume a regular seat.
- A vehicle's load at any point is: seats occupied ≤ `seats`, wheelchairs on board ≤ `wheelchair`, stretchers on board ≤ `stretcher`.

Keep `MAX_VEHICLES = 10` as the cap on total vehicles per request.

Export the catalogue as `VEHICLE_CATALOGUE: list[VehicleType]` (a simple dataclass or NamedTuple) and a lookup `VEHICLE_TYPE: dict[str, VehicleType]`.

### 2. Updated `/solve` contract

#### Request

Replace `vehicle_count` with `vehicles`:

```json
{
  "hospital": { "lat": 44.5435, "lon": 15.36214 },
  "vehicles": [
    { "type": "kombi" },
    { "type": "kombi_wc" },
    { "type": "sanitet" }
  ],
  "patients": [
    { "id": 1, "lat": 44.71, "lon": 15.17, "mobility": "walks", "day": 0 }
  ]
}
```

Validation (failures return 422):

| Field | Rule |
| --- | --- |
| `vehicles` | 1–`MAX_VEHICLES` items |
| `vehicles[].type` | must be a key in `VEHICLE_CATALOGUE` |
| everything else | unchanged from S2 |

#### Response

The response shape is unchanged. `routes[].vehicle` is still a 1-based index into the request `vehicles` list. `served[].vehicle` matches. Reason codes are unchanged.

#### Errors

Unchanged.

### 3. Models (`models.py`)

- Add `VehicleIn` with a `type` field validated against the catalogue keys.
- Replace `vehicle_count: int` with `vehicles: list[VehicleIn]` in `SolveRequest`, with `min_length=1, max_length=MAX_VEHICLES`.
- Remove the old `vehicle_count` field.

### 4. Pre-filter update (`planner.py`)

The pre-filter currently rejects all `wheelchair` and `stretcher` patients unconditionally. Change it:

- `wheelchair` → `no_wheelchair_vehicle` **only if** no vehicle in the request has `wheelchair >= 1`.
- `stretcher` → `no_stretcher_vehicle` **only if** no vehicle in the request has `stretcher >= 1`.
- `not_reachable` logic: unchanged.

After pre-filtering, pass the per-vehicle capacity information to the solver. The solver signature changes (see task 002), but in this task keep it compiling: pass `len(request.vehicles)` as `vehicle_count` and the catalogue seat count for each vehicle as a list. The solver in this task still uses only `seats`; wheelchair and stretcher routing are wired in task 002.

### 5. Tests

Update the existing tests that send `vehicle_count` to send `vehicles` instead. Add:

- A request with an unknown vehicle type → 422.
- A request with 11 vehicles → 422.
- A request with 0 vehicles → 422.
- A request with a `kombi_wc`: a wheelchair patient is **not** prefiltered. (The solver may or may not serve them yet; only check that the pre-filter lets them through.)
- A request with only `kombi` vehicles: a wheelchair patient is still prefiltered as `no_wheelchair_vehicle`.
- A request with a `sanitet`: a stretcher patient is not prefiltered.

### 6. `CLAUDE.md`

Document the vehicle catalogue (the three types and their capacities).

## Non-goals / Later

- Solver changes for wheelchair and stretcher routing, and the capacity dimension split (task 002).
- Verifier update for the new capacity model (task 002).
- Hospital appointments-per-hour capacity (task 002).
- Frontend vehicle picker (task 003).

## Constraints / Caveats

- **Rule 3:** no patient disappears. The pre-filter change must still cover every mobility value.
- **Rule 5:** wheelchair and stretcher patients may only ride in a vehicle with the right place type. If no such vehicle is in the request, they are still prefiltered.
- **Rule 9:** `MAX_VEHICLES = 10` still caps the request.
- The existing S2 tests must be migrated, not deleted. Their logic stays the same, only the request payload changes.
- Do not commit.
