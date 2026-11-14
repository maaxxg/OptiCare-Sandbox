# 003 — Compare with the previous result

**Build step:** S5

## Context

`plan.svelte.ts` wipes `plan.result` on every input change (`clearPlan`) and at the start of `runPlan`. Nothing survives for comparison. The headline numbers come from `summary` (brief 001).

The solver is time-bound and not deterministic, so the same scenario can give slightly different numbers.

## Objective

After a second run, the visitor sees the previous result's three numbers next to the current ones and can tell at a glance whether the change helped.

## Scope

- `plan.svelte.ts`: add `previous` state that holds the last successful result's:
  - `summary`
  - `travel_time_source`
  - vehicle count
  - patient count
  - an input fingerprint (the JSON of the request body)
- Updating `previous`:
  - When a new result arrives successfully, the old current result (if any, or the one that was cleared by an input change) becomes `previous`.
  - Errors and cancelled runs do not change `previous`.
  - Previous is kept in memory only, not across a page reload.
- **Default (user may change): numbers only.** The map shows only the current routes.
- Display:
  - Under each headline tile, a small line: `prije: 15 od 20`, `prije: 380 km`, `prije: 9 vožnji`.
  - Above the tiles, a context line: `Prethodni izračun: 20 pacijenata, 3 vozila.`
  - When there is no current result (the visitor changed something), show a compact `Prethodni plan` block with the same three numbers, so the visitor knows what they will compare against.
- When the fingerprint of the new run equals that of `previous`, show the note: `Isti podaci kao u prethodnom izračunu. Male razlike moguće su jer se plan traži u ograničenom vremenu.` **Default (user may change).**
- If `travel_time_source` differs between the two results, add `(prethodno procijenjeno zračnom linijom)` or `(prethodno po cestama)` to the km line, so km are not compared silently across sources.
- All strings above are proposals; @croatian-copy checks them.

## Non-goals / Later

- Showing the previous routes on the map, or a side-by-side timeline.
- More than one previous result, or a history.
- Persisting across reloads (localStorage).
- Making the solver deterministic.

## Constraints / Caveats

- Rule 6: "prije" numbers are the actual previous summary, unchanged. No computed percentages or "ušteda".
- Rule 1: Croatian only.
- Do not keep a stale current result on screen after an input change; only the clearly labelled previous block may remain.

## Acceptance criteria

- First run: no comparison is shown.
- Run, change the vehicle count, run again: both sets of numbers are visible and correctly labelled.
- Run twice without changes: the "isti podaci" note appears.
