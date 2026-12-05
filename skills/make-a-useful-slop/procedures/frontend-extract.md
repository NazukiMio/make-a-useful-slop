# frontend-extract

On-demand style dossier extraction for MAUS module `ui`. Load ONLY when the user asks to study a reference website, codebase, or screenshot and save it as a reusable style dossier (never during routine coding or backend work).

## 1. Anti-Laziness Rules
- Never retrofit generic defaults (4-box KPI grids, purple-blue gradients, soft rounded gray cards) onto a reference or fabricate measurements from memory.
- Never replace visual comparison with prose descriptions alone: always inspect the actual site, source files, or user screenshots and pair findings with real links or a live rendered specimen.
- Always filter and tag by **product category** (`workbench`, `ledger`, `reading`, `landing`, `portfolio`, `experimental`) and **surface** (`desktop-wide`, `side-pane-390`, `mobile`), plus explicit `not_for` mismatch notes.

## 2. Category-First Discovery Guide
When helping the user find references before drafting:
- Lock the target product category and viewport surface first; do not borrow an experimental marketing site for a dense configuration workbench without simplifying structure.
- Point the user to category-matched galleries and real shipped software (e.g., desktop/web app settings & UI component galleries for workbenches; curated editorial galleries for showcase/landing pages), and ask for 1–3 concrete URLs, repos, or screenshots.

## 3. Three Extraction Paths
1. **Live URL**: Open in a real browser at desktop (`1440px`) and mobile/pane (`390px`), capture views, and read computed CSS values (`background`, `surface`, `border`, `text`, `accent`, font families/sizes/weights, padding/gaps, radii, shadows). If gated by login or anti-bot verification, stop cleanly and ask the user for 1–2 screenshots.
2. **Frontend Codebase**: Audit theme CSS, design tokens, tailwind/config scales, typography rules, and flagship layout components statically.
3. **Screenshots**: Measure approximate canvas/surface/accent area balance (`60-30-10`), whitespace percentage, type-scale contrast between display/body/meta, border/shadow grammar, and explicit banned clichés.

## 4. Required 4-Piece Dossier & Parity Check
Every extracted style MUST save all 4 files under `<store>/packs/<id>/` using `python3 <skill-dir>/tools/ui_taste.py save-dossier`:
1. `manifest.json`: `tags` (`category`, `surface`, `vibe`), `not_for`, `source_ref`, `plain_summary`, and `copy_voice`.
2. `DESIGN.md`: concise factual sections matching `Category Fit`, `Spatial & Grid Ratios`, `Typography Scale`, `Color Area & Surface`, `Component Grammar` (how controls look + what it strictly forbids), and `Signature Anchors` (1–2 structural differentiators).
3. `theme.css`: Light/Dark CSS custom properties passing WCAG contrast (`>= 4.5:1` body, `>= 3:1` muted/large), zero external URLs.
4. `specimen.html`: pure static HTML+CSS live specimen (zero `<script>`, zero `on*=` handlers, zero external URLs) rendering the real typography scale, 60-30-10 swatches, flagship layout skeleton, and primary/secondary controls.

Run `python3 <skill-dir>/tools/ui_taste.py validate-dossier <pack-dir>`, then view `specimen.html` alongside the reference source. If it collapses toward generic cards or feels interchangeable with another preset, re-extract structure before marking done.
