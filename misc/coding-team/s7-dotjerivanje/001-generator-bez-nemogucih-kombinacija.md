# 001 — Random generator avoids impossible combinations; preset seed re-check

**Build step:** S7

## Context

- `frontend/src/lib/random.ts` `randomPatientFields(rng)` picks department and time window independently. With the default hospital hours (7–15) it can create `dijaliza` (240 min) + `afternoon`: the backend window is `earliest = 12:00`, `latest = min(close − duration, …) = 11:00` → `no_time_slot`. "Običan utorak" (seed 12345, 25 patients) currently serves 23 of 25 for this reason, which undercuts the demo.
- Backend window rule (`backend/app/plan.py` `patient_window`), in minutes:
  - `earliest = afternoon ? 12:00 : open`
  - `latest = min(close − duration, morning ? 12:00 : close)`
- `addRandomPatients(n, rng)` (`patients.svelte.ts`) is used by the slider and by `loadPreset` (`scenarios.ts`). `loadPreset` currently generates patients *before* it sets `hospitalCapacity`.

## Objective

Random patients (slider and presets) never get a department/time-window combination that cannot fit the current hospital hours. "Običan utorak" serves everyone, or nearly everyone with a stated, understandable reason.

## Scope

1. `random.ts`: `randomPatientFields(rng, hours: { open_hour: number; close_hour: number })`.
   - After picking department and time window, compute the arrival window with the formula above (mirror the backend; keep the noon constant 12 in one place).
   - A combination "fits" when `latest − earliest ≥ 60 min` (one hour of slack so the patient is also reachable; Default, user may change).
   - If it does not fit: switch the window to `any`. If it still does not fit: re-pick the department from `DEPARTMENT_MIX` restricted to departments that fit with `any` (always non-empty within the allowed hours 6–11 / 13–20; assert or fall back to `interna`).
   - Same seed + same hours must give the same patients (use only `rng` for randomness).
2. `patients.svelte.ts`: `addRandomPatients(n, rng = Math.random, hours = hospitalCapacity)` passes hours through.
3. `scenarios.ts` `loadPreset`: generate patients with `p.hospital` hours (set `hospitalCapacity` first, or pass `p.hospital` explicitly).
4. Re-check presets with the backend (straight-line; also road times if an ORS key is available). Target:
   - "Običan utorak": 25 of 25 served (24 of 25 acceptable only if the reason is not `no_time_slot` and is understandable).
   - "Premalo vozila": still shows wheelchair/stretcher patients unserved.
   - "Premalo termina": still shows `no_slot` / capacity misses.
   If the target is not met with seed 12345, try other seeds and pick the first that meets it. Use a throwaway script or the page; do not commit the script.
5. `data/README.md`: update the `scenariji.json` seed note (seed, mobility counts, patient-driver count, served counts per preset and the travel-time source they were measured with). Mention that the generator depends on hospital hours.
6. `data/scenariji.json`: change the seed only if step 4 requires it.

## Non-goals / Later

- Do not re-validate or change existing patients when the visitor later changes hospital hours (they become unserved with `no_time_slot`, which is correct per Rule 3).
- Do not restrict choices in the patient card.
- Do not change the mix weights or the backend.

## Constraints / Caveats

- Rule 3: no patient disappears silently — nothing here filters patients out; it only avoids generating impossible ones.
- Rule 2: random patients keep invented labels (`Pacijent N`).
- No page text changes in this task.

## Acceptance criteria

- With hours 7–15, generating 1 000 random patients (any seed) yields no combination with `latest − earliest < 60`; same for the extreme hours 11–13 and 6–20 (quick throwaway check is enough; no frontend test framework needed).
- Preset served counts recorded in `data/README.md` and reported in the completion summary.
