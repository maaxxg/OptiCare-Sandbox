# 007 — Usable layout on narrow screens (≥ 360 px)

**Build step:** S7

## Context

- `routes/+page.svelte`: `.layout` is a row with a fixed 340 px panel and the map at `height: 100vh`. At 360 px wide the map is ~20 px: unusable on a phone. The sandbox is public; jury members may open it on a phone.
- Since 003 the patient card lives in the side panel (no map popups); since 005 there are playback controls in "3. Rezultat".

## Objective

On a phone (360–760 px wide) the visitor sees the map on top and the panel below, can add patients by tapping the map, edit them, run and read the plan, and play the day.

## Scope

- One media query in `+page.svelte`, breakpoint `max-width: 760px` (Default, user may change):
  - `.layout` becomes a column; the page scrolls (`height: auto`).
  - Map first, height `55vh`, `min-height: 300px`; panel full width below, no own scroll, no right border.
- Patient card: on narrow screens, after a tap on the map adds or selects a patient, do **not** auto-scroll the page (the visitor may want to add more); instead show the existing map message box with "Podaci o pacijentu su ispod karte." once per page load. Default (user may change).
- The map message box gets `max-width: calc(100% - 2rem)`.
- The "scroll to result" from 002 still lands on "3. Rezultat"; while playback runs on a phone the map is above, so add no extra behaviour.
- Result tiles: stack to one column under ~400 px if their text breaks badly. Playback controls wrap without horizontal scroll.
- Leaflet: if the map renders grey after the layout change or rotation, call `map.invalidateSize()` from a `ResizeObserver` on the map container (only if needed).
- Desktop layout unchanged.

## Non-goals / Later

- No hamburger menu, bottom sheet, tabs or map/panel toggle; no touch gestures.

## Constraints / Caveats

- Rule 1: the one new string goes to @croatian-copy.

## Acceptance criteria

- Devtools at 360×740 and 390×844: map on top; tapping inside the border adds a numbered patient; the card is reachable by scrolling and editable; "Izračunaj plan" works; the result and playback controls are readable without horizontal scrolling.
- At 1440×900 nothing changes compared with 006.
