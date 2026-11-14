# 002 — Solver and verifier for mixed vehicle types and hospital capacity

**Build step:** S3

## Context

Task 001 updated the `/solve` contract: `vehicles` replaces `vehicle_count`, each vehicle has a `type` from the catalogue (`kombi`, `kombi_wc`, `sanitet`). The pre-filter now lets wheelchair and stretcher patients through when the fleet includes a capable vehicle. But the solver and verifier still use a single `seats` capacity per vehicle.

This task makes the solver route wheelchair and stretcher patients into the right vehicle types, splits the OR-Tools capacity dimension into three (seats, wheelchair, stretcher), and adds hospital appointments-per-hour capacity (the deferred item from S2).

## Objective

`POST /solve` returns verified plans where:

- Wheelchair patients ride only in vehicles with wheelchair places.
- Stretcher patients ride only in vehicles with stretcher places.
- No vehicle exceeds its seat, wheelchair or stretcher capacity at any point.
- The hospital receives at most N patients per hour (configurable constant), with unserved overflow reported as `no_capacity`.

## Scope

### 1. Config additions (`config.py`)

| Constant | Value | Meaning |
| --- | --- | --- |
| `HOSPITAL_SLOTS_PER_HOUR` | 8 | Maximum patient arrivals per clock hour |

An "hour" is a contiguous 60-minute window aligned to the hour (07:00–08:00, 08:00–09:00, …, 14:00–15:00). There are 8 such windows in the 07:00–15:00 day; with 8 slots each, the theoretical daily cap is 64 patients. This is well above `MAX_PATIENTS = 50` but may still bind when patients cluster into a few hours.

### 2. Solver (`solver.py`)

Change the function signature to accept per-vehicle capacity triples:

```python
def solve(
    patient_ids: list[int],
    patient_mobilities: list[str],   # NEW: "walks", "cane", "wheelchair", "stretcher"
    loc: list[int],
    durations_s: list[list[int]],
    distances_m: list[list[int]],
    vehicle_caps: list[tuple[int, int, int]],  # NEW: (seats, wheelchair, stretcher) per vehicle
    hospital_slots_per_hour: int,               # NEW
    time_limit_s: float | None = None,
) -> Plan:
```

#### Capacity dimensions

Replace the single `seats` dimension with three:

| Dimension | Demand at pickup | Demand at dropoff | Vehicle capacity |
| --- | --- | --- | --- |
| `seats` | +1 for `walks`/`cane`, else 0 | −1 for `walks`/`cane`, else 0 | `vehicle_caps[v].seats` |
| `wheelchair` | +1 for `wheelchair`, else 0 | −1 for `wheelchair`, else 0 | `vehicle_caps[v].wheelchair` |
| `stretcher` | +1 for `stretcher`, else 0 | −1 for `stretcher`, else 0 | `vehicle_caps[v].stretcher` |

Use `AddDimensionWithVehicleCapacity` for each, with `vehicle_caps[v]` providing the per-vehicle cap.

#### Mobility-vehicle compatibility

A wheelchair patient's pickup and dropoff must be on a vehicle where `wheelchair >= 1`. A stretcher patient's pickup and dropoff must be on a vehicle where `stretcher >= 1`.

Enforce this with `SetAllowedVehicles` on each patient pair's pickup node (and by extension the same-vehicle constraint carries to dropoff). The allowed vehicle set for a wheelchair patient is `{v | vehicle_caps[v].wheelchair >= 1}`, and similarly for stretcher.

If the allowed vehicle set is empty for a patient after pre-filtering, that is a bug (the pre-filter should have caught it). Log an error and treat the patient as `no_capacity`.

#### Hospital appointments per hour

Add a set of constraints so that at most `hospital_slots_per_hour` dropoffs land in each clock-hour window. One clean approach with OR-Tools:

For each hour window `[H, H+60min)`, count the dropoff nodes whose `time` cumul falls in that window. This can be modelled as:

- For each dropoff node `d`, create a binary variable `in_hour_h[d]` that is 1 when `H*60 <= cumul(d) < (H+1)*60`. Then `sum(in_hour_h[d] for all d) <= hospital_slots_per_hour`.

Alternatively, since the time dimension already tracks cumuls, use a resource/counter dimension per hour with a simpler boolean demand pattern. Choose whichever approach OR-Tools supports cleanly; the key constraint is that the solver model must correctly limit per-hour arrivals.

Patients dropped by the solver due to this constraint get `no_capacity` (same as other solver drops).

### 3. Planner (`planner.py`)

- Build `vehicle_caps` from the request `vehicles` and the catalogue.
- Pass `patient_mobilities` and `vehicle_caps` and `HOSPITAL_SLOTS_PER_HOUR` to the solver.
- No other planner logic changes.

### 4. Verifier (`verify.py`)

Add or update checks:

| Check | Description |
| --- | --- |
| Seats | At every point along a route, `walks`/`cane` on board ≤ vehicle's `seats`. |
| Wheelchair | At every point, `wheelchair` on board ≤ vehicle's `wheelchair`. |
| Stretcher | At every point, `stretcher` on board ≤ vehicle's `stretcher`. |
| Mobility match | A `wheelchair` patient is only on a vehicle with `wheelchair >= 1`. A `stretcher` patient is only on a vehicle with `stretcher >= 1`. |
| Hospital hourly capacity | In any clock-hour window, at most `HOSPITAL_SLOTS_PER_HOUR` patient dropoffs across all routes. |

The verifier receives the vehicle catalogue info. Update its signature:

```python
def verify(
    patients: list[PatientIn],
    durations_s: list[list[int]],
    plan: Plan,
    vehicle_types: list[VehicleType],          # NEW: indexed 0..n-1 matching routes' vehicle-1
    hospital_slots_per_hour: int,               # NEW
) -> list[str]:
```

Remove the old hardcoded check that `wheelchair`/`stretcher` must not be served (line 63–64 of the current `verify.py`). Replace it with the mobility-match check above.

### 5. Plan representation (`plan.py`)

No changes needed. The `Plan` dataclass is vehicle-type-agnostic.

### 6. Tests

- **Verifier:**
  - Wheelchair patient on a `kombi` (no wheelchair place) → violation.
  - Wheelchair patient on a `kombi_wc` → no violation (if all other checks pass).
  - Stretcher patient on a `sanitet` → no violation.
  - Seats overloaded on a `kombi_wc` (7 `walks` patients on board but only 6 seats) → violation.
  - Hospital hourly capacity exceeded → violation.
- **Planner / end-to-end:**
  - Fleet of `[kombi, kombi_wc]`, one wheelchair patient, one walking patient: both served, wheelchair on the `kombi_wc`.
  - Fleet of `[kombi, sanitet]`, one stretcher patient: served on the `sanitet`.
  - Fleet of `[kombi]` only, one wheelchair patient: still prefiltered as `no_wheelchair_vehicle` (the pre-filter runs before the solver).
  - Hospital slots test: 10+ patients all very close to the hospital with `HOSPITAL_SLOTS_PER_HOUR` patched to 2; verify that no hour has more than 2 arrivals in the response. Some patients may become `no_capacity`.
- Update all existing S2 tests to use the new `vehicles` payload.

## Non-goals / Later

- Per-patient appointment time windows or visit types (not in S3).
- Multiple hospitals, patient return trips, vehicle bases.
- Frontend changes (task 003).
- Road travel times (S4).

## Constraints / Caveats

- **Rule 3:** every patient appears exactly once in served or unserved.
- **Rule 4:** the verifier now checks three capacity dimensions plus mobility match plus hospital hourly capacity. A plan that violates any is never returned.
- **Rule 5:** wheelchair and stretcher patients ride only in appropriate vehicles.
- **Rule 9:** solver time limit unchanged. The extra dimensions may slow the solver slightly; if a test times out, increase `time_limit_s` in that test only.
- The `sanitet` has only 1 regular seat and 1 stretcher. A stretcher patient does **not** consume the regular seat, so the seat is free for a walking/cane companion if the vehicle picks up both. This is a realistic scenario (an attendant rides along).
- Do not commit.
