# 006 — Own transport and patient-drivers

**Build step:** S4 (pulled in by user decision, 2026-11-14; was "deferred" in `CLAUDE.md`)

## Context

After 004–005 the solver plans catalogue vehicles that start and end at the hospital, with per-patient arrival windows and hourly slots. `CLAUDE.md` lists "has a car, and if so whether they would take others and how many seats", and Rule 5: patients who are not independently mobile never ride with a patient-driver.

User decisions (2026-11-14):

- **Own transport, does not take others:** the patient comes alone. They still get an appointment (use a slot, respect their window), count as served, labelled "dolazi sam". No catalogue vehicle.
- **Own transport, takes others:** the patient becomes an extra vehicle that may carry **`walks` and `cane`** patients only.

## Objective

Own-car patients get an arrival time from the solver like everyone else. Patient-drivers pick up compatible neighbours on the way, which can free catalogue vehicles. The visitor sees these trips on the map and in the legend.

## Scope

### 1. Contract (`models.py`)

`PatientIn` gains:

| Field | Type | Default | Rule |
| --- | --- | --- | --- |
| `own_car` | `bool` | `false` | |
| `takes_others` | `bool` | `false` | only if `own_car`, and only if the patient's `mobility` is `walks` or `cane`; else 422 |
| `offered_seats` | `int` | `0` | 1–4 if `takes_others`, else must be 0; else 422 |

Response:

- `Route.driver_patient_id: int | None` (`None` for catalogue vehicles).
- For these routes the `start` stop's `lat`/`lon` is the driver's home (today `_to_response` always uses the hospital for non-pickup stops).
- Patient-driver routes use vehicle indexes after the catalogue ones: `len(request.vehicles) + k` (1-based, as today). `served[].vehicle` matches.
- Add `"no_slot"` to `UnservedReason` for own-car patients the solver drops (they need no vehicle, so `no_capacity`'s "add a vehicle" text would be wrong).

### 2. Pre-filter

Own-car patients skip the wheelchair/stretcher vehicle checks. `no_road`, `no_time_slot` and `not_reachable` apply as for everyone.

### 3. Solver

Model every eligible own-car patient as one extra vehicle (with or without passengers — one mechanism):

- Its start node is a new node at the driver's home; its end is the hospital. Use the `RoutingIndexManager(n_nodes, vehicle_count, starts, ends)` form.
- Capacity: `(offered_seats, 0, 0)`.
- The driver's own pickup/dropoff pair is allowed **only** on their own vehicle and is mandatory for that vehicle (if dropped, the driver is `no_slot`). The driver's demand is 0 in all capacity dimensions (they use the driver's seat).
- Passengers on a patient-driver vehicle: only `walks`/`cane` patients who are not themselves own-car patients. Enforce with the existing allowed-vehicle lists.
- **One trip only:** the driver goes to hospital and stays. Enforce `CumulVar(End(v)) == CumulVar(driver_dropoff)`: no pickup can happen after the driver's arrival (it would need travel time), while passengers dropped at the same moment are fine. Any equivalent constraint is acceptable.
- The driver's dropoff counts in the hourly slot loop like any other arrival; passengers too.
- Vehicles without passengers cost only the driver's own distance; the arc cost stays distance, as today.
- If the driver vehicle is unused (driver dropped), its route is not returned.

Size: up to 50 extra vehicles in the model. If solve quality drops visibly with many own-car patients within the 5 s limit, report it; do not raise the limit.

### 4. Verifier

- A route with `driver_patient_id` starts at that patient's home, its first pickup is the driver, and the driver's dropoff is its last patient stop (only same-time dropoffs may follow).
- Its passengers are `walks`/`cane` only and not own-car patients (**Rule 5**).
- Seat load ≤ `offered_seats` (driver excluded).
- Own-car patients are never on a catalogue vehicle; catalogue-vehicle checks unchanged.
- The stop-to-stop timing check uses the driver's home as the start location for these routes (today it assumes the hospital).

### 5. Frontend

- `Patient` gets `ownCar`, `takesOthers`, `offeredSeats`; sent in the request.
- `PatientCard.svelte`:
  - Checkbox "Ima vlastiti prijevoz".
  - If checked and mobility is `walks` or `cane`: checkbox "Može povesti druge pacijente"; if checked, a stepper "Slobodnih mjesta" 1–4 (default 2).
  - Changing mobility to wheelchair/stretcher clears `takesOthers` and `offeredSeats`. Any change calls `clearPlan()`.
- Map: patient-driver routes as dashed lines in their vehicle colour; self-arrival routes (no passengers) as thin dashed lines.
- Legend: "Pacijent N — vlastiti prijevoz" for these routes (use the patient's label, not an index).
- `texts.ts`: `REASON_TEXT.no_slot`, suggested "Nema slobodnog termina u bolnici u odabranom dijelu dana."
- Road geometry (task 003) applies to these routes too; their first waypoint is the driver's home.

### 6. Tests

- Validation: `takes_others` without `own_car`; `takes_others` with `mobility = wheelchair`; `offered_seats = 5`; `offered_seats = 2` without `takes_others` → 422.
- Own car, no passengers: served, on a route with `driver_patient_id` equal to their id, no catalogue vehicle used for them.
- Patient-driver with 2 seats and three `walks` neighbours nearby, fleet of one `kombi` far away: at least one neighbour rides with the driver; no more than 2 passengers.
- A `wheelchair` neighbour is never on a patient-driver route.
- Verifier: passenger picked up after the driver's dropoff → violation; `stretcher` passenger on a driver route → violation; own-car patient on a catalogue vehicle → violation.

### 7. `CLAUDE.md`

- Data: remove "(deferred)" from the patient-driver line; document the passenger rule (`walks` and `cane` only), one trip, max 4 offered seats, and that own-car patients still use a slot.
- Rule 5: state explicitly that "independently mobile" means `walks` or `cane` (user decision 2026-11-14).

## Non-goals / Later

- Patient-drivers making several trips or driving others home.
- Own-car patients who would drive others but are not themselves visiting.
- Counting patient-driver trips in the S5 headline numbers (S5 decides how).

## Constraints / Caveats

- **Rule 3:** own-car patients are served (with their own route) or unserved with `no_slot`/a pre-filter reason; never silent.
- **Rule 4:** the verifier independently checks driver-route structure, passenger mobility and seats.
- **Rule 5:** wheelchair and stretcher patients never ride with a patient-driver; only `walks`/`cane` passengers.
- **Rule 6:** a patient-driver's kilometres are real kilometres driven; do not hide or discount them.
- **Rule 9:** solver time limit and caps unchanged; patient-drivers do not count against `MAX_VEHICLES` (they are bounded by `MAX_PATIENTS`).
- **Language:** all new labels, legend text and reason text are Croatian and checked by @croatian-copy.
- Do not commit.
