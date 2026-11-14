# 001 — Frontend scaffold and map

**Build step:** S1

## Context

Repo is empty apart from `CLAUDE.md`, `README.md`, `.claude/`. This is the first code. Agreed with the user: npm, SvelteKit + Svelte 5 + TypeScript, `@sveltejs/adapter-static`, Leaflet, CARTO Positron basemap. No backend in S1.

## Objective

A static SvelteKit app in `frontend/` that shows one page: a full-height Leaflet map (CARTO Positron) centred on Lika, with a side panel showing only the app title. All visible text is Croatian.

## Scope

- Scaffold `frontend/` with the official `sv create` (minimal template, TypeScript). Add only what is needed: `adapter-static`, `leaflet`, `@types/leaflet`. No extra add-ons (no Tailwind, no test runner, no lint/prettier unless the template forces it).
- Client-only: `ssr = false` and `prerender = true` in the root `+layout.ts`; adapter-static with a `fallback` page is not needed (single route).
- `src/app.html`: `lang="hr"`, Croatian `<title>`.
- One map component (e.g. `src/lib/Map.svelte`): import Leaflet inside `onMount` (it touches `window`), destroy the map on unmount. Import Leaflet CSS.
- Basemap: CARTO Positron raster tiles (`https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png`).
- Initial view: roughly centred on Ličko-senjska županija at a zoom where the whole county fits (approximate centre is fine; task 002 replaces this with fit-to-border).
- Layout: map fills the main area; a side panel (fixed width, left or right) with the page title. Keep styling plain; no component library.
- Update `CLAUDE.md`: fill the **Commands** section (install, `npm run dev`, `npm run build`, `npm run check`, all run from `frontend/`), and note in **Stack** that the package manager for the frontend is npm. Adjust the repository layout section only if what exists differs.

## Non-goals / Later

- No county border, hospital marker, patients, data files in `data/` (tasks 002–003).
- No backend, no mocked `/solve`, no state persistence.
- No placeholder sections for "Bolnica i vozila" / "Rezultat".
- No tests.

## Constraints / Caveats

- **Rule 1 — the interface is Croatian and plain.** No English string may reach the page, including library defaults:
  - Zoom control: Croatian titles/aria labels (`zoomInTitle: 'Povećaj'`, `zoomOutTitle: 'Smanji'`).
  - Attribution: Croatian text, e.g. `© OpenStreetMap suradnici, © CARTO` with links to the OSM copyright page and CARTO attributions. Leaflet's attribution prefix: either remove it or keep only the plain "Leaflet" link (a proper name); no other English text.
  - Page `<title>` and any heading in Croatian.
- All page text added here (title, attribution, control labels) must be checked by @croatian-copy.
- Do not commit.

## Acceptance criteria

- `npm run build` in `frontend/` produces a static site; `npm run check` passes with no errors.
- Opening the built page shows the Positron map over Lika with Croatian zoom tooltips and Croatian attribution; no console errors.
- `CLAUDE.md` Commands section lists the real commands.
