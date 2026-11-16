# 002 — Side panel as three clear steps; empty, idle and result states

**Build step:** S7

## Context

- `CLAUDE.md` "The screen": the side panel walks the visitor through three steps: **Bolnica i vozila**, **Pacijenti**, **Rezultat**; preset scenarios load in one click.
- Today (`routes/+page.svelte`, `PlanPanel.svelte`, `PatientList.svelte`) the panel is: logo, h1, "Gotovi scenariji", "Bolnica", "Vozila (n od 10)", "Pacijenti (n)", button, "Prethodni plan", result. No step numbers, no intro, no hint why the button is disabled, nothing in the result area before the first run.
- With 25+ patients the patient list pushes the result far below the fold; the jury will not see the result after pressing the button.
- In the result, the unserved list sits under the timeline (up to 10 vehicle rows), so it is easy to miss (Rule 3).

## Objective

A first-time visitor understands in one glance what the page does and what to do next; after pressing "Izračunaj plan" they land on the result and see the numbers and who is not in the plan first.

## Scope

Panel order (top to bottom):

1. **Header** (`+page.svelte`): logo, h1 "AI planiranje prijevoza pacijenata" (unchanged), one intro sentence:
   > "Postavite bolnicu i vozila, dodajte pacijente na karti i pokrenite izračun. AI planiranje svakom pacijentu određuje vozilo i vrijeme dolaska u bolnicu te slaže rute."
2. **Gotovi scenariji** (unchanged content, stays above the steps).
3. **h2 "1. Bolnica i vozila"** with two h3 sub-blocks: "Bolnica" (hours, appointments per hour) and "Vozila (n od 10)" (steppers). Same controls as today.
4. **h2 "2. Pacijenti (n)"**: slider, add, remove all, hints, mobility legend, list. The list gets its own scroll box (`max-height` about 40vh, `overflow-y: auto`) so the panel stays short; empty state unchanged.
5. **h2 "3. Rezultat"**: the button and everything after it.
   - Under the disabled button, say why (only when not loading):
     - no vehicles: "Odaberite barem jedno vozilo."
     - no patients: "Dodajte barem jednog pacijenta."
     - both: show both lines.
   - Idle with everything ready and no previous run: "Pritisnite „Izračunaj plan” za rute, raspored vozila i brojke."
   - Loading hint: replace "Izračun traje nekoliko sekundi." with "Izračun traje desetak sekundi." (the solver always uses its 10 s limit). Default (user may change).
   - When a run finishes (`plan.status` becomes `done`), scroll the "3. Rezultat" heading into view (`scrollIntoView({ block: 'start', behavior: 'smooth' })`). Only on that transition, not on every render.
6. **Result block order:** travel-source note and missing-geometry warning → compare notes ("Prethodni izračun …", same-input note) → three tiles → **unserved list** → legend → timeline.
   - When every patient is served, show one line in place of the unserved list: "Svi pacijenti su u planu."
7. **Small text and code fixes (bundled):**
   - `Map.svelte` ORS attribution: `© openrouteservice.org by HeiGIT` → `© openrouteservice.org (HeiGIT)` (keep the link; "by" is English).
   - Add `frontend/src/routes/+error.svelte` so a client-side error never shows SvelteKit's English default: heading "Došlo je do pogreške", text "Osvježite stranicu i pokušajte ponovno."
   - `texts.ts`: `tripsText` uses `plural()` instead of duplicating the rule.
   - `PlanPanel.svelte`: indent the `{#if sum}` block correctly.
   - `backend/tests/test_planner.py`: remove the stray blank line flagged in S6 review.

All new strings go in `texts.ts` next to the existing ones.

## Non-goals / Later

- No colour, logo, spacing or mobile changes (006, 007).
- The patient card stays a map popup for now; it moves into the panel in 003 (leave room for it directly under the "2. Pacijenti" heading).
- No tabs, accordions, wizard navigation or "next step" buttons; the steps are headings on one scrolling panel.
- No change to what the result contains.

## Constraints / Caveats

- Rule 1: all new text Croatian and plain; @croatian-copy must check every new or changed string (intro, step headings, hints, "Svi pacijenti su u planu.", error page, attribution).
- Rule 3: the unserved list (or the "all served" line) must always be visible in the result without expanding anything.
- Rule 7: the intro must not say the system learns, predicts or uses data it does not use.
- Rule 9: "Računam…" state and timeout message stay as they are.
- Keep all `disabled` states while loading as today.

## Acceptance criteria

- With "Običan utorak" loaded (25 patients) and the window at 1440×900, after pressing "Izračunaj plan" the three tiles and the start of the unserved list (or "Svi pacijenti su u planu.") are on screen without manual scrolling.
- Panel headings read exactly "Gotovi scenariji", "1. Bolnica i vozila", "2. Pacijenti (n)", "3. Rezultat" (after copy review).
- `npm run check` clean; backend tests still pass.
