# 003 — Draw routes along real roads

**Build step:** S4

## Context

After tasks 001–002 the plan is computed on road times, but `Map.svelte` still draws each route as a straight polyline through its stops (`r.stops.map(s => [s.lat, s.lon])`). Lines cut across Velebit, which contradicts the "stvarne ceste" note and looks wrong to the jury.

ORS Directions (free tier, as documented: 40 requests/min, 2 000/day, max 50 waypoints per request) returns the road geometry for an ordered list of waypoints. One call per used vehicle, at most 10 per solve.

## Objective

When the plan is road-based, each vehicle's route is drawn along the actual roads. If geometry cannot be fetched for a route, that route is drawn as today (straight segments). The solve never fails because of this.

## Scope

### Backend

- `travel.py` (or a small `geometry.py` next to it): `route_geometry(points: list[Point]) -> list[Point] | None` using `POST {ORS_BASE_URL}/v2/directions/{ORS_PROFILE}/geojson`, body `{"coordinates": [[lon, lat], …]}`. Return `features[0].geometry.coordinates` converted to `(lat, lon)`, rounded to 5 decimals. Same `httpx` client injection as `OrsTravel`, same `Authorization` header, same LRU cache and lock pattern (keyed by the rounded waypoint tuple).
- Before calling, drop consecutive duplicate waypoints (several dropoffs at the hospital are one point). If fewer than 2 remain, or more than 50, return `None` without calling.
- Any failure (timeout, non-2xx, malformed body) → `None`, `WARNING` log without the key.
- `planner.py`: only when `tm.source == "road"`, fetch geometry for each route after verification. Calls are sequential with an overall budget of 5 s (`ORS_GEOMETRY_BUDGET_S`); once spent, remaining routes get `None`.
- `models.py`: `Route.geometry: list[tuple[float, float]] | None = None` (`[lat, lon]` pairs). When `travel_time_source == "straight_line"`, always `None`.

### Frontend

- `api.ts`: `Route.geometry?: [number, number][] | null`.
- `Map.svelte`: draw `r.geometry` when present, else the existing stop polyline. Same colour, weight and pane.

### Tests (never call ORS)

- `route_geometry` with `httpx.MockTransport`: happy path converts `[lon, lat]` → `(lat, lon)`; HTTP error → `None`; consecutive duplicates removed from the request body; >50 waypoints → `None` with no request made.
- Planner with a fake road provider and a failing geometry call → response is still valid, `geometry` is `None`.
- Planner with straight-line source → no geometry call is made.

### `CLAUDE.md`

Note in the open-questions entry from task 001 that Directions is also used (up to 10 calls per solve; documented limits 40/min, 2 000/day).

## Non-goals / Later

- Turn-by-turn instructions, per-leg times from Directions, or replacing matrix times with Directions times (the plan and verification stay on the matrix).
- Splitting routes with more than 50 waypoints into several requests.
- Animating or styling routes (S7).

## Constraints / Caveats

- **Rule 6:** geometry is only a drawing; all times and kilometres shown anywhere still come from the matrix the solver and verifier used.
- **Rule 8:** Directions is called only from the backend through the adapter; the key never reaches the frontend; failure degrades to straight segments.
- **Rule 9:** worst case per solve: 5 s matrix + 5 s solver + 5 s geometry = 15 s, under the 20 s frontend timeout. Do not raise the frontend timeout.
- Response size: up to 10 geometries; keep 5-decimal rounding. Do not add simplification unless the response exceeds ~1 MB in practice.
- Do not commit.
