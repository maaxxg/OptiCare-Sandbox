# 001 — Headline numbers and unserved list

**Build step:** S5

## Context

`POST /solve` returns `routes`, `served`, `unserved`, `travel_time_source`. It has no distances and no summary. The distance matrix (`dist`, after snapping, including off-road metres) exists only inside `planner.run()`. `PlanPanel.svelte` already shows the travel-source note, a vehicle legend and a basic unserved list ("Nisu uključeni u plan").

## Objective

At the top of the result section the visitor sees three numbers taken from the actual plan:

1. patients in the plan, out of all patients,
2. kilometres driven by hospital vehicles,
3. trips to the hospital compared with one trip per patient.

The unserved list becomes easier to read and to locate on the map.

## Scope

### Backend

- `models.py`:
  - add `distance_m: int` to `Route`;
  - add a `Summary` model and `summary: Summary` to `SolveResponse`:
    - `served: int`
    - `total: int`
    - `distance_m: int` (hospital vehicles only)
    - `trips: int`
    - `trips_one_per_patient: int`
- `planner.py`:
  - pass `dist` and the matrix index mapping to `_to_response`;
  - compute `Route.distance_m` as the sum of `dist[loc(prev)][loc(cur)]` over consecutive stops. Use the same location rule as `verify.py`:
    - `start` is the hospital, or the driver's home on a patient-driver route;
    - `pickup` is the patient's home;
    - `dropoff` and `end` are the hospital.
  - Put the summary logic in a small pure function so it can be unit-tested.
- Definitions:
  - `served` = `len(served)`. `total` = number of patients in the request.
  - `distance_m` = sum of `Route.distance_m` for routes with `driver_patient_id is None`. **Default (user may change):** patient-driver cars are excluded from km. They would drive to the hospital anyway, and their trip home is not modelled.
  - `trips`: a trip is one hospital arrival group, i.e. a run of `dropoff` stops that ends at the next non-`dropoff` stop. Count them over all routes; a patient-driver route counts as 1.
  - `trips_one_per_patient` = `served` (each served patient travelling alone, own-car patients included).
- Tests (pure function, no ORS):
  - a hand-built plan with a two-trip vehicle and one patient-driver route gives the expected `trips`, `trips_one_per_patient` and `distance_m`;
  - an end-to-end `/solve` response contains `summary`, and `summary.served + len(unserved) == total`.

### Frontend

- `api.ts`: mirror the new types.
- `PlanPanel.svelte`: show three number tiles at the top of the result section, above the legend.
- Proposed strings, **Default (user may change)**; @croatian-copy must check them:
  - Tile 1: big `18 od 20`, caption `pacijenata u planu`.
  - Tile 2: big `412 km`, caption `prijeđeno vozilima bolnice`.
    - When `travel_time_source === 'straight_line'`, show `≈ 412 km` and the caption `procjena, vozila bolnice`.
  - Tile 3: big `7 vožnji`, caption `umjesto 18 da svaki pacijent putuje zasebno`.
  - Use correct Croatian plural forms for `vožnja` (1 vožnja, 2–4 vožnje, 5+ vožnji) in a small helper.
- km: `Math.round(distance_m / 1000)`; show at least `< 1 km` when it is above 0 and below 1 km.
- Unserved list:
  - heading `Nisu uključeni u plan (N)`;
  - each row shows the mobility colour dot and the patient label;
  - clicking a row sets `ui.selectedId`, the same as in `PatientList`;
  - key the `{#each}` by `patient_id`, not by label.
- Reword `REASON_TEXT.no_capacity` so it is honest for both causes (vehicles or appointments full, or the solver ran out of time): `Nije stao u plan s ovim vozilima i terminima. Pokušajte dodati vozilo ili termine.` **Default (user may change).** No new reason code.

## Non-goals / Later

- Timeline (002) and compare with the previous result (003).
- Baseline km ("km if each patient went alone").
- Splitting `no_capacity` into separate backend reasons.
- Visual polish beyond clean, readable tiles (S7).

## Constraints / Caveats

- Rule 6: every number comes from the response. No derived savings or percentages beyond the two counts shown.
- Rule 3: the unserved list still lists every unserved patient with a reason.
- Rule 1: all new text is Croatian and plain. @croatian-copy checks all new and changed strings.
- Rule 8: the straight-line case must be visibly marked as an estimate.
- Keep `verify()` unchanged; the summary is computed after verification.

## Acceptance criteria

- `summary.served + len(unserved) == total` always.
- A vehicle that makes two trips counts as 2 in `trips`.
- With straight-line fallback the km tile shows `≈` and "procjena".
