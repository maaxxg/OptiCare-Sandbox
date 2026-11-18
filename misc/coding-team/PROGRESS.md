# Progress

Status of the build order from `CLAUDE.md`, the user's decisions, and items deferred to later steps. Update this file whenever a task is approved or a decision is made.

Last updated: 2026-11-18

## Build order status

| Step | Topic | Status | Briefs |
| --- | --- | --- | --- |
| S1 | Map, county border, hospital, add patients by click | Done | `s1-karta-i-pacijenti/001`–`004` |
| S2 | Solver (one vehicle type, straight-line), routes on the map | Done | `s2-rjesavac-i-rute/001`–`003` |
| S3 | Vehicle catalogue, mobility rules, hospital capacity | Done (hospital capacity as a constant; visitor setting moved to S4/004) | `s3-katalog-i-kapaciteti/001`–`003` |
| S4 | Real road travel times (OpenRouteService), fallback kept; hospital capacity UI; patient fields; own transport and patient-drivers; nearest-road snapping; in-solver hourly capacity | Done | `s4-cestovna-vremena/001`–`008` |
| S5 | Timeline, unserved list, three headline numbers, compare with previous | Done (not yet checked visually in a browser) | `s5-rezultat/001`–`003` |
| S6 | Random patients, preset scenarios | Done (not yet checked visually in a browser) | `s6-scenariji/001`–`002` |
| S7 | Visual polish and clarity pass (+ user requests: map labels, card in sidebar, vehicle icons, pickup order, "Prikaz dana" playback) | Done (not yet checked visually in a browser or on a phone) | `s7-dotjerivanje/001`–`008` |
| S8 | Optional LLM step (only if the user asks) | Not planned | — |

Next: user checks S5 in the browser and commits; S6 in progress: 001 (235 OSM settlements in `data/naselja.json`, random-patient slider, remove all) approved, copy OK. 002 (presets in `data/scenariji.json`, seed 12345, 25 patients) approved, copy fixes applied.

S5+S6 committed and pushed (5640d86) at the user's request. S7 progress: 001 (generator avoids impossible department/time-window combos; preset seed 12345 → 1, Običan utorak 25/25 straight-line) approved. 002 (panel in three numbered steps, hints, scroll to result, unserved after tiles, Croatian error page, ORS attribution) approved, copy fixes applied. 003 (numbered patient badges on map and in lists, patient card in the sidebar, popups removed) approved after one fix round. 004 (vehicle icons, pickup-order badges, direction arrows) approved, copy fixes applied; nit for 006: timeline `summary {display:flex}` may hide the disclosure triangle in Safari. 005 ("Prikaz dana" playback; backend `Stop.depart_time`, 111 tests) approved, copy fixes applied ("Pauziraj", "Pacijenti u bolnici: X od Y"). 006 (new 10-colour palette, logo #3f7a38 at 200 px, global focus outline, 3 h axis ticks for long days, Safari disclosure fix, step spacing) approved. 007 (narrow layout ≤ 760 px: map on top, panel below, one-time hint, no auto-scroll after a map tap) approved; not checked on a phone. 008 (nearest settlement next to the patient label in the panel, frontend only) approved.

S7 committed and pushed at the user's request (browser walkthrough still pending). Next: user browser walkthrough of S5–S7 (desktop and phone width). S8 only if the user asks; hosting is still open. (008 optional). Browser walkthrough by the user after 005 and after 007.

S5 progress: 001 (headline numbers, unserved list, `no_capacity` reworded) approved by @code-reviewer, copy corrections from @croatian-copy applied. 002 (vehicle timeline, departure trimmed before verify) approved, copy fixes applied (axis labels `H:00`); not yet checked visually in a browser (14-hour axis at 340 px). 003 (compare with previous: "prije" lines, "Prethodni plan" block, same-input note) approved, copy fixes applied.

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
- 2026-11-14 S5: accepted all architect defaults (decisions 1–12 in the S5 briefs): km only for hospital vehicles; trips shown as "N vožnji umjesto M" (own cars count as one trip each), no km comparison; timeline as bars on a shared hour axis plus expandable stop list; appointment = arrival + department duration; return = vehicle back at hospital; backend trims departure to just before first pickup; compare shows previous numbers only, kept in a "Prethodni plan" block while inputs change; note when inputs are identical, solver stays non-deterministic; `no_capacity` reworded, no new code.
- 2026-11-14 S6: accepted all architect defaults (decisions 1–11 in the S6 briefs): OSM town/village nodes (mainland) as settlements, towns weighted 5x, ~250 m jitter; random mix constants as proposed; slider adds up to 50, "Ukloni sve pacijente" without confirm; no settlement name next to patient (maybe S7); three presets on the same 25 seeded patients ("Običan utorak", "Premalo vozila", "Premalo termina"); loading replaces patients without asking and does not auto-run.
- 2026-11-14 S7: user asked for patient labels on map markers, patient card in the sidebar instead of a popup, vehicle icons, visible pickup order, and a "play the day" animation with an accelerated clock. Accepted all architect defaults (decisions 1–18 in the S7 briefs), including the small backend addition `depart_time` per stop, Lucide icon paths (no package), darker logo `#3f7a38`, new palette, phone layout below 760 px, settlement name as optional 008.
- 2026-11-18 Hosting: Google Cloud Run (free tier; first choice Hugging Face Spaces dropped because Docker Spaces now need PRO). `deploy.sh` + `cloudbuild.yaml`. One image: FastAPI serves the built frontend and `/api`; uvicorn production command; per-IP rate limit 6/min on `/solve`, 2 concurrent solves, 100 kB body limit; new Croatian error text for 429. Done directly in the main session (no brief). Deployed 2026-11-18 to https://opticare-sandbox-699822177477.europe-west1.run.app (project `opticare-515117`); no `ORS_API_KEY` yet, so straight-line estimates.
- 2026-11-14 Solver time limit raised from 5 s to 10 s (`SOLVER_TIME_LIMIT_S = 10`, frontend `TIMEOUT_MS = 30_000`).

## Deferred items

- **S3:** appointments-per-hour capacity at the hospital (with verification); patients who arrive on one trip currently share one arrival time.
- **S5:** vehicles may leave at 06:00 and wait before the first pickup (show or trim early departures on the timeline); the solver is time-bound and not deterministic, so the same scenario can give slightly different results (matters for compare); `no_capacity` lumps capacity shortage with heuristic misses.
- **S7:** the random generator can create impossible combinations (e.g. `dijaliza` 240 min with afternoon window when the hospital closes at 15:00 → `no_time_slot`); "Običan utorak" therefore serves 23 of 25 (default taken when the user said "kreni dalje": make the generator avoid impossible combos); optional settlement name next to patient label; `tripsText` duplicates `plural`.
- **S7:** some vehicle colours are close (two purples, two browns); the light green logo has low contrast on white.
- **Hosting:** done in code (see `Dockerfile`). Deployed. Remaining: add `ORS_API_KEY` (backend/.env, then `./deploy.sh`), restrict the CARTO key to the Cloud Run domain, set a billing budget alert.
