# 03-frontend-pack — MAUS Studio (v0.8.0-beta)

## Aesthetic Dials & Memorability
- Mode: **Creative mode** (`kinetic-poster` ink-and-paper material system across 4 page-matched layout archetypes: Functional Bento Welcome, Gallery + 4-Slide Specimen Deck, Editorial Prefs & Habits, Dense Workbench Rules & Tools)
- Dials: Density `6/10` (Workbench/Tools) / `4/10` (Editorial Prefs) | Variance `8/10` (Welcome Bento) / `3/10` (Rules/Forms) | Motion `4/10` (`100ms-180ms`, `prefers-reduced-motion` compliant)
- Visual Anchor: Warm unbleached paper (`#f6f4ec`) & printer's ink (`#141413`) with `0px` sharp geometry, stark ink borders, and vermilion (Light) / chartreuse (Dark) focal cues
- **Must Fold**:
  - Collapse Welcome Functional Bento into a 1-column priority stack on `390px` side-pane, keeping Active Project status + Primary Nav tabs visible on screen 1
  - Fold JSON bundle import/export, custom-tool JSON editor, and habit quick-presets inside collapsible disclosures/drawers
  - Render Style Specimen Deck as 1 active slide at a time (`1/4`–`4/4`) rather than stacking all 4 views vertically

## Preset / Reference Anchor
- Primary aesthetic anchor: `kinetic-poster` (`lab/0.8.0-beta-archive/v2-blind-test/03-beta-v2-creative`) packaged as decoupled default kit `kits/kinetic-bento/`
- Structural references: Figma Community `AI Agent UI Kit` (`1280px` & `390px` dual layouts, rule cards, tag chips), `Settings - Modern Theme Selector` (grouped preference navigation & visual specimen cards), `Visual Studio Code Toolkit` (compact rail & 6-state rule rows)
- Architecture: MIT Independence Axiom 3-layer separation (`adapters/ -> core/ -> kits/`) allowing full UI kits or legacy palette skins to swap with zero business-logic edits

## Token Boundaries
- Colors (Light): `--ui-bg: #f6f4ec`, `--ui-surface: #ffffff`, `--ui-surface-muted: #ebe6d7`, `--ui-border: #141413`, `--ui-text: #141413`, `--ui-text-muted: #4b4942`, `--ui-accent: #d9381e`, `--ui-accent-contrast: #fffdf7`, `--ui-danger: #b41818`, `--ui-warn: #994f00`
- Colors (Dark): `--ui-bg: #111110`, `--ui-surface: #1b1b18`, `--ui-surface-muted: #262520`, `--ui-border: #e8e3d3`, `--ui-text: #f6f4ec`, `--ui-text-muted: #beb8a6`, `--ui-accent: #c8f135`, `--ui-accent-contrast: #111110`, `--ui-danger: #ff6b6b`, `--ui-warn: #f5b942`
- Domain Rationale: Tactile paper-and-ink contrast eliminates generic SaaS template feel while giving sealed locks, contrast badges, and habit rules razor-sharp legibility
- Typography & Shadow Dosage: Max 2 font families (`--ui-font-display` + `--ui-font-body`) plus `--ui-font-mono` for tokens/paths; `--ui-radius: 0px`; hard shadow `4px 4px 0` strictly on Welcome Bento tiles & hero specimens, dropping to `0` or `2px 2px 0` on dense forms, rule rows, and `<=480px` panes
- Disallowed: No raw `#hex`/`rgb()`/`hsl()` outside theme definitions, zero external URLs in offline `studio.html`, no `user-scalable=no`

## Anti-Slop List
- Max font families: `2` (plus monospace token readout); body/inputs `>= 14px` desktop (`>= 16px` mobile touch inputs to prevent iOS zoom)
- Motion range: `100ms-180ms` (`transform`/`opacity` only, mandatory `@media (prefers-reduced-motion: reduce)`)
- Banned clones: Zero 4-equal KPI grids, zero fake charts/sparklines, zero pastel consumer-chat gradients, zero identical layout across all tabs, zero AI chat streams
- **Copy Voice**: Direct plain-language Chinese guidance with live concrete examples; never leak internal labels (`BLOCK`, `NEEDS_DECISION`, `PASS`, `[KEEP]`) or exclamation-heavy hype

## Controlled Tension (60/40 Creative Split)
- **Baseline 60%**: Calm ink-on-paper editing surfaces in Editorial Preferences & Rejection Habits (`max-width: 760px`) and high-legibility Workbench tables for Project Rules & Tool Connectors
- **Focal Break 40%**: Asymmetric Functional Bento hub on Welcome (nav-first workspace snapshot) + interactive 4-Slide Style Specimen Deck (`Tokens`, `Workbench`, `Showcase`, `390px + DESIGN.md`)
