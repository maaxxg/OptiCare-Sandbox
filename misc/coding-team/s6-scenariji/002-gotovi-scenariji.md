# 002 — Preset scenarios

**Build step:** S6

## Context

- Brief 001 added `data/naselja.json`, `frontend/src/lib/random.ts` (`randomPatientFields(rng)`, `mulberry32(seed)`), `addRandomPatients`, `clearPatients`.
- Inputs live in two browser stores: `patients` (`patients.svelte.ts`) and `hospitalCapacity` + `fleet` (`plan.svelte.ts`). Every setter calls `clearPlan()`.
- `history` (last / previous run) is kept across input changes and drives the "Prethodni plan" comparison (S5/003).

## Objective

At the top of the side panel the visitor sees a few named scenarios. One click on a scenario sets the hospital hours and appointments per hour, the vehicles and the patients. The visitor then presses "Izračunaj plan". Loading another scenario and running again shows the comparison with the previous plan, which is the main demo story for the jury.

## Scope

### 1. Data: `data/scenariji.json`

An array of presets. Patients are not listed one by one; they are generated deterministically from a seed with the 001 generator:

```json
{
  "key": "obican_utorak",
  "name": "Običan utorak",
  "description": "…",
  "hospital": { "open_hour": 7, "close_hour": 15, "slots_per_hour": 8 },
  "fleet": { "kombi": 2, "kombi_wc": 1, "sanitet": 1 },
  "patients": { "seed": 12345, "count": 25 }
}
```

**Default (user may change):** three presets that share **the same patients** (same seed and count), so each differs from "Običan utorak" in one thing only and the comparison is easy to read:

| key | name | hospital | fleet | patients |
| --- | --- | --- | --- | --- |
| `obican_utorak` | Običan utorak | 7–15, 8 per hour | 2 × kombi, 1 × kombi_wc, 1 × sanitet | 25 |
| `premalo_vozila` | Premalo vozila | 7–15, 8 per hour | 1 × kombi | same 25 |
| `premalo_termina` | Premalo termina | 7–15, 2 per hour | as "Običan utorak" | same 25 |

Pick the seed so that, in practice (straight-line and, if a key is available, road times):
- "Običan utorak" serves all or nearly all patients and the generated set contains at least one wheelchair and one stretcher patient and at least one patient-driver;
- "Premalo vozila" leaves wheelchair/stretcher patients unserved with their reasons, plus some for lack of capacity;
- "Premalo termina" leaves patients unserved for lack of appointments.

Report the chosen seed and the observed results. Note in a comment / `data/README.md` that changing the generator mix or `naselja.json` changes the preset patients, and the seed may need re-checking.

All values must be within the existing limits (hours 6–11 / 13–20, slots 1–20, at most 10 vehicles, at most 50 patients).

### 2. Loading

New `frontend/src/lib/scenarios.ts` (imports `data/scenariji.json` the same way `data.ts` imports the other files):

- `loadPreset(preset)`:
  - `clearPatients()`, then `addRandomPatients(count, mulberry32(seed))`, so labels are "Pacijent 1" … "Pacijent N";
  - set `hospitalCapacity` and every catalogue key in `fleet` (missing keys → 0);
  - `clearPlan()`; keep `history` (comparison must work across presets);
  - close any open card.
- Loading the same preset twice gives identical patients (same positions and fields).
- No confirmation before replacing the visitor's own patients. **Default (user may change).**
- Loading does not start the solver. **Default (user may change).**

### 3. UI

A new section at the top of the side panel (in `+page.svelte` above `PlanPanel`, or at the top of `PlanPanel.svelte`; your choice, keep it small): one button per preset. Each button shows the name and one computed line from the preset data, plus the short description. Disabled while `plan.status === 'loading'`.

Proposed strings (in `texts.ts`; @croatian-copy must check them):

- Section heading: `Gotovi scenariji`
- Computed line: `${n} ${plural(n,'pacijent','pacijenta','pacijenata')} · ${v} ${plural(v,'vozilo','vozila','vozila')} · ${s} ${plural(s,'termin','termina','termina')} po satu` → e.g. "25 pacijenata · 4 vozila · 8 termina po satu", "25 pacijenata · 1 vozilo · 8 termina po satu". The numbers come from the preset data, never typed by hand.
- Descriptions (stored in `scenariji.json`):
  - Običan utorak: `Uobičajen dan s dovoljno vozila i termina.`
  - Premalo vozila: `Isti pacijenti, ali manje vozila i nijedno s mjestom za kolica ili nosila.`
  - Premalo termina: `Isti pacijenti i vozila, ali bolnica ima malo slobodnih termina.`

## Non-goals / Later

- Saving or sharing the visitor's own scenarios (URL, localStorage, export).
- Hand-placed preset patients, more than three presets, a "loaded scenario" badge, auto-run.
- Any backend change.

## Constraints / Caveats

- **Rule 1:** names, descriptions and the computed line are Croatian and plain; no keys like `obican_utorak` on the page. @croatian-copy checks every string; plurals correct for every number.
- **Rule 2:** preset patients are generated with invented labels only.
- **Rule 6:** the computed line uses the preset's real values. Descriptions must not promise an outcome ("svi pacijenti stižu") because the solver is time-bound.
- **Rule 9:** presets stay within the caps.
- The page must keep working without an ORS key (straight-line fallback).

## Acceptance criteria

- Three preset buttons at the top of the panel; one click fills hospital hours, slots, vehicle steppers, patients on the map and in the list; any shown plan is cleared.
- Clicking the same preset again gives the same patients.
- Run "Običan utorak", then load "Premalo vozila" and run: the result shows the comparison with the previous plan and the unserved list with reasons.
- After loading a preset the visitor can still edit everything (add/remove patients, steppers) as before.
