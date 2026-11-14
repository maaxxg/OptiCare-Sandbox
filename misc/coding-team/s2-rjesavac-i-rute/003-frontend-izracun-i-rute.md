# 003 — Frontend: solve and routes on the map

**Build step:** S2 (completes S2)

## Context

- **Backend (tasks 001–002):** `POST /solve` on port 8000. The contract is in `001-backend-temelj-i-ugovor.md` (times in minutes since midnight, reason codes, error `detail` codes). Do not change it.
- **Frontend (S1):**
  - `#lib/patients.svelte.ts` holds `patients` (`id`, `label`, `lat`, `lon`, `mobility`, `day`), `MOBILITY` labels and colours, and `ui.selectedId`.
  - `#lib/Map.svelte` draws the border, the hospital and the patient markers.
  - `#lib/PatientList.svelte` is the panel list.
  - The hospital comes from `data/bolnica.json` via `./data`.
- **What task 002 actually delivers (relevant here):**
  - Every solve takes about 5 s (the solver runs to its time limit). Only an all-unserved scenario returns instantly.
  - Patients on the same trip share the same `arrival_time`; S2 has no appointments-per-hour limit.
  - Route `start` times can be much earlier than needed (the vehicle may leave at 06:00 and wait). They are not shown in this task.
  - `no_capacity` covers both a real shortage and patients the solver did not fit within its time limit, so its text must not claim a specific cause.
  - Results can differ slightly between two runs of the same scenario. Acceptable in S2.
- **Agreed with the user:**
  - S2 has one kombi type with 8 seats. The visitor sets the count (1–10, default 2).
  - The result is cleared when the inputs change.
  - Simple "Nisu uključeni u plan" section. The timeline, headline numbers and comparison come in S5.

## Objective

The visitor sets the number of vehicles and presses "Izračunaj plan". They see a "Računam…" state, then:

- coloured straight-line routes per vehicle on the map;
- next to each patient, the vehicle and the arrival time;
- a list of patients not in the plan, each with a Croatian reason;
- a note that distances and times are straight-line estimates.

## Scope

1. **API wiring.**
   - In `vite.config.ts`, a dev `server.proxy`: `/api` → `http://localhost:8000`, with the `/api` prefix stripped.
   - The frontend calls `${import.meta.env.VITE_API_URL ?? '/api'}/solve`. Add `VITE_API_URL` to `.env.example` as optional.
   - TypeScript types in `#lib/api.ts` that mirror the contract.
2. **State** (extend the existing runnable module or add `#lib/plan.svelte.ts`).
   - Hold `vehicleCount` (default 2) and `plan` = `{ status: 'idle' | 'loading' | 'done' | 'error', result?, errorKey? }`.
   - **Clear the result** (back to `idle`) whenever a patient is added or removed, mobility changes or `vehicleCount` changes. Do this with explicit calls inside the mutation functions, not with effects. A plan that no longer matches the inputs must never stay on screen.
   - **Patient cap:** `MAX_PATIENTS = 50` and `MAX_VEHICLES = 10`, matching the backend. When the cap is reached, a map click adds nothing and shows a Croatian message, using the same mechanism as the "outside the area" message.
3. **Request.**
   - Send `hospital` (from `bolnica`), `vehicle_count`, and `patients` (`id`, `lat`, `lon`, `mobility`, `day`).
   - Use an `AbortController` with a 20 s timeout.
   - The backend rejects unknown fields (`extra="forbid"`). Build the payload explicitly from the contract fields; do not spread patient objects, because that would send `label` and cause a 422.
4. **Side panel**, in this order under the header:
   - **"Vozila":** a minus/plus control with the count and the text "Kombi s 8 sjedala". Disable minus at 1 and plus at 10.
   - **The existing "Pacijenti" section.** When the plan is `done`, each served row also shows its vehicle colour swatch, "Vozilo N" and `arrival_time` as `HH:MM`.
    - It must be clear the time is the arrival at the hospital (e.g. "Vozilo 2 · u bolnici 08:15", or a `title` tooltip). Final wording by @croatian-copy; the row must still fit 340px.
    - Show only `arrival_time`. Do not show `pickup_time` or route `start`/`end` times (timeline is S5).
   - **The button "Izračunaj plan".**
     - Disabled with 0 patients or while loading.
     - While loading it shows "Računam…", with a spinner or similar, plus a short hint that the calculation takes a few seconds (e.g. "Izračun traje nekoliko sekundi."). Do not state an exact number of seconds.
   - **Result block** (when `done`):
     - the estimate note ("Udaljenosti i vremena su procjena zračnom linijom."), shown when `travel_time_source === 'straight_line'`;
     - a vehicle legend (colour + "Vozilo N" for each vehicle in `routes`);
     - "Nisu uključeni u plan" with each patient's label and a Croatian reason.
5. **Reason and error texts.** Map codes to Croatian. Final wording is checked by @croatian-copy.

   Reasons:

   | Code | Text |
   | --- | --- |
   | `no_wheelchair_vehicle` | "Nema vozila s mjestom za invalidska kolica." |
   | `no_stretcher_vehicle` | "Nema vozila s mjestom za nosila." |
   | `not_reachable` | "Predaleko za vožnju do bolnice u dopuštenom vremenu." |
   | `no_capacity` | "Nema slobodnog mjesta u planu. Pokušajte dodati vozilo." |

   Errors:

   | Case | Text |
   | --- | --- |
   | network / backend down | "Poslužitelj za planiranje nije dostupan." |
   | timeout | "Izračun traje predugo. Pokušajte ponovno ili s manje pacijenata." |
   | 422 | "Podaci za izračun nisu ispravni." |
   | 500 `plan_verification_failed` | "Plan nije prošao provjeru pa se ne prikazuje." |
   | 500 `no_solution`, 501 `not_implemented` or any other non-200 | "Plan nije moguće izračunati." |

   The `no_capacity` text must not claim a specific cause (see Context). Any unknown reason code falls back to "Nije uključen u plan." rather than showing the code.

   Never show a raw code or an English backend message. **Never render the response `detail` or any text from the response body.** FastAPI's 422 body is English. Choose the message from the HTTP status and the known `detail` code only. Any other case falls back to "Plan nije moguće izračunati."
6. **Map.**
   - For each route, draw a polyline through its stops in order: hospital → pickups → hospital, and so on.
   - One colour per vehicle, from a fixed 10-colour palette. It must be distinct from the mobility colours, the hospital red and the border blue.
   - Draw it below the patient markers and the hospital marker. It must be non-interactive, so clicks still reach the map.
   - Remove the polylines when the plan is cleared.
7. **`CLAUDE.md`.** Add a short dev runbook: start the backend (port 8000), then `npm run dev`. Document `VITE_API_URL` as optional.

## Non-goals / Later

- A per-vehicle timeline, headline numbers (patients, km, trips) and comparison with the previous result (S5).
- Road geometry and OpenRouteService (S4). The catalogue and new patient fields (S3).
- A mock `/solve`: the backend exists. Production API URL and CORS (hosting).
- Arrows or numbering along routes, and animation (S7).
- Showing vehicle departure or pickup times; trimming the early 06:00 departures (S5, with the timeline).
- Making solves deterministic or faster (revisit in S5 for the comparison).

## Constraints / Caveats

- **Rule 1:** every new visible string is Croatian and plain, and is checked by @croatian-copy. That includes `title` and `aria-label`. No codes such as `walks` or `no_capacity` appear on the page.
- **Rule 3:** every patient is visible either with a vehicle and time, or under "Nisu uključeni u plan" with a reason. If the response is missing a patient, show the error state, not a partial plan.
- **Rule 4:** show only a 200 response. Errors never show routes.
- **Rule 6:** all times shown come from the response. Show no derived savings or percentages.
- **Rule 8:** show the estimate note whenever the source is `straight_line`.
- **Rule 9:** a visible "Računam…" state, a 20 s timeout with a message, and caps of 50 patients and 10 vehicles.
- Keep the S1 behaviour intact:
  - inside-the-area check;
  - a dismiss-click adds nothing;
  - marker clicks add nothing;
  - the card fits its popup;
  - panel rows fit 340px. The longer rows now include "Vozilo N · HH:MM", so re-check them with screenshots.
- Use `#lib/...` imports. Do not commit.

## Acceptance criteria

- With the backend running, adding patients of all four mobilities and solving gives routes on the map. Walking and cane patients get a vehicle and a time. Wheelchair and stretcher patients appear under "Nisu uključeni u plan" with the correct reason.
- Changing the vehicle count or any patient clears the routes and the times.
- With the backend stopped, the button gives the Croatian "not available" message, and the page stays usable.
- `npm run check` and `npm run build` pass, and the console is clean.
