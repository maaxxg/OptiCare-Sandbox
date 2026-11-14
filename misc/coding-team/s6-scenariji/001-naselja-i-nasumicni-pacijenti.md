# 001 — Settlements and random patients

**Build step:** S6

## Context

- Patients are added only by clicking the map (`addPatient` in `frontend/src/lib/patients.svelte.ts`, cap `MAX_PATIENTS = 50` in `api.ts`, the same cap in the backend).
- `data/` has the county border (`lika-granica.geojson`, mainland only) and the hospital (`bolnica.json`). There is **no settlements file yet**.
- `frontend/src/lib/data.ts` imports files from `data/`. `geo.ts` has `isInside(lat, lon, geometry)`.
- The backend already snaps points to the nearest road and returns `no_road` when it cannot, so a settlement point does not need to lie exactly on a road.
- Map markers follow the `patients` array reactively; bulk changes to the array are enough to update the map.

## Objective

In the "Pacijenti" section the visitor moves a slider (how many) and presses one button. That many patients appear at real Lika settlements with a realistic mix of mobility, department, time window, living alone and own car. The visitor can also remove all patients with one button.

## Scope

### 1. Settlements data (one-time manual prep, like the border)

- Fetch OSM `place` nodes through Overpass inside the county area (relation 226465), `place=town|village`. **Default (user may change):** no `hamlet`, `isolated_dwelling` or `locality` (Lika has hundreds of near-empty hamlets; villages and towns are enough and keep the file small).
- Keep only points inside `data/lika-granica.geojson` (mainland; this drops Pag/Novalja and the islands).
- Drop nodes that have `population=0` or an `abandoned:*`/`disused:*` lifecycle tag, if present. Do not try harder than that.
- Store as `data/naselja.json`: an array of `{ "name": string, "place": "town" | "village", "lat": number, "lon": number }`, coordinates rounded to 5 decimals, sorted by name. Expect roughly 150–300 entries; report the count.
- Add a `naselja.json` section to `data/README.md`: source, Overpass query, filters, date, ODbL note (same attribution as the border, already credited on the page).
- Export it from `data.ts` (`naselja`).

### 2. Generator (pure, testable by reading)

New `frontend/src/lib/random.ts`:

- `randomPatientFields(rng: () => number)` returns a location + all patient fields except `id`/`label`/`day`. Takes an `rng` so brief 002 can pass a seeded one; the slider passes `Math.random`.
- Also export a small seeded PRNG (`mulberry32(seed)`), used by 002.
- Location: pick a settlement, **Default (user may change):** `town` weighted ×5, `village` ×1. Add a jitter of up to ~250 m so several patients from one village do not sit on one dot; re-draw the jitter (max a few tries, then use the exact settlement point) if the result falls outside the border.
- **Default (user may change)** mix, as named constants at the top of the file so they are easy to tune:
  - mobility: `walks` 55 %, `cane` 25 %, `wheelchair` 12 %, `stretcher` 8 %
  - department: `interna` 25 %, `radiologija` 20 %, `fizikalna` 20 %, `kirurgija` 15 %, `neurologija` 12 %, `dijaliza` 8 %
  - time window: `any` 60 %, `morning` 25 %, `afternoon` 15 %
  - lives alone: 30 %
  - own car: 15 %, **only** for `walks` and `cane`. Of those, 50 % take others with 1–4 offered seats (uniform); the rest come alone (`takesOthers = false`, `offeredSeats = 0`).

### 3. State

In `patients.svelte.ts`:

- `addRandomPatients(n: number, rng = Math.random)`: adds `min(n, MAX_PATIENTS - patients.length)` patients, labels continue the existing `Pacijent N` counter, calls `clearPlan()` once. Returns the number added.
- `clearPatients()`: empties the list, closes the open card (`ui.selectedId = null`), calls `clearPlan()`, and resets the label counter to 0 (labels restart at "Pacijent 1"; safe because the plan is cleared). Update the comment on `counter` accordingly.
- Factor out the shared "push a patient" code so `addPatient` and `addRandomPatients` build patients the same way.

### 4. UI (in `PatientList.svelte`, above the legend)

- A range slider 1 … `MAX_PATIENTS - patients.length` (default value 10, clamped when the remaining room shrinks), with the current value visible.
- A button that adds that many patients.
- When the list is full (50): slider and button disabled, show the existing `PATIENT_CAP_TEXT`.
- A small secondary "remove all" button, shown only when there is at least one patient.
- All controls disabled while `plan.status === 'loading'` (same as the other inputs).

Proposed strings (put them in `texts.ts`; @croatian-copy must check them):

- Slider label: `Nasumični pacijenti`
- Button: `Dodaj ${n} ${plural(n, 'pacijenta', 'pacijenta', 'pacijenata')}` → "Dodaj 1 pacijenta", "Dodaj 3 pacijenta", "Dodaj 10 pacijenata", "Dodaj 21 pacijenta". Export the existing `plural` helper from `texts.ts` instead of copying it.
- Hint under the slider: `Mjesta su stvarna naselja u Lici. Pacijenti su izmišljeni.`
- Remove all: `Ukloni sve pacijente`
- Update the empty-state text so it mentions both ways: `Kliknite na kartu unutar označenog područja ili dodajte nasumične pacijente.`

## Non-goals / Later

- Presets (brief 002).
- Settlement markers or names on the map; showing a patient's settlement name in the list or card.
- Population-weighted sampling, seeding the slider, undo, a confirm dialog for "remove all".
- Any backend change.

## Constraints / Caveats

- **Rule 1:** all page text Croatian and plain, no internal codes. Every new string goes through @croatian-copy. Plurals must be correct for every number (1, 2–4, 5–20, 21, 22, 25…).
- **Rule 2:** random patients use invented labels (`Pacijent N`) only. Settlement names are public place names, not personal data, but they are not shown on patients in this task.
- **Rule 5:** a random patient never gets `takesOthers = true` unless `ownCar` and mobility is `walks` or `cane`. Wheelchair/stretcher patients never get `ownCar`.
- **Rule 9:** never exceed 50 patients, whatever the slider says.
- **Rule 6/7:** the hint must not claim the mix comes from real data. It says only what is true (real places, invented patients).
- Every generated patient must be inside the county border (the existing click rule).

## Acceptance criteria

- `data/naselja.json` exists, every point is inside the border, no island points, README section added with the ODbL note.
- With 0 patients, slider at 10, press the button: 10 markers appear at different Lika places, coloured by mobility, list shows "Pacijent 1" … "Pacijent 10"; any shown result is cleared.
- With 45 patients the slider maximum is 5; at 50 the controls are disabled and the cap text shows.
- "Ukloni sve pacijente" clears list and map; the next added patient is "Pacijent 1".
- Opening a random patient's card shows consistent fields (no wheelchair patient with own car; offered seats 1–4 only when "takes others").
- Pressing "Izračunaj plan" with 30 random patients and the default fleet returns a plan (some unserved with reasons is fine).
