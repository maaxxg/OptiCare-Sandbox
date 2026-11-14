# 005 — Patient fields: department, time window, lives alone

**Build step:** S4 (pulled in by user decision, 2026-11-14)

## Context

A patient has only `id`, `lat`, `lon`, `mobility`, `day`. `CLAUDE.md` lists more fields; the user chose to add these three now (decisions 2026-11-14):

- **Department (zavod)** sets the visit duration. The patient must arrive no later than `close − duration`. Fixed list.
- **Time window**: bilo kada / prijepodne / poslijepodne.
- **Lives alone**: boarding takes 10 min instead of 5.

Hospital hours come from the request (task 004): `open_hour` 6–11, `close_hour` 13–20.

## Objective

The patient card has three new inputs. The solver respects each patient's latest arrival, time window and boarding time; the verifier checks them; a patient who cannot fit gets a clear reason.

## Scope

### 1. Department list (`config.py`, mirrored in `api.ts`)

Durations are invented for the sandbox (user may tweak):

| `key` | `label_hr` | `duration_min` |
| --- | --- | --- |
| `interna` | Interna medicina | 30 |
| `kirurgija` | Kirurgija | 30 |
| `neurologija` | Neurologija | 45 |
| `radiologija` | Radiologija | 20 |
| `fizikalna` | Fizikalna medicina i rehabilitacija | 60 |
| `dijaliza` | Dijaliza | 240 |

### 2. Contract (`models.py`)

`PatientIn` gains (all optional, defaults keep existing tests valid):

| Field | Type | Default |
| --- | --- | --- |
| `department` | one of the keys above | `interna` |
| `time_window` | `"any" \| "morning" \| "afternoon"` | `"any"` |
| `lives_alone` | `bool` | `false` |

Add `"no_time_slot"` to `UnservedReason`.

### 3. Per-patient arrival window and boarding

For each patient compute once (helper in `planner.py`, shared by pre-filter, solver and verifier):

- `earliest = open` for `any`/`morning`; `12:00` for `afternoon`.
- `latest = min(close − duration, 12:00 if morning else close)`.
- `boarding = 10 min if lives_alone else 5 min`.

Pre-filter, in this order after `no_road`: `latest < earliest` → `no_time_slot`; then mobility checks; then `not_reachable` using `latest` and the patient's `boarding` instead of `HOSPITAL_CLOSE` and `BOARDING_MIN`.

Solver:

- Dropoff cumul range `[max(earliest, min_dropoff_from_slot_loop), latest]`.
- Per-node boarding in the time transit (pickup service time = that patient's `boarding`). Max ride is measured from the end of boarding, as today.
- Slot loop: when pushing an overflow patient to the next hour, if `(hour + 1) * 3600 > latest` → forced drop. Dropped patients are `no_capacity` as today.

Verifier: arrival within `[earliest, latest]`; boarding time per patient in the stop-to-stop check and in the ride-time check.

### 4. Frontend

- `Patient` gets `department`, `timeWindow`, `livesAlone` with the defaults above; sent in the request.
- `PatientCard.svelte` below "Pokretljivost":
  - "Zavod": `<select>` with the Croatian labels (duration shown, e.g. "Dijaliza (4 h)").
  - "Dolazak": radio "Bilo kada", "Prijepodne", "Poslijepodne".
  - Checkbox "Živi sam/sama".
  - Any change calls `clearPlan()`, like `setMobility`.
- `texts.ts`: `REASON_TEXT.no_time_slot`, suggested "Pregled ne stane u radno vrijeme bolnice u odabranom dijelu dana."
- Keep the card compact; no list changes (S7).

### 5. Tests

- Validation: unknown `department`, unknown `time_window` → 422.
- Pre-filter: `dijaliza` + `afternoon` with `close_hour = 15` → `no_time_slot`.
- Solver/end to end: a `morning` patient arrives before 12:00; an `afternoon` patient arrives at or after 12:00; a `dijaliza` patient arrives by `close − 4 h`.
- Verifier: arrival outside the patient's window → violation; a `lives_alone` pickup followed by a stop only 5 min later (no travel) → violation.

### 6. `CLAUDE.md`

Data section: department list with durations, the time-window boundaries (12:00 split), and the 10-minute boarding for patients who live alone.

## Non-goals / Later

- Urgency levels beyond the time window; exact appointment times chosen by the visitor.
- Return trips home after the visit (durations only bound the latest arrival).
- Own car / driving others (task 006).
- Showing department or window on the map or in the list (S5/S7).

## Constraints / Caveats

- **Rule 2:** no new free-text fields; only choices and a checkbox. `extra="forbid"` stays.
- **Rule 3:** `no_time_slot` covers patients who can never fit; every patient still ends in served or unserved.
- **Rule 4:** the verifier checks each patient's window and boarding time independently of the solver.
- **Language:** all new labels and the reason text are Croatian and checked by @croatian-copy. Use a gender-neutral form for "lives alone".
- Do not commit.
