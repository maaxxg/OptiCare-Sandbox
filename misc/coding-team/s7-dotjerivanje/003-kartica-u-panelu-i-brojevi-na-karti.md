# 003 — Patient card in the side panel; numbered patient markers on the map

**Build step:** S7 (user decision 2026-11-14: no popups on the map; labels visible on the map)

## Context

- `Map.svelte` draws patients as `L.circleMarker` (mobility colour) and mounts `PatientCard.svelte` into a Leaflet popup (`bindPopup`, `popupopen`/`popupclose`, `popupJustClosed` guard). `ui.selectedId` (`patients.svelte.ts`) opens the popup from the list.
- Labels are `Pacijent N` with N = `id` (counter, not reused until "Ukloni sve pacijente").
- After 002 the panel has "2. Pacijenti (n)" with slider, legend and a scrollable list.

## Objective

Every patient on the map shows its number, the same number as in the side panel. Clicking the map adds a patient and opens its card **in the side panel**; clicking a marker (or a list row) selects that patient and shows its card in the panel. No popups on the map.

## Scope

1. **Markers with numbers** (`Map.svelte`): replace patient `circleMarker`s with `L.marker` + `L.divIcon`: a round badge (~22 px) in the mobility colour, white 2 px ring, the patient number in bold dark text (`#111`; readable on all four mobility colours). Keep them in the `markers` pane above routes. `title` / `alt` = `Pacijent N` (Leaflet markers are keyboard-focusable; Enter selects).
   - Selected patient: thicker dark ring (`#1d4e89`) and slightly larger; only one selected at a time.
   - Markers update on mobility change and selection without being recreated (update the icon or a class).
2. **Same badge in the panel:** patient list rows and the unserved list use the same numbered badge instead of the plain dot, so map and panel match. Put the badge markup in one small shared component (e.g. `PatientBadge.svelte`) or a shared CSS class.
3. **Card in the panel:**
   - Remove all popup code from `Map.svelte` (`bindPopup`, `mount`/`unmount` of the card, `popupJustClosed`, close-button relabelling).
   - In "2. Pacijenti", directly under the heading (above the slider), show `PatientCard` for `ui.selectedId` inside a framed box, with a "Zatvori" button that sets `ui.selectedId = null`. Card fields and behaviour unchanged ("Ukloni" removes and closes).
   - Map click inside the border: add patient and select it (as today). Click on a marker: select it. Click on a list row or an unserved row: select it and pan the map to the marker only if it is outside the current view (`map.getBounds().contains`), no zoom change.
   - When the selection changes, scroll the card box into view within the panel (`scrollIntoView({ block: 'nearest' })`).
   - Esc closes the card (only when focus is not inside a select).
   - Highlight the selected row in the list (light background).
4. Remove styling that only existed for the popup (`PatientCard` width hacks, `.leaflet-popup` overrides if any).

## Non-goals / Later

- No drag to move patients, no multi-select, no hover cards on the map.
- No vehicle icons or stop numbers (004).
- No change to patient fields.

## Constraints / Caveats

- Rule 1: new text Croatian ("Zatvori", marker title "Pacijent N"); @croatian-copy checks it.
- Rule 2: labels stay invented (`Pacijent N`).
- Any input change still clears the plan exactly as today (setters already call `clearPlan()`); selecting a patient must **not** clear the plan.
- Clicking a marker must not also add a patient (stop propagation / `bubblingMouseEvents: false`).

## Acceptance criteria

- With "Običan utorak" loaded, every marker shows its number, and the number matches the list and the unserved list.
- Clicking the map adds "Pacijent N", its badge appears with N, and its card is open in the panel; no popup appears anywhere.
- Clicking another marker switches the card; "Zatvori" and Esc close it; Tab to a marker and Enter selects it.
- After a plan is shown, selecting a patient keeps the plan and routes visible.
