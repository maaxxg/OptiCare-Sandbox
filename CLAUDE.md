# CLAUDE.md

Project guidance for Claude Code and its subagents. This file is the spec for the sandbox; keep it short and current.

## What this project is

A public web sandbox that shows how AI planning gets rural patients to hospital. It is what the jury sees at the AI2MED hackathon (Challenge 20).

A visitor opens the page and sees a map of Ličko-senjska županija with its border and Opća bolnica Gospić. They set the hospital's capacity, pick vehicles from a catalogue, add patients, and press one button. An OR-Tools solver assigns each patient an appointment time and a vehicle, and plans the routes. The visitor changes something and runs it again to compare.

One person builds this. Polish and clarity matter more than features.

## Decisions (do not re-open without the user)

- **Area:** Ličko-senjska županija only. One hospital: Opća bolnica Gospić.
- **Horizon:** one day. The solver picks the hour and the vehicle for each patient. Keep `day` as a field in the data so a multi-day view stays possible later; do not build it.
- **AI:** the sandbox is optimization only, presented as "AI planiranje". An LLM step is optional, comes last, and nothing may depend on it.
- **Vehicles:** chosen from a fixed catalogue. Each card shows seats and wheelchair or stretcher places; the visitor sets how many of each.
- **Patients:** added by clicking the map, and generated at random with a slider across real Lika settlements.
- **Hospital capacity:** set by the visitor.
- **Travel times:** real roads through OpenRouteService, with a straight-line estimate as the fallback.
- **Hosting:** public on the internet. No database; scenario state lives in the browser.
- **No accounts, no real personal data.**

## Language (strict)

Two things MUST be in Croatian. Everything else may be in English.

1. **Communication with the user.** Every message Claude or a subagent writes to the user is in Croatian.
2. **The user interface.** Everything a visitor can read is in Croatian only: labels, buttons, tooltips, legends, empty states, loading and error messages, scenario names. No English string may reach the page, including library defaults. One accepted exception (user decision, 2026-11-14): place and country names baked into the CARTO `light_all` basemap tiles stay as CARTO renders them.

**May be English:** code, identifiers, comments, commit messages, Task Briefs, agent-to-agent messages, logs, API field names, test names, and this file.

## Stack

- **Frontend:** SvelteKit, built as a static site (client-only). Leaflet for the map.
- **Backend:** FastAPI with Pydantic. One job: take a scenario, return a plan.
- **Solver:** Google OR-Tools routing (pickup and delivery with time windows), in-process, with a time limit.
- **Travel times:** OpenRouteService matrix, called only from the backend, behind an adapter, with an in-memory cache.
- **Geodata:** static GeoJSON files for the county border and settlements, shipped with the frontend.
- **No database, no login, no GPU.**

The frontend package manager is npm; the Python package manager is `uv`. Host: Google Cloud Run (free tier), one container where FastAPI serves the built frontend and the API under `/api`.

## Repository layout (target)

```
frontend/   SvelteKit app (map, side panel, results)
backend/    FastAPI app: /solve endpoint, solver, travel-time adapters
data/       county border, settlements, vehicle catalogue, preset scenarios
misc/coding-team/<topic>/   Task Briefs written by @architect
```

## Commands

Frontend (run from `frontend/`):

- `npm install` installs dependencies.
- Setup: copy `frontend/.env.example` to `frontend/.env` and set `VITE_CARTO_KEY` (CARTO basemap key; without it the tiles show an error image). `.env` is gitignored.
- `npm run dev` starts the dev server.
- `npm run build` builds the static site into `frontend/build`.
- `npm run check` runs svelte-check (types).
- Run with the backend: start the backend first (port 8000), then `npm run dev`. The dev server proxies `/api/*` to `http://localhost:8000` (prefix stripped), so no setup is needed. `VITE_API_URL` is optional and overrides the API base URL (default `/api`); set it for a deployed build.

Backend (run from `backend/`; prerequisite: `brew install uv`):

- `uv sync` installs dependencies.
- Setup (optional): copy `backend/.env.example` to `backend/.env` and set `ORS_API_KEY` (without it, the sandbox uses straight-line estimates).
- `uv run fastapi dev app/main.py` starts the API on port 8000 (`GET /health`, `POST /solve`).
- `uv run pytest` runs the tests.

Hosting (Google Cloud Run, from the repo root):

- `Dockerfile` builds the frontend, then runs `uvicorn` on `$PORT` (8080) with `STATIC_DIR` set, so the page and `/api/*` share one origin.
- `./deploy.sh` builds the image with Cloud Build (`cloudbuild.yaml`, `VITE_CARTO_KEY` from `frontend/.env` as a build arg) and deploys it to Cloud Run in `europe-west1` (2 vCPU, 1 GiB, 0–1 instances, `ORS_API_KEY` from `backend/.env` as an env var). Prerequisites: `gcloud` logged in, a project with billing.
- Limits in the image: `SOLVE_RATE_PER_MIN=6` per IP (429), `MAX_CONCURRENT_SOLVES=2` (503 after a 15 s wait), request body ≤ 100 kB (413). Rate limiting is off by default in dev and tests.

## The screen

One page. The map stays in the middle; a side panel walks the visitor through three steps.

1. **Bolnica i vozila**
   - Hospital capacity: opening hours and appointments per hour.
   - Vehicle catalogue as compact rows per type (`kombi`, `kombi_wc`, `sanitet`) with plus and minus steppers (0–10 total).
2. **Pacijenti**
   - Click on the map to add a patient; a small card opens for their fields.
   - A slider adds random patients across Lika settlements.
   - A list of patients, coloured by mobility.
3. **Rezultat**
   - Routes on the map, one colour per vehicle.
   - A timeline per vehicle: pickups, appointment, return.
   - Unserved patients listed separately, each with a reason.
   - Three headline numbers: patients served, kilometres driven, trips compared with one trip per patient.
   - The previous result stays visible for comparison.

Preset scenarios load in one click (for example "Običan utorak", "Premalo vozila").

## Data

**Patient fields (only these):**

- location (from the map click or a settlement)
- mobility: walks, cane, wheelchair, stretcher
- time window (`any`, `morning` ≤ 12:00, `afternoon` ≥ 12:00)
- department (`department`), which sets the visit duration and latest arrival (`close − duration`): `interna` (30 min), `kirurgija` (30 min), `neurologija` (45 min), `radiologija` (20 min), `fizikalna` (60 min), `dijaliza` (240 min)
- lives alone (`lives_alone`): boarding takes 10 min instead of 5 min
- has a car, and if so whether they would take others and how many seats

**Vehicle catalogue (S3):**
- `kombi`: Kombi (8 sjedala) — 8 regular seats, 0 wheelchair, 0 stretcher
- `kombi_wc`: Kombi s rampom (6+1) — 6 regular seats, 1 wheelchair, 0 stretcher
- `sanitet`: Sanitetsko vozilo — 1 regular seat, 0 wheelchair, 1 stretcher
Patients with a car who agree to take others become extra vehicles (one trip to the hospital, up to 4 offered seats, `walks` and `cane` passengers only); own-car patients still use a hospital appointment slot.

**Hospital:** opening hour (`open_hour`, 6–11, default 7), closing hour (`close_hour`, 13–20, default 15), appointments per hour (`slots_per_hour`, 1–20, default 8), and visit durations per visit type. Vehicle operating window is derived from hospital hours: `vehicle_start = open_hour - 1 h`, `vehicle_end = close_hour`.

Vehicles start and end at the hospital in the first version; bases at other locations are an open question.

## Rules that must never be broken

1. **The interface is Croatian and plain.** No jargon, no internal codes, no English.
2. **No real personal data.** Patients have no real names; random patients use invented labels.
3. **No patient disappears silently.** Every patient is either in the plan or in the unserved list with a reason the visitor understands.
4. **Solver output is verified** against the hard constraints (seats, wheelchair and stretcher places, appointment capacity, time windows, maximum ride time) before it is shown. An invalid plan is never displayed as valid.
5. **Mobility is respected.** Wheelchair and stretcher patients only ride in vehicles with a matching place. Patients who are not independently mobile (i.e. anything other than `walks` or `cane`, user decision 2026-11-14) never ride with a patient-driver.
6. **Numbers are real.** Every number on the page comes from the actual solution and inputs. No made-up savings or percentages.
7. **No false AI claims.** The page may call this "AI planiranje"; it must not say the system learns, predicts or uses data it does not use.
8. **External calls go through adapters.** If OpenRouteService fails or is over its limit, the backend falls back to straight-line estimates and the page says so. The OpenRouteService key never reaches the frontend.
9. **The solve is bounded.** A time limit on the solver, a cap on patients and vehicles per scenario, and a visible "računam" state with a sensible timeout message.
10. **The LLM step is optional.** If it is ever added, the sandbox must work fully with it switched off.

## Build order

Build in this order; after each step there must be something that can be shown. Reference steps as `S1`–`S8`.

1. **S1:** map with the county border and the hospital; add patients by clicking.
2. **S2:** solver with one vehicle type and straight-line distances; routes on the map.
3. **S3:** vehicle catalogue, mobility rules and hospital capacity.
4. **S4:** real road travel times through OpenRouteService, with the fallback kept.
5. **S5:** timeline, unserved list and the three headline numbers.
6. **S6:** random patients and preset scenarios.
7. **S7:** visual polish and clarity pass.
8. **S8 (optional, only if time remains):** LLM step, such as "opišite pacijenta riječima" or "objasni plan".

Do not start a step before the previous one works end to end. Do not build S8 unless the user asks.

Current status, user decisions and deferred items are tracked in `misc/coding-team/PROGRESS.md`. Update it whenever a task is approved or a decision is made.

## Open questions

- OpenRouteService free-tier limits: decided. Matrix V2 allows 3 500 pairs per request, 40 requests/min, and 500 requests/day, which is why the patient cap stays at 50 (51 points = 2 601 pairs). Directions GeoJSON is also used to draw routes along roads (up to 10 calls per solve; documented limits 40 requests/min, 2 000 requests/day, max 50 waypoints per request). The user confirmed these limits are acceptable because the public sandbox is hosted for one day (the hackathon), so the daily quota is enough.
- Hosting: decided (2026-11-18), Google Cloud Run, see Commands (Hugging Face Docker Spaces are no longer free). Still to do by the user: restrict the CARTO key to the Cloud Run domain.
- County border: decided. Source is OpenStreetMap (ODbL), relation 226465 clipped to land, stored in `data/lika-granica.geojson` (see `data/README.md`). Mainland only: islands (including the Novalja part of Pag) are excluded by the user's decision.
- Hospital location: decided. Opća bolnica Gospić from OSM (way 1266766673) in `data/bolnica.json`, confirmed by the user on the map (2026-11-14).
- Whether vehicles should start from the five sanitetski bases (Gospić, Otočac, Senj, Korenica, Novalja) instead of the hospital.

## Conventions

- Prefer the smallest solution that works (YAGNI).
- Dates and times use `Europe/Zagreb`.
- Tests are high-ROI only: solver hard constraints, the unserved-with-reason guarantee, the travel-time fallback, and request validation. Tests never call OpenRouteService.
- The frontend works against a mocked `/solve` response until the backend exists.
- Do not commit. The user handles commits.

## Working with the subagents

- `@architect` plans with the user and writes Task Briefs to `misc/coding-team/<topic>/NNN-title.md`. Each brief names the build step it belongs to (`S1`–`S8`).
- `@developer` implements exactly one brief, validates, and requests review.
- `@code-reviewer` is the single reviewer; it must approve before a task is done.
- `@croatian-copy` checks all Croatian text on the page whenever a task adds or changes it.

All four talk to the user in Croatian and may talk to each other in English.
