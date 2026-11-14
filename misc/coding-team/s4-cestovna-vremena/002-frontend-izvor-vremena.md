# 002 — Frontend: travel-time source note, `no_road` reason, ORS attribution

**Build step:** S4

## Context

After task 001 the backend returns `travel_time_source: "road"` when ORS worked and `"straight_line"` when it fell back (or no key is set). It also adds a new unserved reason, `no_road`, for patients placed where no road can be found.

Today `PlanPanel.svelte` shows a grey note only for `"straight_line"`: "Udaljenosti i vrijeme vožnje procijenjeni su zračnom linijom, ne stvarnim cestama." Nothing is shown for `"road"`. `REASON_TEXT` in `texts.ts` has no entry for `no_road` (it would show the generic fallback).

## Objective

The visitor always knows which travel times the plan is based on:

- **Road:** a short, calm note that times come from real roads.
- **Fallback:** a visible (warning-styled, not error-styled) note that road data was not available and times are straight-line estimates. The plan is still shown.
- A patient with `no_road` shows a plain Croatian reason telling the visitor what to do.

## Scope

- `api.ts`: add `'no_road'` to `UnservedReason`.
- `texts.ts`:
  - `REASON_TEXT.no_road` — suggested: "Na ovom mjestu nema ceste. Postavite pacijenta bliže cesti ili naselju."
  - Move the two source notes here, suggested:
    - road: "Vrijeme vožnje izračunato je po stvarnim cestama."
    - straight line: "Podaci o cestama trenutačno nisu dostupni, pa su udaljenosti i vrijeme vožnje procijenjeni zračnom linijom."
- `PlanPanel.svelte`: render the matching note for both sources. Fallback note uses a warning style (amber background/border, same shape as `.error` but clearly not an error). Road note keeps the existing `.note` style.
- Restore `frontend/.env.example` (deleted by mistake in S3) with `VITE_CARTO_KEY=` and the optional `VITE_API_URL=`, matching what `CLAUDE.md` describes. Check it is not gitignored.
- `Map.svelte`: when the current result is `"road"`, add ORS attribution to the attribution control ("© openrouteservice.org by HeiGIT"; keep the link to https://openrouteservice.org). Remove it when the result clears or is straight-line. OSM is already credited by the basemap attribution.

## Non-goals / Later

- Road geometry on the map (task 003).
- Telling the visitor *why* ORS failed (quota, timeout, no key). One message covers all.
- Any styling beyond the two notes (S7).

## Constraints / Caveats

- **Rule 1 / Language:** all new text is Croatian and plain; no "ORS", "API", "matrica" or other jargon in the notes. The attribution line is a credit, not UI copy, and stays as the provider requires. All new text must be checked by @croatian-copy.
- **Rule 6 / Rule 7:** the note must reflect the actual `travel_time_source` of the shown result; never claim road times for a straight-line result.
- **Rule 8:** the page must say when the fallback was used.
- Do not commit.
