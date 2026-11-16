# 006 — Colours, logo contrast, focus rings, timeline axis

**Build step:** S7

## Context

- `plan.svelte.ts` `VEHICLE_COLORS` has close pairs: `#6a3d9a` / `#5f3dc4` (two purples), `#7f4f24` / `#a0522d` (two browns), and `#868e96` grey (reads as "disabled"). Colours are assigned by vehicle number, so the first 4–6 matter most. Since 004 they also colour icons, order badges and arrows.
- Colours vehicle colours must not be confused with: hospital `#d62828`, county border `#1d4e89`, mobility `#009E73`, `#56B4E9`, `#E69F00`, `#CC79A7`.
- Timeline `<summary>` text is drawn in the vehicle colour, so its contrast depends on the palette.
- Logo `lib/assets/OptiCare_Full.svg` fill `#92c18b`: 2.05:1 on white; shown at full panel width.
- Timeline axis ticks every 2 h from `open − 1` to `close`; at 6–20 that is 8 `H:00` labels on ~300 px.
- Focus: several buttons have `border: 0; background: none` (patient rows, unserved rows, presets); no consistent visible focus.

## Objective

Every vehicle is clearly distinguishable on the map and in the timeline; the logo is readable; keyboard users always see where focus is; axis labels never overlap.

## Scope

1. **Vehicle palette**, Default (user may change), in this order:
   `#6a3d9a` purple, `#0b7285` teal, `#c2255c` raspberry, `#7f4f24` brown, `#5f6b00` olive, `#2b2d42` charcoal, `#1864ab` blue, `#e8590c` orange, `#087f5b` green, `#862e9c` grape.
   All ≥ 3.5:1 on white (white numbers on order badges stay readable); the first six are in different hue families. If a colour is still confusable on the map, adjust within the same hue family and say so in the summary.
2. **Text in vehicle colours:** timeline `<summary>` and legend text in `#222`; the colour is carried by the swatch and the icon (004).
3. **Logo:** SVG fill/stroke `#92c18b` → `#3f7a38` (5.2:1), Default (user may change); render at ~200 px wide. Favicon unchanged.
4. **Focus:** one global rule: `:global(:focus-visible) { outline: 2px solid #1d4e89; outline-offset: 2px; }`. Check patient rows, unserved rows, presets, steppers, selects, sliders, playback controls, and patient markers on the map.
5. **Timeline axis:** tick step 3 h when the axis spans more than 10 h, otherwise 2 h. No overlap or clipping at the panel edges (check 7–15 and 6–20).
6. **Consistency:** preset hover border `#1d4e89`; a little more top spacing and a thin separator above steps 2 and 3 so the three steps read as blocks.

## Non-goals / Later

- No new fonts, design system, dark mode or icon library.
- No change to mobility, hospital or border colours.
- No narrow-screen layout (007).

## Constraints / Caveats

- Rule 1: no text changes expected; any visible string change goes to @croatian-copy.
- Patient-driver routes stay dashed.

## Acceptance criteria

- "Običan utorak" (4 vehicles + patient-driver): no two routes share a hue family.
- Timeline titles and legend text dark; colour shown by swatch/icon.
- Tab through the whole panel: every interactive element shows the outline.
