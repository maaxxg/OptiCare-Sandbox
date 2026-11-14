# 003 — Add patients by clicking

**Build step:** S1 (last task of S1)

## Context

- `#lib/Map.svelte` creates the Leaflet map in `onMount`. It draws the border from `./data` (`granica`, a mainland-only MultiPolygon, `interactive: false`) and the hospital as a red `circleMarker` with a permanent tooltip.
- `+page.svelte` has a 340px side panel containing only the `h1`.
- User decisions: islands are excluded, so a click on Pag counts as outside. Patient card fields in S1 are the invented label and mobility only. State lives in memory only.

## Objective

The visitor clicks inside the drawn county area, a coloured patient dot appears and a small card opens on the map to set mobility. The patient also shows in a "Pacijenti" list in the side panel, coloured the same way. Clicking outside the area adds nothing and shows a short Croatian message.

## Scope

1. **Patient model + state.** Create a runes module, e.g. `#lib/patients.svelte.ts`:
   - `Patient = { id: number; label: string; lat: number; lon: number; mobility: Mobility; day: number }`, where `Mobility = 'walks' | 'cane' | 'wheelchair' | 'stretcher'`. Set `day` to `0` and do not use it yet.
   - A `$state` array plus `addPatient(lat, lon)`, `setMobility(id, m)` and `removePatient(id)`.
   - Default mobility is `walks`.
   - Labels are `Pacijent N`. N comes from a counter that only ever increases, so labels are never reused after a delete.
   - One shared place for the mobility labels and colours. Croatian labels: "Hoda", "Hoda uz štap", "Invalidska kolica", "Nosila" (final wording per @croatian-copy). Colours are colour-blind-safe and none is red, so they never clash with the hospital: walks `#009E73`, cane `#56B4E9`, wheelchair `#E69F00`, stretcher `#CC79A7`.
2. **Inside-the-area check.** Add a small pure function in `#lib/geo.ts`: `isInside(lat, lon, geometry)` using ray casting over Polygon/MultiPolygon rings, holes included. Do not add a new dependency.
3. **Map behaviour** (`Map.svelte`; split out a helper if it gets long):
   - **Map click inside the area:** add a patient, draw its `circleMarker` in the mobility colour, and open its card.
   - **Map click outside the area:** show a brief message over the map (auto-hides after a few seconds). Proposed text: "Pacijenta možete dodati samo unutar označenog područja." Do not say "unutar Ličko-senjske županije", because Pag belongs to the county but is excluded here.
   - **Clicks on markers must not reach the map.** Set `bubblingMouseEvents: false` on the hospital marker and on patient markers. Otherwise a click on a marker also adds a patient.
   - **Clicking a patient marker** reopens its card.
   - **Markers stay in sync with state:** when mobility changes, the colour updates; when a patient is removed, its marker goes away.
4. **Patient card** (Leaflet popup):
   - Shows the label, a mobility choice (the four options) and a remove button ("Ukloni").
   - Rendering the content with a small Svelte component mounted into the popup is fine (`mount`/`unmount` from `svelte`). Unmount it when the popup closes.
5. **Side panel**, section "Pacijenti" under the `h1`:
   - A heading with the count.
   - A legend with the four colours and their labels.
   - An empty state, e.g. "Kliknite na kartu unutar označenog područja da biste dodali pacijenta."
   - The list: colour dot, label, mobility text and a remove button per row.
   - Clicking a row opens that patient's card on the map. A shared "selected patient id" in the state module is enough.

## Non-goals / Later

- Other patient fields (time window, visit type, lives alone, car): these come in S2/S3.
- Cap on patient count (S2), random patients and settlements (S6), persistence and editable labels.
- Backend, `/solve` and mock responses (S2).
- Styling polish beyond clean and readable (S7).
- No tests: `isInside` is not on the high-ROI test list, and the frontend has no test runner.

## Constraints / Caveats

- **Rule 1 (Croatian, plain interface):** all new visible text must be Croatian and checked by @croatian-copy. This covers labels, legend, empty state, message, button and `title`/`aria-label` attributes. Show no internal codes (`walks`, ids) on the page.
- **Rule 2 (no real personal data):** labels are invented (`Pacijent N`). There is no name field.
- **Rule 5 (mobility):** use exactly the four values above. Later steps depend on them.
- Use `#lib/...` imports where they resolve. The existing relative `./data` import may stay.
- Do not commit.

## Acceptance criteria

- A click inside the area adds a dot and opens its card. A click outside, on the sea or on Pag, adds nothing and shows the message. A click on the hospital or on an existing patient adds nothing.
- Changing mobility updates the colour on the map and in the list at once. Removing a patient, from the card or the list, removes it from both.
- The count and legend are correct, and the empty state shows when the list is empty.
- No English text anywhere on the page. `npm run check` and `npm run build` pass, and the console is clean.
