# 03-frontend-pack — MAUS Studio

Values live in `src/studio/ui-src/kits/workshop/styles.css` (theme blocks at the top). If this page and that file disagree, the file wins.

## Aesthetic Dials & Memorability
- Mode: **Soft Plane Workbench**, official pack `maus-soft-plane`, kit `kits/workshop/`, light and dark, no skin switcher
- Look: cool blue-grey canvas, floating 20px planes, one indigo accent, amber only for "waiting on you", ink-black primary buttons
- **Must Fold**: at side-pane width everything becomes one column with project status and navigation on the first screen; JSON import/export and custom-tool editing stay behind a disclosure or modal

## Preset / Reference Anchor
- `templates/ui-presets/designs/maus-soft-plane.md`
- Structure: `adapters/ -> core/ -> kits/`, one direction only, so a kit can be swapped without touching logic

## Token Boundaries
- Surfaces: `--canvas`, `--plane`, `--plane-hi`, `--plane-sunk`; text: `--ink`, `--ink-2`, `--ink-3`
- Signals: `--accent` (`#4f54e0` light / `#8d91ff` dark), `--amber` (`#c96d0a` / `#f0a243`), `--primary`
- Radius: `--r-plane` 20px, `--r-in` 8px, `--r-content` 4px
- Disallowed: raw colors outside the theme blocks, external URLs in the built `studio.html`, `user-scalable=no`

## Anti-Slop List
- UI text is labels and short states only: no explanatory paragraphs, no placeholder examples posing as real data
- No equal KPI grids, no fake charts, no nested bordered boxes
- Motion honours `prefers-reduced-motion`
- Internal labels (`BLOCK`, `PASS`, `[KEEP]`) never reach the screen

## Controlled Tension (60/40 Creative Split)
- **60% calm**: settings, rules and tools read as plain forms
- **40% focal**: overview, artboard annotation and the city view carry the visual weight
