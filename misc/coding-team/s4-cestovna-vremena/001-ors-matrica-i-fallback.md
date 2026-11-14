# 001 — OpenRouteService travel matrix with straight-line fallback

**Build step:** S4

## Context

`backend/app/travel.py` has a `TravelProvider` protocol and one implementation, `StraightLineTravel` (haversine × 1.3 at 60 km/h). `planner.get_travel()` always returns it. Everything downstream (pre-filter, solver, verifier, response) only reads `TravelMatrix.durations_s`, `distances_m` and `source`. The response already has `travel_time_source: "straight_line" | "road"`.

S4 makes real road times the default. One `/solve` builds one matrix: index 0 is the hospital, `i + 1` is patient `i` (max 51 points → 2 601 pairs).

OpenRouteService (ORS) free tier, as documented (the user should confirm on their account dashboard): Matrix V2 max 3 500 pairs per request, 40 requests/min, 500 requests/day. One matrix call per solve fits the size limit with room to spare.

## Objective

`POST /solve` uses road durations and distances from ORS when it can, and returns `travel_time_source: "road"`. On any ORS problem it silently falls back to the straight-line matrix and returns `"straight_line"`. The solve never fails because of ORS. A patient whose location has no road nearby is reported as unserved with a new reason, `no_road`.

## Scope

### 1. Config and key (`config.py`, `backend/.env.example`, `backend/.gitignore`)

- `ORS_API_KEY`: read from the environment. Load `backend/.env` with `python-dotenv` (`load_dotenv()` at import of `config.py`); add `python-dotenv` explicitly to `pyproject.toml`.
- Add `backend/.env.example` with `ORS_API_KEY=` and a one-line comment. Make sure `backend/.env` is gitignored.
- Constants: `ORS_BASE_URL = "https://api.openrouteservice.org"`, `ORS_PROFILE = "driving-car"`, `ORS_TIMEOUT_S = 5`, `TRAVEL_CACHE_SIZE = 128`.
- Empty or missing key → road provider is skipped; straight line is used. No error, one `INFO` log line at startup.

### 2. `OrsTravel` (`travel.py`)

- `POST {ORS_BASE_URL}/v2/matrix/{ORS_PROFILE}`, header `Authorization: <key>`, body `{"locations": [[lon, lat], …], "metrics": ["duration", "distance"], "units": "m"}`. **ORS uses `[lon, lat]` order**; our `Point` is `(lat, lon)`.
- Use `httpx` (already installed via `fastapi[standard]`; add it explicitly to `pyproject.toml`). Accept an optional `httpx.Client` in the constructor so tests can inject `httpx.MockTransport`.
- Round durations to int seconds and distances to int metres.
- Raise a single internal exception (e.g. `TravelUnavailable`) on: missing key, timeout, connection error, non-2xx (including 429 and 403), malformed JSON, wrong matrix shape, or a `null` in row/column 0 (the hospital cannot be routed).
- `null` entries that involve a patient (not the hospital): do **not** raise. Return them as `None` in the matrix (widen the type to `list[list[int | None]]` only inside `OrsTravel`'s raw result) and let the fallback wrapper handle them (below).

### 3. Fallback wrapper (`travel.py`)

`FallbackTravel(primary, fallback)` implements `TravelProvider`:

- Try `primary.matrix(points)`. On `TravelUnavailable` → log a `WARNING` with the reason (never the key) and return `fallback.matrix(points)`.
- On success, collect the matrix indexes of patients whose row or column contains `None`. Expose them as `TravelMatrix.unroutable: frozenset[int]` (new field, default empty). Fill those `None` cells with the straight-line value for that pair so the matrix stays fully numeric; these patients never reach the solver anyway.
- `get_travel()` returns `FallbackTravel(OrsTravel(...), StraightLineTravel())` when a key is set, else `StraightLineTravel()`.

### 4. Cache

- In-memory LRU keyed by the tuple of points rounded to 5 decimals, size `TRAVEL_CACHE_SIZE`, on `OrsTravel` successes only (never cache failures or fallbacks).
- Protect it with a `threading.Lock` (sync endpoints run in a thread pool).
- Result: changing only the vehicles and re-solving costs no ORS request.

### 5. Pre-filter and reasons (`planner.py`, `models.py`)

- Add `"no_road"` to `UnservedReason`.
- In `prefilter`, check `unroutable` first, before mobility: a patient in `tm.unroutable` → `no_road`.
- `not_reachable` logic is unchanged; it now uses road durations when available.
- The verifier is unchanged; it uses the same matrix the solver used.

### 6. Tests (never call ORS)

Use `httpx.MockTransport` for `OrsTravel`:

- Happy path: 3 points → `source == "road"`, ints, correct `[lon, lat]` order in the request body, `Authorization` header set.
- Fallback to straight line on: HTTP 500, HTTP 429, timeout, malformed body, `null` for the hospital, no key.
- A `null` for one patient → that patient is `no_road` in the `/solve` response; the others are planned; `source == "road"`.
- Cache: two identical `matrix()` calls → one HTTP request; a failed call is not cached.
- End to end through `planner.run` with a fake road provider → response `travel_time_source == "road"`, plan passes verification.
- Existing tests keep using the straight-line provider (make sure no test picks up a real key from a developer's `.env`; e.g. an autouse fixture that sets `ORS_API_KEY` to empty or patches `get_travel`).

### 7. `CLAUDE.md`

- Commands: backend setup step — copy `backend/.env.example` to `backend/.env` and set `ORS_API_KEY` (optional; without it the sandbox uses straight-line estimates).
- Open questions: record the documented free-tier limits (3 500 pairs, 40/min, 500/day for matrix) as the reason the patient cap stays at 50. The user confirmed the limits are acceptable: the public sandbox is hosted for one day (the hackathon), so the daily quota is enough.

## Non-goals / Later

- Page text for road vs. fallback and the `no_road` reason text (task 002).
- Road geometry on the map (task 003).
- Pair-level or persistent caching, retries, or a quota counter.
- Changing `MAX_RIDE_MIN`, speeds, or any solver logic.

## Constraints / Caveats

- **Rule 3:** every patient ends up in served or unserved; `no_road` must be covered in the pre-filter, never dropped silently.
- **Rule 4:** the verifier checks against the same matrix the solver used.
- **Rule 8:** ORS is called only from the backend, only through the adapter. The key never appears in responses, logs or the frontend. Any ORS failure falls back to straight line, and `travel_time_source` tells the page.
- **Rule 9:** the ORS call has a hard 5 s timeout; worst case a solve takes about 5 s (ORS) + 5 s (solver), well under the 20 s frontend timeout.
- Tests never call ORS.
- Do not commit.

## Acceptance criteria

- With a valid key, a solve returns `"road"` and the routes take noticeably longer than the straight-line version across Velebit and Gorski kotar.
- With no key, a wrong key, or the network off, the same request still returns a verified plan with `"straight_line"`.
- Re-solving after changing only vehicles makes no second ORS request (visible in the logs).
