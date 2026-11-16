# 005 — "Prikaz dana": animated playback of the plan

**Build step:** S7 (user decision 2026-11-14: "play the day" demonstration)

## Context

- After 004 each route has an icon badge, pickup-order badges and arrows on the map; patient markers are numbered badges (003).
- `Stop.time` (minutes since midnight) is the time the vehicle is at that stop (pickup = arrival/boarding start, dropoff = arrival at hospital). The response does **not** say when the vehicle leaves a stop, so waiting (boarding, waiting for a time window, waiting at the hospital between trips) cannot be told apart from driving. Linear interpolation between stop times would show vehicles crawling instead of waiting — that is not the real plan.
- `backend/app/planner.py` `_to_response` has the plan in seconds and access to the travel-time matrix (`dur`) used by the solver.
- Road routes have one `geometry` polyline for the whole route; straight-line routes have none (drawn through `road_point ?? [lat, lon]` of the stops).

## Objective

Under the result, the visitor presses "Pokreni prikaz dana": a clock runs from the first departure to the last return, vehicle icons drive along their routes at the real plan times, wait where the plan waits, and patient markers show who is waiting, in a vehicle, or already at the hospital.

## Scope

### Backend (small)

- Add `depart_time: int | None` to `Stop` (minutes; `None` for `end`). For each stop except the last: `depart_time = next.time − travel(this → next)` using the same duration matrix the solver used (rounded to minutes), clamped to `≥ time`. For consecutive hospital dropoffs on one trip, travel is 0.
- Test (high ROI): for every route in a solved scenario, `time ≤ depart_time ≤ next.time` for each stop. No ORS calls in tests.
- Update the frontend `Stop` type in `api.ts`.

### Frontend

1. **Pure function** `vehiclePositionsAt(t, routes)` (e.g. `playback.ts`): for each route, the position at minute `t`:
   - before the first departure: at the start; between `time` and `depart_time` of a stop: at that stop; between `depart_time` of stop i and `time` of stop i+1: along the leg, interpolated by distance;
   - after the last stop: at the end.
   - Legs on road geometry: split the route polyline at the stops by walking forward along the vertices and taking the nearest vertex to each stop's `road_point ?? [lat, lon]` (monotonic, never going back). Without geometry: straight segment between the stop points.
   - Plus `patientStateAt(t)`: `waiting` (before own pickup time), `in_vehicle` (picked up, before own dropoff time), `arrived` (after dropoff). Unserved patients: no state change. Patient-drivers: `in_vehicle` from their start.
   Playback and scrubbing both just set `t` and call these functions.
2. **Map while playback is active:** one moving icon badge per route (same badge as 004; the static badge is hidden), positions updated each frame. Patient markers: `waiting` = as now; `in_vehicle` = hollow (white fill, mobility-coloured ring, number kept); `arrived` = small and faded (opacity ~0.35). Routes, order badges and arrows stay.
3. **Controls** — a small block "Prikaz dana" in "3. Rezultat", right above the timeline:
   - Button "Pokreni prikaz dana" → while running "Pauza", when paused "Nastavi"; button "Ispočetka" (back to the start, paused).
   - Speed, three options (segmented buttons): "Sporo" (1 min = 1 s), "Normalno" (1 min = 0.5 s, default), "Brzo" (1 min = 0.15 s).
   - Clock "Vrijeme: 8:35" (`formatTime`), and "U bolnici: 12 od 23" (served patients who have arrived, of all served).
   - Scrub slider (range, minute steps) from the first departure to the last return, `aria-label` "Vrijeme u prikazu dana"; dragging pauses playback.
   - A vertical "now" line on the timeline at `t` while playback is active (cheap, links timeline and map).
   - Playback stops at the last return and stays there; "Ispočetka" resets.
4. **Lifecycle:** `requestAnimationFrame` loop, advancing `t` by elapsed real time × speed. Stop the loop and remove all playback layers whenever the plan is cleared or changes, the component unmounts, or the tab is hidden (pause). When playback is not active, the map looks exactly as after 004.

## Non-goals / Later

- No video export, no sound, no per-vehicle follow camera, no auto-start.
- No new dependency (no animation or Leaflet plugin).
- No multi-day.

## Constraints / Caveats

- Rule 6: positions and the clock use only `time` / `depart_time` from the response and the drawn geometry; no invented speeds or times. Interpolation inside a leg is by distance only.
- Rule 4 untouched: playback reads the already verified plan; it never changes it.
- Rule 1: strings Croatian, checked by @croatian-copy: "Prikaz dana", "Pokreni prikaz dana", "Pauza", "Nastavi", "Ispočetka", "Brzina", "Sporo", "Normalno", "Brzo", "Vrijeme: H:MM", "U bolnici: X od Y", "Vrijeme u prikazu dana".
- Respect `prefers-reduced-motion`: do not auto-play anything (already none); playback only on request.
- Performance: ≤ 10 vehicles + 50 patients; update marker positions with `setLatLng`, no layer recreation per frame.

## Acceptance criteria

- "Običan utorak": pressing "Pokreni prikaz dana" moves each vehicle icon from the hospital along its line; at each pickup time the vehicle is at that patient and the patient marker turns hollow; at the dropoff time the icon is at the hospital and those patients fade; the clock matches the times in the expanded timeline stop list.
- A vehicle that waits in the plan (e.g. at the hospital between trips) is shown standing still, not crawling.
- Changing any input during playback stops it and removes all moving icons; no console errors.
- Straight-line fallback (no ORS key): playback works along the straight segments.
