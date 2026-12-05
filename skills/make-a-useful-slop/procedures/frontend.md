# frontend

On-demand UI design contract and visual guardrails (module `ui`). Load ONLY when `ui` is subscribed in `.guardrails/profile`; never load for pure backend, CLI, or Light projects.

## 1. Category-First Discovery & Extraction
Check local personal taste first via `python3 <skill-dir>/tools/ui_taste.py show` (skip silently if missing/unwritable), then **lock product category + target surface first** (`workbench`, `ledger`, `reading`, `landing`, `portfolio`, `experimental`; `desktop-wide`, `side-pane-390`, `mobile`) before showing three equal paths:
- **Personal taste & extracted dossiers**: Filter built-in and saved dossiers by tags via `ui_taste.py list-packs --category <cat>`; honor `not_for` warnings so showcase drama never leaks into dense tools unless explicitly requested.
- **Built-in structural packs**: Read `<skill-dir>/resources/templates/ui-presets/manifest.json` (fallback: `$MAKEAUSEFULSLOP_HOME/templates/ui-presets/manifest.json`) and load ONLY chosen `.css` files.
- **Find or extract real references**: Never rely on prose descriptions alone—point to category-appropriate real examples/URLs or open `procedures/frontend-extract.md` to extract a reusable 4-piece style dossier (`DESIGN.md` + `theme.css` + `specimen.html` + tagged `manifest.json`) from real sites, code, or screenshots.
- **Order vs. Surprise mode**: Tools, ledgers, settings panels, and consoles default to **Standard mode**; use **Creative mode** for showcases, portfolios, or explicit user requests while keeping contrast, hit targets, and screen-1 visibility intact.

## 2. Controllable Multi-Draft Artboard (`artifacts/artboard.html`)
- Read `docs/spec/01-scope.md` for domain context; **do not write app UI source files before direction is confirmed**.
- Let the user pick desired styles/dossiers plus **draft count** (`3` balanced, `5` broad exploration, or custom count — gently note diminishing returns above `10` without blocking).
- **Prevent cross-draft homogenization**: When generating custom drafts from distinct dossiers, run each draft in an **isolated context** fed ONLY its assigned dossier + `01-scope.md`, then combine into a single annotation board via `python3 <skill-dir>/tools/ui_artboard.py --drafts-dir <dir> --out artifacts/artboard.html` (or quick-compare presets with `ui_artboard.py --out artifacts/artboard.html --extra-presets-dir ...`).
- User inspects in-canvas boxes (`like` / `tweak` / `blend` / `meh`) and returns one exported note (or short reply) to converge in max 1 tweak round.

## 3. Contract (`docs/spec/03-frontend-pack.md`, <=60 lines)
Persist the confirmed direction with 5 required sections before coding:
1. `Aesthetic Dials & Memorability`: Density / Variance / Motion + `layout_archetype` + 1 visual anchor + `Must Fold` (secondary controls folded so desktop screen 1 stays uncrowded and mobile `390px` shows real primary records).
2. `Preset / Reference Anchor`: Chosen pack/dossier IDs (plus any approved cross-draft blend decisions).
3. `Token Boundaries`: Compact light/dark token limits + 1 domain-derived color rationale + disallowed raw values.
4. `Anti-Slop List`: Countable bans (max font families, motion range, generic clones) + `Copy Voice` (no rigid word blacklists).
5. `Controlled Tension (80/20 Rule)`: Predictable baseline zones vs. agreed focal break (or Creative 60/40 + live domain graphic).
Validate with `python3 <skill-dir>/tools/ui_artboard.py --validate-pack docs/spec/03-frontend-pack.md`.

## 4. Coding, Gates & Taste Capture
- **Before writing or editing UI pages, components, or styles**: Load `procedures/frontend-craft.md` (never load during discovery or backend-only tasks).
- Static checks block unapproved raw colors/no-zoom/missing reduced-motion; runtime checks run per `docs/spec/verify-playbook.md` into `artifacts/ui-verify.json` (`verify-report.json` `0.5` compatible).
- Independent review reuses captures for UX, crowding, style drift, and AI-sounding copy (max 2 visual revision rounds). Once approved, offer to save likes/dislikes or extract/update a dossier via `ui_taste.py`.
