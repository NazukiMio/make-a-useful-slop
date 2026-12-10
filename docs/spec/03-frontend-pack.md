# 03-frontend-pack — MAUS Studio (v0.8.0-beta)

## Aesthetic Dials & Memorability
- Mode: **Borderless Curated Gallery + Precision Ledger** (`mineral` "矿石账本" default skin, preserving `atelier`, `kinetic` / `kinetic-poster`, `editorial`, and `workbench` as selectable skins)
- Dials: Density `5/10` (Welcome/Gallery) / `4/10` (Editorial Prefs) | Variance `6/10` (Welcome) / `3/10` (Rules/Forms) | Motion `3/10` (`140ms-160ms`, `cubic-bezier(0.22, 1, 0.36, 1)`, `prefers-reduced-motion` compliant)
- Visual Anchor: Warm alabaster (`#f5f4f0`) & stepped graphite (`#111214`) with `10px` card radius, space-first grouping, hairline borders (`1px`), and a single editorial terracotta (`#c2410c` Light / `#f08354` Dark) primary accent budget
- **Must Fold**:
  - Collapse Welcome Functional Bento into a 1-column priority stack on `390px` side-pane, keeping Active Project status + Primary Nav tabs visible on screen 1
  - Fold JSON bundle import/export, custom-tool JSON editor, and habit quick-presets inside collapsible disclosures/drawers
  - Render Style Specimen Deck as 1 active slide at a time (`1/4`–`4/4`) rather than stacking all 4 views vertically

## Preset / Reference Anchor
- Primary aesthetic anchor: `mineral` ("矿石账本") borderless hairline ledger + curated gallery skin in `kits/kinetic-bento/`, with `atelier`, `kinetic` (`kinetic-poster` from `lab/0.8.0-beta-archive/v2-blind-test/03-beta-v2-creative`), `editorial`, and `workbench` selectable via skin switcher
- Structural references: Figma Community `AI Agent UI Kit` (`1280px` & `390px` dual layouts, rule cards, tag chips), `Settings - Modern Theme Selector` (grouped preference navigation & visual specimen cards), `Visual Studio Code Toolkit` (compact rail & 6-state rule rows)
- Architecture: MIT Independence Axiom 3-layer separation (`adapters/ -> core/ -> kits/`) allowing full UI kits or legacy palette skins to swap with zero business-logic edits

## Token Boundaries
- Colors (Light): `--ui-bg: #f5f4f0`, `--ui-surface: #ffffff`, `--ui-surface-muted: #eeece6`, `--ui-border: #dcd9d0`, `--ui-text: #18181b`, `--ui-text-muted: #575650`, `--ui-accent: #c2410c`, `--ui-accent-contrast: #ffffff`, `--ui-danger: #b42318`, `--ui-warn: #9a5200`
- Colors (Dark): `--ui-bg: #111214`, `--ui-surface: #181a1e`, `--ui-surface-muted: #21242a`, `--ui-border: #2b2f38`, `--ui-text: #f1f0ec`, `--ui-text-muted: #9da3ae`, `--ui-accent: #f08354`, `--ui-accent-contrast: #111214`, `--ui-danger: #f87171`, `--ui-warn: #f5b942`
- Domain Rationale: Quiet alabaster & stepped graphite surfaces let style card specimens, swatches, and active project rules act as the focal content while keeping semantic badges readable (`>= 5.18:1` WCAG contrast)
- Typography & Shadow Dosage: Max 2 font families (`--ui-font-display` + `--ui-font-body`) plus `--ui-font-mono` for tokens/paths; `--ui-radius: 10px` (default `atelier`, `0px` under `kinetic` skin); soft ambient card elevation in light mode, stepped lightness + subtle top edge highlight in dark mode, zero nested bordered boxes
- Disallowed: No raw `#hex`/`rgb()`/`hsl()` outside theme definitions, zero external URLs in offline `studio.html`, no `user-scalable=no`

## Anti-Slop List
- Max font families: `2` (plus monospace token readout); body/inputs `>= 14px` desktop (`>= 16px` mobile touch inputs to prevent iOS zoom)
- Motion range: `100ms-180ms` (`transform`/`opacity` only, mandatory `@media (prefers-reduced-motion: reduce)`)
- Banned clones: Zero 4-equal KPI grids, zero fake charts/sparklines, zero pastel consumer-chat gradients, zero identical layout across all tabs, zero AI chat streams
- **Copy Voice**: Direct plain-language Chinese guidance with live concrete examples; never leak internal labels (`BLOCK`, `NEEDS_DECISION`, `PASS`, `[KEEP]`) or exclamation-heavy hype

## Controlled Tension (60/40 Creative Split)
- **Baseline 60%**: Calm ink-on-paper editing surfaces in Editorial Preferences & Rejection Habits (`max-width: 760px`) and high-legibility Workbench tables for Project Rules & Tool Connectors
- **Focal Break 40%**: Asymmetric Functional Bento hub on Welcome (nav-first workspace snapshot) + interactive 4-Slide Style Specimen Deck (`Tokens`, `Workbench`, `Showcase`, `390px + DESIGN.md`)
