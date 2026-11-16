# 008 — Settlement name next to each patient (optional, only if the user confirms)

**Build step:** S7

## Context

- Patients are labelled `Pacijent N`; since 003 the map shows the number N on each marker. In the panel the visitor still cannot tell where a patient lives without looking at the map.
- `data/naselja.json`: 235 mainland settlements `{ name, place, lat, lon }`; `geo.ts` has `haversineM`.

## Objective

Each patient shows the nearest settlement in the panel, e.g. "Pacijent 3 · Otočac".

## Scope

- Add `place: string` to `Patient` (frontend only), set once at creation (click or random) to the nearest settlement name (plain loop with `haversineM`). Never recompute.
- Show `{label} · {place}` in the patient list row, the patient card heading (in the panel) and the unserved list. Map badges, timeline lines and tooltips unchanged.
- Never send `place` to the backend (`buildSolveBody` uses explicit fields; keep it).

## Non-goals / Later

- No distance text, no declension ("blizu Otočca"), no geocoding service.

## Constraints / Caveats

- Rule 2: labels stay invented; a settlement name is not personal data.
- Rule 1: names are OSM `name` (Croatian); @croatian-copy checks the display format.
- Long names must not break rows: ellipsis.

## Acceptance criteria

- Clicking next to Otočac adds "Pacijent N · Otočac" in the list and card; presets show a settlement for every patient.
