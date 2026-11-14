# 007 — Nearest-road snapping and dashed off-road access

**Build step:** S4

## Context

Currently, when a patient is placed more than ~350 m from a mapped road (common in rural areas of Ličko-senjska županija), ORS `/v2/matrix` returns `null` for that point and `prefilter` rejects the patient with `no_road`. Additionally, if `OrsTravel.route_geometry()` returns `None` (budget exhausted, timeout, or HTTP error) while `travel_time_source == "road"`, `Map.svelte` silently falls back to drawing solid straight lines between stops without telling the user.

Instead of rejecting slightly off-road patients or silently drawing solid straight lines, we can snap off-road points to the nearest road via ORS `/v2/snap`, route along real roads up to that point, and draw the remaining off-road segment from the road to the patient's pin as a dashed straight line.

## Objective

- For patients outside the default ORS matrix radius, find the nearest road point (up to a configurable radius) via ORS `/v2/snap`, route vehicles to that road point, and draw a dashed straight line from the road point to the patient's location.
- Remove the silent solid-line fallback when `route.geometry` is missing on a road-based plan: draw missing-geometry routes dashed and show a notice in the UI.

## Scope

### Backend

- `config.py`:
  - `ORS_SNAP_RADIUS_M = 2000` (max search radius for `/v2/snap`).
  - `OFFROAD_ASSISTED_MAX_M = 350` (stricter limit for `wheelchair` and `stretcher` patients who cannot walk an off-road approach).
  - `OFFROAD_SPEED_KMH = 15` (conservative speed for estimating the off-road access segment).
- `travel.py`:
  - Add `snap(self, points: list[Point], radius_m: int = config.ORS_SNAP_RADIUS_M) -> list[Point | None]` on `OrsTravel` (and expose via `FallbackTravel` if present on primary): calls `POST {ORS_BASE_URL}/v2/snap/{ORS_PROFILE}` with `{"locations": [[lon, lat], ...], "radius": radius_m}`. Returns `(lat, lon)` rounded to 5 decimals per input point, or `None` when ORS returns `null` for that point. On any HTTP/timeout/parse failure, log `WARNING` without the key and return `[None] * len(points)`.
  - Do **not** call `/v2/snap` on normal requests where `tm.unroutable` is empty (zero extra API calls in the happy path).
- `planner.py`:
  - When `tm.source == "road"` and `tm.unroutable` is non-empty, batch-snap the unroutable patient coordinates once.
  - For each snapped point: if `snapped is None`, or if the patient's mobility is `wheelchair`/`stretcher` and `haversine_m(orig, snapped) > config.OFFROAD_ASSISTED_MAX_M`, keep the patient in `unroutable` (`no_road`).
  - For accepted snapped patients, recompute the matrix using their snapped road coordinates and add the off-road access time (`round(haversine_m(orig, snapped) / offroad_speed_ms)`) and distance to matrix legs entering/leaving those patients so `solver.solve()` and `verify()` share the exact same adjusted matrix.
  - Store `road_points: dict[int, Point]` (keyed by `patient_id`) for snapped patients and attach `road_point` on `Stop` in `_to_response()`.
  - In `_attach_geometries()`, pass `[s.road_point or (s.lat, s.lon) for s in route.stops]` to `route_geometry()` so ORS Directions routes along roads to the snapped point.
- `models.py`:
  - `Stop.road_point: tuple[float, float] | None = None` (`[lat, lon]` on the nearest road when different from `(lat, lon)`).

### Frontend

- `api.ts`:
  - `Stop.road_point?: [number, number] | null`.
- `Map.svelte`:
  - Draw `r.geometry` as a solid polyline when present.
  - When `r.geometry` is missing (`null`/`undefined`), draw the fallback stop-to-stop polyline as a **dashed** line (`dashArray: '6, 8'`) instead of a solid line.
  - For each `pickup` stop with `s.road_point`, draw a dashed polyline (`dashArray: '6, 8'`) from `s.road_point` to `[s.lat, s.lon]` in the vehicle's colour, with a small circle/tooltip at `s.road_point` (e.g. `Najbliža cesta (~X m do pacijenta)`).
- `PlanPanel.svelte` & `texts.ts`:
  - When `plan.result?.travel_time_source === 'road'` and any route has `geometry == null`, show a short notice that road geometry could not be loaded for some routes and straight-line segments are shown instead.

### Tests (never call ORS)

- `test_travel.py`:
  - `OrsTravel.snap` with `httpx.MockTransport`: happy path converts `[lon, lat]` → `(lat, lon)` and preserves `None` entries; HTTP error/timeout → `[None, ...]` without leaking the API key.
- `test_planner.py`:
  - Unroutable `walks` patient within `ORS_SNAP_RADIUS_M` is snapped, included in the plan, has `road_point` set on its `pickup` stop, and off-road time is included in matrix/verification.
  - Unroutable `wheelchair` / `stretcher` patient beyond `OFFROAD_ASSISTED_MAX_M` remains unserved with `no_road`.
  - When `tm.unroutable` is empty, `snap` is never called.

## Non-goals / Later

- Snapping the hospital itself (hospital coordinates come from `data/bolnica.json` on a known road).
- Replacing ORS matrix/directions with a self-hosted routing engine.
- Detailed walking/hiking paths off-road; the off-road segment is a straight dashed line from the nearest road point to the patient pin.

## Constraints / Caveats

- **Rule 6:** `solver.py` and `verify.py` must continue to receive the exact same `durations_s` matrix (including any off-road access adjustment).
- **Rule 8:** `/v2/snap` is called only from the backend through `OrsTravel`, using the existing `ORS_API_KEY`; failures degrade cleanly to `no_road` without failing `/solve`.
- **Rule 9:** Keep the extra `/v2/snap` call within `ORS_TIMEOUT_S` and only invoke it when `unroutable` is non-empty to preserve ORS free-tier quota and stay under the 20 s frontend timeout.
- Do not commit.
