# 002 — Timeline per vehicle

**Build step:** S5

## Context

Each `Route` has ordered `stops` with `kind` (`start`, `pickup`, `dropoff`, `end`), `patient_id` and `time` (minutes since midnight). The vehicle window is `open_hour − 1` to `close_hour`.

The OR-Tools time dimension has slack, so `start` is often 06:00 even when the first pickup is much later. The vehicle then appears to "wait" for no reason. This was deferred from S4.

Patients ride only to the hospital; there is no trip home. "Return" therefore means the vehicle arriving back at the hospital.

## Objective

The visitor sees, for each used vehicle, when it leaves, whom it picks up and when, when each patient arrives and has their appointment, and when the vehicle is back.

## Scope

### Backend: trim early departures

- In `planner.run()`, after `solver.solve` and **before** `verify()`, set `start.time_s = stops[1].time_s − dur[start_loc][loc(stops[1])]` for every route. Never move it earlier than its current value.
- `verify()` still runs after this and remains the source of truth.
- Test: a route whose start was 06:00 with a later first pickup now starts exactly travel-time before that pickup, and the plan still verifies.

### Frontend: `Timeline.svelte`, shown in the result section below the headline numbers

**Default (user may change):** one compact horizontal bar per used route, plus an expandable stop list.

- Shared axis from `open_hour − 1` to `close_hour`, with hour labels every 2 hours. Hospital opening hours are lightly shaded.
- Row label:
  - `Vozilo 2 — Kombi s rampom (6+1)` in the vehicle colour;
  - for patient-driver routes: `Pacijent 5 — vlastiti prijevoz`, with a dashed bar.
- On each row:
  - a bar from `start` to `end` in the vehicle colour;
  - spans where the vehicle waits at the hospital between trips are lighter;
  - a dot for each pickup;
  - a hospital tick for each arrival group.
- Every marker has a Croatian tooltip (`title`), for example `Pacijent 3 — ukrcaj 7:05` or `Dolazak u bolnicu 7:40`.
- Clicking the row label opens a `<details>` list of stops, using `formatTime`:
  - `6:32 polazak iz bolnice`
  - `7:05 ukrcaj — Pacijent 3`
  - `7:40 dolazak u bolnicu — Pacijent 3 (Interna medicina, pregled 7:40–8:10)`, with the visit end = arrival + department duration
  - `11:20 vozilo je ponovno u bolnici`
  - On a patient-driver route the first line is `7:10 polazak od kuće — Pacijent 5`.
- **Default (user may change):** the appointment starts at arrival. Do not invent a separate appointment time.
- Section heading: `Raspored vozila`.
- All strings above are proposals; @croatian-copy checks them.

## Non-goals / Later

- Drag-to-edit, zoom, or a separate full-width view.
- Highlighting the route on the map when hovering a row (S7 if wanted).
- Return trips home.
- Patients who come alone (own car, no passengers) get no separate row beyond their patient-driver route, if one exists.

## Constraints / Caveats

- Rule 4: the trim happens before verification. A trimmed plan that fails verification is a bug, never shown.
- Rule 6: every time shown is from the response, plus the department duration from the fixed list.
- Rule 1: Croatian only, no stop-kind codes on the page.
- The panel is about 340 px wide. The bar must stay readable at a 14-hour axis (06:00–20:00).

## Acceptance criteria

- No vehicle bar starts earlier than travel time before its first pickup.
- Every served patient appears exactly once in the stop lists, with pickup and arrival times matching `served`.
