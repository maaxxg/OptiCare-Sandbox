# 004 — Fix overflow on patient creation, favicon, logo

**Build step:** S1 (follow-up to 003)

## Context

- The user reports that the UI looks somewhat bad: "some things overflow their container when a patient is created". There is no screenshot.
- Likely cause: in `#lib/Map.svelte`, the `PatientCard` is mounted into the popup on `popupopen`. Leaflet has already measured and sized the popup by then, so the card spills out of the bubble.
- The side panel rows in `#lib/PatientList.svelte` (dot, label, mobility, "Ukloni" in 340px) may also overflow or wrap badly.
- `/favicon.ico` returns 404. The page is client-only (`ssr = false`), so the `<link rel="icon">` in `+layout.svelte` is only injected after JS runs, and the browser requests `/favicon.ico` before that.
- The user's own assets are `src/lib/assets/favicon.svg` (the OptiCare mark) and `src/lib/assets/OptiCare_Full.svg` (the full wordmark logo).

## Objective

Creating a patient gives a card that sits fully inside its popup. Panel rows fit cleanly in the panel. The browser tab shows the OptiCare icon with no 404 in the console. The side panel header shows the OptiCare logo above a Croatian subtitle.

## Scope

1. **Reproduce first.**
   - Use headless Chrome.
   - Take screenshots of the popup right after creating a patient, at a normal desktop width (~1366×768) and at a narrower width (~1024).
   - Take screenshots of the side panel with several patients, including the longest mobility label ("Invalidska kolica") and a two-digit label ("Pacijent 12").
   - Identify every overflow you see. Do not fix only the one guessed above.
2. **Fix the popup.**
   - Make Leaflet size the popup after the card content exists. For example, call `popup.update()` right after `mount(...)`, or mount the card into an element before binding/opening the popup.
   - Set sensible popup `minWidth`/`maxWidth` so the select and "Ukloni" fit.
   - Fix card CSS: `box-sizing`, controls at `width: 100%` without exceeding the parent, and no fixed widths wider than the popup.
3. **Fix the panel rows.**
   - Rows must not overflow 340px.
   - The label and the mobility text may truncate with an ellipsis or wrap neatly.
   - The "Ukloni" button and the colour dot do not shrink or move out of line.
4. **Favicon.**
   - Move `src/lib/assets/favicon.svg` to `frontend/static/favicon.svg`.
   - Link it in `src/app.html` with `<link rel="icon" type="image/svg+xml" href="%sveltekit.assets%/favicon.svg" />`.
   - Remove the favicon import and `<svelte:head>` link from `+layout.svelte`.
   - The 404 for `/favicon.ico` must be gone. If Chrome still requests `/favicon.ico` despite the link, also add a copy at that path; an SVG served as `.ico` is not acceptable, so in that case report back instead.
5. **Logo in the panel header.**
   - Show `OptiCare_Full.svg` (imported from `#lib/assets/...`) as an `<img>` with Croatian alt text, e.g. `alt="OptiCare"`. The brand name is a proper name and is fine.
   - Keep a Croatian `h1` below it: "AI planiranje prijevoza pacijenata". The `<title>` in `app.html` stays as is.
   - Size the logo to the panel width minus padding, keeping its aspect ratio.
6. **Re-take the same screenshots after the fixes** and include before/after paths in the completion summary.

## Non-goals / Later

- No redesign, colour scheme, typography system or layout changes beyond what the fixes need (S7).
- No new features, fields or behaviour changes in patient handling.
- No mobile or responsive layout work below ~1024px.

## Constraints / Caveats

- **Rule 1 (Croatian, plain interface):** the new `h1`/subtitle and the alt text must be Croatian and checked by @croatian-copy. No English may appear in titles or aria labels.
- Keep the 003 behaviour intact:
  - A dismiss-click adds no patient.
  - The × button is labelled "Zatvori".
  - A row click reopens the card.
  - Clicks on markers add nothing.
- Use `#lib/...` imports. Do not commit.

## Acceptance criteria

- After screenshots show no content outside the popup bubble or the panel at both widths.
- The console is clean on page load: no favicon 404.
- The tab shows the OptiCare icon, and the panel header shows the logo plus the Croatian `h1`.
- `npm run check` and `npm run build` pass.
