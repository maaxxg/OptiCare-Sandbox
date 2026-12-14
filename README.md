# OptiCare Sandbox

Getting a patient from a village in Lika to the hospital in Gospić is harder than it sounds. The county is large, sparsely populated and mountainous, many patients are elderly, some need a wheelchair or a stretcher, and the hospital can only see so many people per hour. Today a lot of this is planned by hand, one phone call at a time, and very often it ends up as one vehicle per patient.

OptiCare Sandbox is a small public web page that shows what happens when a solver plans the whole day at once. You set up the hospital, pick a fleet, drop patients on the map, press one button, and get back a plan: who rides in which vehicle, when they are picked up, when they arrive, and who could not be fitted in and why. Then you change something (one vehicle fewer, fewer appointments per hour, a stretcher patient in the far corner of the county) and run it again to see what that costs.

It was built for the **AI2MED hackathon, Challenge 20**, and it is meant to be understood by a jury in a couple of minutes, so clarity was always chosen over features.

**Live demo (hackathon deployment):** https://opticare-sandbox-699822177477.europe-west1.run.app

> The page itself is entirely in Croatian, since that is who it is for. The code, comments and this README are in English.

---

## What you can do on the page

The screen is a map of Ličko-senjska županija with its border and Opća bolnica Gospić, plus a side panel that walks you through three steps.

**1. Bolnica i vozila (hospital and vehicles)**

- Set the hospital's opening hour (6–11), closing hour (13–20) and appointments per hour (1–20).
- Choose a fleet from a fixed catalogue with plus/minus steppers (up to 10 vehicles in total):

  | Vehicle | Seats | Wheelchair | Stretcher |
  | --- | --- | --- | --- |
  | Kombi (8 sjedala) | 8 | 0 | 0 |
  | Kombi s rampom (6+1) | 6 | 1 | 0 |
  | Sanitetsko vozilo | 1 | 0 | 1 |

**2. Pacijenti (patients)**

- Click anywhere inside the county to add a patient, then fill in a short card: mobility (walks, cane, wheelchair, stretcher), department, preferred part of the day, whether they live alone, and whether they have a car (and, if so, whether they would take others along).
- Or use the slider to scatter random patients across 235 real Lika settlements.
- Or load one of the preset scenarios in one click: *Običan utorak* (an ordinary Tuesday), *Premalo vozila* (too few vehicles) and *Premalo termina* (too few appointment slots). All three use the same 25 patients, so the difference between them is purely the hospital and the fleet.

**3. Rezultat (result)**

- Routes drawn on the map along real roads, one colour per vehicle, with pickup order and direction arrows.
- A timeline per vehicle: pickups, arrival at the hospital, appointment, return.
- Three headline numbers: patients served, kilometres driven, and trips compared with one trip per patient.
- Every patient who could not be planned is listed with a plain-language reason.
- *Prikaz dana*: a playback of the whole day on an accelerated clock, with vehicles moving across the map.
- The previous result stays visible, so you can compare before and after a change.

Nothing is stored on a server. The scenario lives in your browser, and there are no accounts and no real personal data: patients are numbered, never named.

---

## How the planning works

The page calls it "AI planiranje", and what is behind that is combinatorial optimization, not machine learning. Nothing is trained, nothing is predicted, and the page is careful not to claim otherwise.

A request goes through four stages (`backend/app/planner.py`):

1. **Travel times.** The backend asks [OpenRouteService](https://openrouteservice.org/) for a road travel-time and distance matrix between the hospital and every patient. Points that are off the road network are snapped to the nearest road within 2 km, with a short walking leg added (wheelchair and stretcher patients may only be snapped up to 350 m). If ORS is unavailable, over its limit, or no key is configured, the backend falls back to a straight-line estimate (haversine × 1.3 detour factor at 60 km/h) and the page says so.
2. **Pre-filter.** Patients who cannot possibly be served are taken out early with a clear reason: there is no wheelchair or stretcher vehicle in the fleet, the place has no road, the trip is longer than the 90-minute ride limit, or the visit does not fit into the hospital's hours in the chosen part of the day.
3. **Solve.** The remaining patients go to the [Google OR-Tools](https://developers.google.com/optimization/routing) routing solver as a *pickup and delivery problem with time windows*. It handles mixed vehicle capacities (seats, wheelchair places, stretcher places), several trips per vehicle, boarding time (5 minutes, 10 if the patient lives alone), the maximum ride time, and the hospital's hourly appointment capacity. Patients who have a car and offered to take others become extra one-trip vehicles that can carry only walking or cane patients. The solver runs with a 10-second time limit.
4. **Verify.** The solver's answer is checked independently (`backend/app/verify.py`) against every hard constraint before it is returned. A plan that breaks a rule is never shown as valid.

Every patient ends up either in the plan or in the unserved list. These are the reasons a visitor can see:

| Code | What the page says (in short) |
| --- | --- |
| `no_wheelchair_vehicle` | No vehicle with a wheelchair place |
| `no_stretcher_vehicle` | No vehicle with a stretcher place |
| `not_reachable` | Too far to reach the hospital within the allowed time |
| `no_road` | No road at this location |
| `no_time_slot` | The visit does not fit into hospital hours in the chosen part of the day |
| `no_slot` | No free appointment in the chosen part of the day (own car) |
| `no_capacity` | No room in the plan with these vehicles and slots |

### Rules the project holds itself to

- Wheelchair and stretcher patients only ride in vehicles with a matching place, and never with a patient-driver.
- Every number on the page comes from the actual solution and inputs. No invented savings or percentages.
- The ORS key never reaches the browser; all external calls go through adapters with a fallback.
- The solve is bounded: at most 50 patients and 10 vehicles per scenario, a solver time limit, and a visible "Računam…" state with a timeout message.

---

## Tech stack

| Part | What |
| --- | --- |
| Frontend | SvelteKit (Svelte 5, TypeScript), built as a static site; Leaflet with CARTO Positron tiles |
| Backend | FastAPI + Pydantic, one job: take a scenario, return a plan |
| Solver | Google OR-Tools routing, in-process |
| Travel times | OpenRouteService Matrix and Directions, with an in-memory cache and a straight-line fallback |
| Geodata | Static files from OpenStreetMap, shipped with the frontend |
| Hosting | One container on Google Cloud Run: FastAPI serves the built page and the API under `/api` |

No database, no login, no GPU.

---

## Repository layout

```
frontend/            SvelteKit app: map, side panel, results, playback
  src/lib/           components (Map, PlanPanel, Timeline, ...) and helpers
  src/lib/texts.ts   all visitor-facing Croatian text in one place
backend/
  app/main.py        FastAPI app: /health, /solve, rate and body limits, static files
  app/models.py      request and response contract
  app/planner.py     travel times -> pre-filter -> solver -> verifier
  app/solver.py      OR-Tools model
  app/verify.py      independent check of the plan
  app/travel.py      OpenRouteService adapter, straight-line fallback, cache
  app/config.py      constants: catalogue, departments, limits
  tests/             pytest suite
data/                county border, hospital, settlements, preset scenarios
misc/coding-team/    task briefs and PROGRESS.md (how the project was built, step by step)
Dockerfile           one image for Cloud Run
deploy.sh            build and deploy script
```

---

## Running it locally

### Prerequisites

- Node.js 22 and npm
- Python 3.12 and [uv](https://docs.astral.sh/uv/getting-started/installation/)
- A free [CARTO basemaps key](https://carto.com/basemaps/apikey) for the map tiles
- Optionally, a free [OpenRouteService key](https://openrouteservice.org/dev/#/signup) for real road times

### Backend

```sh
cd backend
uv sync
cp .env.example .env          # optional: set ORS_API_KEY
uv run fastapi dev app/main.py
```

The API runs on `http://localhost:8000`. Without `ORS_API_KEY` everything still works, only with straight-line estimates instead of road times.

### Frontend

In a second terminal:

```sh
cd frontend
npm install
cp .env.example .env          # set VITE_CARTO_KEY
npm run dev
```

Open the address Vite prints. The dev server proxies `/api/*` to the backend on port 8000, so nothing else needs configuring. Without a CARTO key the map tiles show an error image, but the rest of the page works.

`VITE_API_URL` is optional and overrides the API base URL (default `/api`).

### Tests and checks

```sh
cd backend && uv run pytest     # solver constraints, verifier, travel fallback, request validation
cd frontend && npm run check    # svelte-check (types)
```

The tests never call OpenRouteService.

---

## API

The backend has one real endpoint. Times are minutes since midnight (Europe/Zagreb), distances are metres.

`POST /api/solve` (or `/solve` in dev)

```json
{
  "hospital": { "lat": 44.5435, "lon": 15.36214, "open_hour": 7, "close_hour": 15, "slots_per_hour": 8 },
  "vehicles": [{ "type": "kombi" }, { "type": "kombi_wc" }],
  "patients": [
    {
      "id": 1, "lat": 44.86, "lon": 15.27,
      "mobility": "walks", "department": "interna", "time_window": "morning",
      "lives_alone": true, "own_car": false, "takes_others": false, "offered_seats": 0
    }
  ]
}
```

The response contains the travel-time source (`road` or `straight_line`), one route per vehicle with its stops and road geometry, the served patients with pickup and arrival times, the unserved patients with a reason, and a summary. Unknown fields are rejected, so nothing extra (like a name) can slip into a request. See `backend/app/models.py` for the full contract.

`GET /api/health` returns `{"ok": true}`.

---

## Deploying

The `Dockerfile` builds the frontend and then runs `uvicorn` with the built page mounted as static files, so the page and the API share one origin.

```sh
gcloud config set project <your-project>
./deploy.sh
```

`deploy.sh` builds the image with Cloud Build (passing `VITE_CARTO_KEY` from `frontend/.env`) and deploys it to Cloud Run in `europe-west1` with 2 vCPU, 1 GiB and 0–1 instances, passing `ORS_API_KEY` from `backend/.env` as an environment variable.

Because the page is public, the image has a few guards switched on (they are off in dev and tests):

- 6 solves per minute per IP (HTTP 429)
- 2 solves at once; further requests wait up to 15 s, then get HTTP 503
- request bodies up to 100 kB (HTTP 413)

The CARTO key is public by design (it is sent with every tile request), so restrict it to your domain in the CARTO dashboard.

---

## Data and attribution

- County border, hospital location and settlements: © OpenStreetMap contributors, [ODbL](https://www.openstreetmap.org/copyright). The border is OSM relation 226465 clipped to land, mainland only (islands, including the Novalja part of Pag, are left out). How each file was produced is described in [`data/README.md`](data/README.md).
- Basemap tiles: © CARTO. Place names baked into the tiles appear as CARTO renders them.
- Road travel times and routes: © openrouteservice.org by HeiGIT.

---

## Limitations and open questions

This is a sandbox for a hackathon, not a dispatch system. Some things are deliberately simple:

- **One day only.** Patients carry a `day` field so a multi-day view stays possible, but it is not built.
- **All vehicles start and end at the hospital.** Starting from the five ambulance bases (Gospić, Otočac, Senj, Korenica, Novalja) is an open question.
- **Patients only travel to the hospital.** The return trip home is not planned.
- **The solver is time-limited and not deterministic**, so running the same scenario twice can give slightly different plans. The page notes this when you compare identical inputs.
- **OpenRouteService free-tier limits** (500 matrix requests a day) are fine for a one-day public demo, not for sustained traffic.

---

## How it was built

One person built this, with Claude Code and a small team of subagents (architect, developer, code reviewer and a Croatian copy checker) defined in `.claude/agents/`. The work went in eight planned steps, from "a map with a border" to "visual polish", and each step had to work end to end before the next one started. The task briefs for every step are in `misc/coding-team/`, and `misc/coding-team/PROGRESS.md` records the decisions made along the way. [`CLAUDE.md`](CLAUDE.md) is the project spec.
