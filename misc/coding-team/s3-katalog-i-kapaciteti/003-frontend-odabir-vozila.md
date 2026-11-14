# 003 — Frontend: vehicle picker and updated plan display

**Build step:** S3 (completes S3)

## Context

- **Backend (tasks 001–002):** `POST /solve` now takes `vehicles: [{type: "kombi"}, ...]` instead of `vehicle_count`. The catalogue has three types: `kombi` (8 seats), `kombi_wc` (6 seats + 1 wheelchair), `sanitet` (1 seat + 1 stretcher). Hospital arrivals are capped at `HOSPITAL_SLOTS_PER_HOUR` per hour.
- **Frontend (S2):** The "Vozila" section has a minus/plus stepper showing a single count and "Kombi s 8 sjedala". The request sends `vehicle_count`.
- **Agreed:**
  - The visitor builds a fleet from the catalogue: for each vehicle type, a stepper sets how many (0–10 total across all types). The total vehicle cap is still 10.
  - The request sends the flat `vehicles` array.
  - The S2 reason codes and error texts are unchanged.

## Objective

The visitor picks vehicles by type from the catalogue. The "Vozila" section shows one row per catalogue type with a count stepper. The solve request sends the `vehicles` array. Everything else (routes on the map, patient rows, unserved list, error handling) keeps working, now with wheelchair and stretcher patients potentially served.

## Scope

### 1. Vehicle catalogue on the frontend

Add a `VEHICLE_CATALOGUE` constant in `#lib/api.ts` (or a new `#lib/vehicles.ts`) mirroring the backend:

```ts
export const VEHICLE_CATALOGUE = [
  { key: 'kombi',    label: 'Kombi (8 sjedala)',       seats: 8, wheelchair: 0, stretcher: 0 },
  { key: 'kombi_wc', label: 'Kombi s rampom (6+1)',    seats: 6, wheelchair: 1, stretcher: 0 },
  { key: 'sanitet',  label: 'Sanitetsko vozilo',       seats: 1, wheelchair: 0, stretcher: 1 },
] as const;
```

### 2. Vehicle state (`plan.svelte.ts`)

Replace `vehicles = $state({ count: 2 })` with a reactive vehicle fleet:

```ts
export const fleet: Record<string, number> = $state(
  Object.fromEntries(VEHICLE_CATALOGUE.map(v => [v.key, v.key === 'kombi' ? 2 : 0]))
);
```

- `fleet['kombi']` is the count of kombis, etc. Default: 2 kombis, 0 of the rest.
- `totalVehicles` derived as the sum of all counts.
- `setFleetCount(key, n)`: clamp so the total does not exceed `MAX_VEHICLES` and no count goes below 0. Clear the plan on change.
- `buildVehiclesPayload()`: expand `fleet` into the flat array `[{type: "kombi"}, {type: "kombi"}, {type: "kombi_wc"}, ...]` for the request.
- Replace `setVehicleCount` and the old `vehicles` export. Update all imports.

### 3. Request (`api.ts`)

- Update `SolveRequest` type: replace `vehicle_count: number` with `vehicles: {type: string}[]`.
- In `requestSolve`, accept the vehicles array instead of `vehicleCount`.
- Build the request body with `vehicles` instead of `vehicle_count`.

### 4. Side panel (`PlanPanel.svelte`)

Replace the single stepper with a vehicle catalogue picker:

```
Vozila (N od 10)                  ← heading showing total / cap

Kombi (8 sjedala)       [−] 2 [+]
Kombi s rampom (6+1)    [−] 0 [+]
Sanitetsko vozilo       [−] 0 [+]
```

- Each row shows the type label, a minus button, the count, and a plus button.
- **Minus** is disabled when the count is 0 or while loading.
- **Plus** is disabled when `totalVehicles >= MAX_VEHICLES` or while loading.
- The heading shows the total count and the cap (e.g. "Vozila (3 od 10)"). If the total is 0, the solve button is disabled.
- "Izračunaj plan" button: disabled when `totalVehicles === 0` or `patients.length === 0` or loading.

Keep the rest of the panel unchanged: patient list, button, result block, unserved list.

### 5. Vehicle legend update

In the result block, the vehicle legend already shows "Vozilo N" with a colour swatch. Now also show the type label:

```
● Vozilo 1 — Kombi (8 sjedala)
● Vozilo 2 — Kombi s rampom (6+1)
```

The vehicle type comes from the request `vehicles` array (index = `vehicle - 1`). Store the last-used `vehicles` array alongside the plan result so the legend can look it up.

### 6. Patient list row

When a wheelchair or stretcher patient is now served (because the fleet includes the right vehicle), their row shows the vehicle and arrival time just like walking/cane patients. No special treatment is needed — the existing `servedById` map already covers it.

### 7. Plan state and request wiring

- `runPlan` calls `requestSolve(bolnica, buildVehiclesPayload(), patients, signal)`.
- `clearPlan` is called when any fleet count changes (via `setFleetCount`), exactly like the old `setVehicleCount`.

### 8. `CLAUDE.md`

Document the new vehicle picker briefly.

## Non-goals / Later

- Per-vehicle cost or custom names.
- Hospital capacity display or "slots remaining" on the UI (the backend enforces it silently; the visitor only sees `no_capacity`).
- Timeline, headline numbers (S5).
- Road geometry (S4).
- Visual polish (S7).

## Constraints / Caveats

- **Rule 1:** all new strings are Croatian. The vehicle type labels come from the catalogue. The heading "Vozila (N od 10)" and button labels must be checked by @croatian-copy.
- **Rule 3:** every patient is still visible, served or unserved.
- **Rule 9:** total vehicle cap is still 10. The solve button is disabled with 0 vehicles.
- The S2 default (2 kombis) means the page looks the same on first load as before, until the visitor changes the fleet.
- The panel width is 340px. Each vehicle row must fit: label + stepper. Use a compact layout; the labels are short.
- Keep all S1 and S2 behaviours intact (inside-the-area check, dismiss-click, marker clicks, popup overflow, the estimate note, all error and reason texts).
- `npm run check` and `npm run build` must pass.
- Do not commit.

## Acceptance criteria

- With the backend running, adding a `kombi_wc` to the fleet and a wheelchair patient → the patient is served and gets a vehicle and time.
- With only `kombi` vehicles, a wheelchair patient appears under "Nisu uključeni u plan" with the correct reason.
- Adding a `sanitet` and a stretcher patient → the patient is served.
- Setting all vehicle counts to 0 disables the solve button.
- The vehicle legend in the result shows each vehicle's type label.
- Changing any vehicle count clears the routes and times.
- `npm run check` and `npm run build` pass, console is clean.
