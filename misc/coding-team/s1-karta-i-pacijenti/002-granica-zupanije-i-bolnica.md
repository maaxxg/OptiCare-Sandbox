# 002 — County border and hospital

**Build step:** S1

## Context

Task 001 delivered `frontend/` (SvelteKit 3, Svelte 5, TS, adapter-static in `vite.config.ts`, imports via `#lib/...`). `#lib/Map.svelte` creates the Leaflet map in `onMount` with a hardcoded centre `[44.65, 15.2]`, zoom 9. Agreed with the user: border and hospital come from OpenStreetMap (ODbL); the user will visually confirm the hospital position.

## Objective

The visitor opens the page and the map is fitted to Ličko-senjska županija, with its border clearly drawn and a marker for Opća bolnica Gospić labelled in Croatian.

## Scope

1. **Border data** — `data/lika-granica.geojson` (repo root `data/`, per the layout in `CLAUDE.md`).
   - Source: OSM administrative boundary of Ličko-senjska županija (admin_level=6), fetched once (e.g. Overpass or polygons.openstreetmap.fr). This is a one-time manual data prep; no fetch script in the repo is needed.
   - The county includes the Novalja part of Pag, so expect a MultiPolygon.
   - If the OSM boundary extends over the sea, clip it to land (e.g. mapshaper `-clip` with OSM land polygons, also ODbL). Task 003 will only accept patient clicks inside this polygon, so sea must not count as inside.
   - Simplify (e.g. mapshaper) and round coordinates to 5 decimals; target well under ~150 KB. The coastline and the Pag part must still look right at county zoom.
2. **Hospital data** — `data/bolnica.json`: `{ "name": "Opća bolnica Gospić", "lat": ..., "lon": ... }` taken from the OSM hospital object (amenity=hospital) in Gospić. Do not guess; use the OSM coordinates (a point on the main building).
3. **`data/README.md`** — short: source of each file, OSM object/relation ids, date fetched, licence (ODbL, "© OpenStreetMap suradnici"), and the processing steps (clip, simplify).
4. **Loading into the frontend** — bundle the files from root `data/` via Vite imports so they work in both `npm run dev` and `npm run build` (e.g. `?raw` + `JSON.parse` for `.geojson`, or `assetsInclude`; allow `../data` in `server.fs.allow` if dev needs it). No copying into `frontend/static/`, no runtime fetch to external services.
5. **Map**
   - Draw the border as a clear outline (and at most a very light fill), non-interactive, so clicks pass to the map later.
   - Replace the hardcoded centre/zoom: fit bounds to the border with some padding on load.
   - Hospital marker: use a `divIcon` or `circleMarker` that stands out from future patient dots. Do not use the default Leaflet marker, because its image paths break under bundlers. Add a permanent or hover tooltip "Opća bolnica Gospić".
6. **Cleanup** — remove the unused `@sveltejs/adapter-auto` from `frontend/package.json` and the lockfile.
7. **`CLAUDE.md`** — update the open questions:
   - County border: record the decision (OSM, ODbL, file in `data/`).
   - Hospital location: record that it comes from OSM and is pending the user's visual confirmation. Do not mark it as resolved.

## Non-goals / Later

- No settlements file (S6).
- No patients, no click handling, no point-in-polygon (task 003).
- No mask/dimming outside the county, no max bounds, no other styling polish (S7).
- No hospital popup with capacity or other details (S3).

## Constraints / Caveats

- **Rule 1 — Croatian, plain interface.** The tooltip text and any new visible text must be Croatian and checked by @croatian-copy. The existing attribution "© OpenStreetMap suradnici, © CARTO" already covers the OSM data; do not add English attribution text.
- Use `#lib/...` imports (no `$lib`); config lives in `vite.config.ts`.
- Do not commit.

## Acceptance criteria

- On load the whole county, including the Novalja part of Pag, fills the map. The border follows the coast and does not enclose open sea.
- The hospital marker is in Gospić with the Croatian label; its coordinates come from `data/bolnica.json`.
- `npm run check` and `npm run build` pass; the built page shows the border and the marker with no console errors.
- `adapter-auto` is gone; `data/README.md` documents source and licence.
