# Progress

Status of the build order from `CLAUDE.md`, the user's decisions, and items deferred to later steps. Update this file whenever a task is approved or a decision is made.

Last updated: 2026-11-14

## Build order status

| Step | Topic | Status | Briefs |
| --- | --- | --- | --- |
| S1 | Map, county border, hospital, add patients by click | Done | `s1-karta-i-pacijenti/001`–`004` |
| S2 | Solver (one vehicle type, straight-line), routes on the map | Done | `s2-rjesavac-i-rute/001`–`003` |
| S3 | Vehicle catalogue, mobility rules, hospital capacity | Done (hospital capacity as a constant; visitor setting moved to S4/004) | `s3-katalog-i-kapaciteti/001`–`003` |
| S4 | Real road travel times (OpenRouteService), fallback kept; hospital capacity UI; patient fields; own transport and patient-drivers; nearest-road snapping; in-solver hourly capacity | Done | `s4-cestovna-vremena/001`–`008` |
| S5 | Timeline, unserved list, three headline numbers, compare with previous | Not started | — |
| S6 | Random patients, preset scenarios | Not started | — |
| S7 | Visual polish and clarity pass | Not started | — |
| S8 | Optional LLM step (only if the user asks) | Not planned | — |

Next: plan and implement S5 (timeline, unserved list, three headline numbers, compare with previous).

## Done

### S1 — `misc/coding-team/s1-karta-i-pacijenti/`

- 001 SvelteKit (static, Svelte 5, TS), Leaflet, CARTO Positron basemap, Croatian controls.
- 002 County border from OSM (relation 226465, clipped to land, mainland only) in `data/lika-granica.geojson`; hospital from OSM (way 1266766673) in `data/bolnica.json`; fit to county.
- 003 Add patients by clicking inside the border; card with mobility; list with colours, legend, remove.
- 004 Popup overflow fix, OptiCare favicon and logo.

### S2 — `misc/coding-team/s2-rjesavac-i-rute/`

- 001 Backend (`uv`, FastAPI): `/health`, `/solve` request/response contract (in the brief), validation, caps.
- 002 Straight-line travel adapter, OR-Tools pickup-and-delivery solver (multi-trip), independent plan verification, unserved reasons. Solve takes about 5 s.
- 003 Frontend: vehicle count stepper, "Izračunaj plan" with "Računam…", routes on the map, vehicle and arrival per patient, unserved list with Croatian reasons, result clears on any change.

## User decisions

- 2026-11-14 Accepted all S1 recommendations (OSM border, CARTO Positron, npm, minimal patient card).
- 2026-11-14 CARTO basemaps need a key: `VITE_CARTO_KEY` in `frontend/.env` (public by design).
- 2026-11-14 County border is mainland only; islands (including Novalja on Pag) excluded.
- 2026-11-14 Keep CARTO `light_all` labels; English names baked into tiles are an accepted exception.
- 2026-11-14 Hospital location confirmed on the map.
- 2026-11-14 Full visual polish waits for S7.
- 2026-11-14 S2: accepted all recommendations (P1–P12): `uv`; Vite proxy; one "kombi" with 8 seats, 1–10 vehicles; wheelchair and stretcher patients unserved until S3; no new patient fields; patients ride only to the hospital; hospital 07:00–15:00, vehicles 06:00–15:00, 5 min boarding, max ride 90 min; caps 50 patients and 10 vehicles; 5 s solver limit; 20 s frontend timeout.
- 2026-11-14 Straight-line speed 60 km/h (detour factor 1.3), max ride stays 90 min.
- 2026-11-14 Road travel times stay in S4 (not pulled into S2).
- 2026-11-14 After S2, plan S3–S7 in one go; S8 only on request.
- 2026-11-14 S3 done and committed by the user.
- 2026-11-14 S4: ORS free-tier limits accepted; the public sandbox is hosted for one day. Defaults in the S4 briefs: `driving-car` profile, `no_road` reason for points without a road, road geometry on the map, one fallback message for every ORS failure.
- 2026-11-14 S4: `frontend/.env.example` was deleted by mistake; restore it (in 002).
- 2026-11-14 S4 scope extended: visitor-set hospital hours (open 6–11, close 13–20) and slots per hour (1–20), whole hospital.
- 2026-11-14 S4: department (zavod) sets visit duration from a fixed list; patient must arrive by close − duration. Time window: bilo kada / prijepodne / poslijepodne (split at 12:00). Lives alone → 10 min boarding instead of 5.
- 2026-11-14 S4: own car without passengers → "dolazi sam" (uses a slot, counts as served, no vehicle). Patient-driver may carry `walks` and `cane` patients (this defines "independently mobile" for Rule 5).
- 2026-11-14 Solver time limit raised from 5 s to 10 s (`SOLVER_TIME_LIMIT_S = 10`, frontend `TIMEOUT_MS = 30_000`).

## Deferred items

- **S3:** appointments-per-hour capacity at the hospital (with verification); patients who arrive on one trip currently share one arrival time.
- **S5:** vehicles may leave at 06:00 and wait before the first pickup (show or trim early departures on the timeline); the solver is time-bound and not deterministic, so the same scenario can give slightly different results (matters for compare); `no_capacity` lumps capacity shortage with heuristic misses.
- **S7:** some vehicle colours are close (two purples, two browns); the light green logo has low contrast on white.
- **Hosting (open question in `CLAUDE.md`):** production run command instead of `fastapi dev`; rate-limit `/solve`; request body size limit; restrict the CARTO key to the production domain and set `VITE_CARTO_KEY` (and `VITE_API_URL`) at build time.
