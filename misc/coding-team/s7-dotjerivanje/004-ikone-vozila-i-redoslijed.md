# 004 — Vehicle icons; pickup order and direction on the map

**Build step:** S7 (user decision 2026-11-14: vehicle icons; show where each vehicle goes first)

## Context

- Vehicle types: `kombi`, `kombi_wc`, `sanitet` (`VEHICLE_CATALOGUE` in `api.ts`); patient-drivers are routes with `driver_patient_id` (own car). Fleet vehicle type for a route: `plan.vehicles[r.vehicle - 1].type`.
- Routes (`SolveResponse.routes`): `stops` in driving order, `kind` `start | pickup | dropoff | end`, `time` in minutes, `lat/lon`, optional `road_point`; `geometry` is one polyline for the whole route (road times) or absent (straight line, drawn dashed).
- Fleet vehicles start and end at the hospital and may do several trips (pickups → dropoff at hospital → pickups …).
- After 003, patient markers are numbered badges in mobility colours.

## Objective

Each route is recognisable by its vehicle icon, in the panel and on the map, and the visitor can see in which order each vehicle picks patients up and which way it drives.

## Scope

1. **Icons** — one component `VehicleIcon.svelte` (`type: 'kombi' | 'kombi_wc' | 'sanitet' | 'car'`, `size`, colour via `currentColor`), inline SVG, 24×24 viewBox:
   - `kombi`: van; `kombi_wc`: van with a small wheelchair symbol; `sanitet`: ambulance with a cross; `car`: passenger car (patient-driver).
   - Default (user may change): copy the paths from Lucide (ISC licence; `van`/`bus`, `accessibility`, `ambulance`, `car`) with a licence comment, instead of adding a dependency. Hand-drawn simple shapes are fine too. No new npm dependency.
   - Also export a helper that returns the same SVG as a string for Leaflet `divIcon`s (one source of truth for the paths).
2. **Where icons appear:**
   - Catalogue rows in "1. Bolnica i vozila": icon before each label (dark grey).
   - Result legend and timeline row titles: icon in the vehicle colour next to the swatch/label (`car` for patient-drivers).
   - **Map:** one icon badge per route: white circle (~26 px) with the vehicle-coloured icon and a vehicle-coloured ring, placed at the midpoint (by length) of the route's first trip (start → first dropoff); for patient-drivers at the midpoint of their route. Non-interactive, `title` "Vozilo N — {tip}" / "{Pacijent} — vlastiti prijevoz" (existing `timelineText` strings).
3. **Pickup order badges** (map, only while a plan is shown):
   - For each route, number the pickups 1, 2, 3 … in the order of `stops` (continuous across the vehicle's trips; the patient-driver's own pickup is not numbered, their passengers are). Numbers come only from the response stop order (Rule 6).
   - Badge: small rounded square (~16 px), vehicle colour background, white bold number, placed at the patient's marker offset to the upper right so the patient number stays readable. Non-interactive. Own pane above patient markers.
   - Expanded timeline stop list: prefix pickups with the same number (e.g. "1. 7:42 ukrcaj — Pacijent 3"), so map and timeline agree.
   - One line under the result legend: "Broj u kvadratiću na karti je redoslijed ukrcaja u tom vozilu."
4. **Direction arrows** (Default: include; drop only if it turns out not to be cheap):
   - Small chevrons (divIcon with inline SVG, vehicle colour, rotated by the bearing) along each route polyline, about every 15 km of line length and at least one per leg between stops; non-interactive, in the routes pane.
   - Compute bearings in projected coordinates (`L.CRS.EPSG3857.project`), so the angle does not depend on zoom.
   - Overlapping out-and-back roads will show arrows in both directions; that is acceptable.

## Non-goals / Later

- No moving vehicles (005).
- No hospital icon, no icon picker, no new icon library.
- No change to the route lines' colour, weight or dash rules.

## Constraints / Caveats

- Rule 6: stop numbers and directions come from the actual route stop order.
- Rule 5 / honesty: patient-driver routes stay dashed and use the car icon.
- Rule 1: new strings Croatian; @croatian-copy checks the legend line and any titles.
- Map stays readable with 10 vehicles and 50 patients: badges and arrows small, non-interactive; patient markers stay clickable (pane order: routes < arrows < patient markers < order badges with `pointer-events: none`).
- All plan-only layers are cleared whenever the plan is not `done` (same as routes today).

## Acceptance criteria

- "Običan utorak" after a run: each route has its icon badge on the map; kombi, kombi s rampom, sanitet and the patient-driver car are distinguishable; legend and timeline show the same icons.
- For each vehicle the order badges 1..k match the order in the expanded timeline stop list.
- Arrows point from the hospital outwards on the way to the first pickup and back towards the hospital after the last pickup.
