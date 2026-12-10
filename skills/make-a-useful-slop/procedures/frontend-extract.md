# frontend-extract

On-demand style dossier extraction for MAUS module `ui`. Load ONLY when the user asks to study a reference website, design file, codebase, or screenshot and save it as a reusable style dossier (never during routine coding or backend work).

## 1. Anti-Laziness & Copyright Boundaries
- Never retrofit generic defaults (4-box KPI grids, purple-blue gradients, soft rounded gray cards) onto a reference or fabricate measurements from memory.
- Never replace visual comparison with prose descriptions alone: always inspect the actual site, source/design file, or user screenshots and pair findings with real links or a live rendered specimen.
- **Extract grammar, never copy assets**: Strip third-party logos, proprietary illustrations, photos, licensed brand fonts, and brand copy; store raw closed-source reference screenshots only inside gitignored `artifacts/`.

## 2. Category Sourcing Map, Skeleton/Skin Split & Anti-Reference
- Lock **product category** (`workbench`, `ledger`, `reading`, `landing`, `portfolio`, `experimental`) and **surface** (`desktop-wide`, `side-pane-390`, `mobile`), plus `not_for` mismatch warnings.
- Run `python3 <skill-dir>/tools/ui_brief.py probe --category <cat>` to get category-matched galleries, search keywords, and pitfall warnings (e.g., use Dribbble/Behance only for color mood or card micro-texture, never as full-page workbench skeletons).
- **Skeleton vs. Skin & Anti-Reference**: Explicitly separate **Skeleton** (grid proportions, spacing rhythm, zone count, density) from **Skin** (60-30-10 color area balance, border/shadow grammar, type scale) and record any optional disliked **Anti-Reference**; confirm borrowing layers in 1 sentence before saving.
- **Keep the personal library uncluttered**: Gently suggest replacing an overlapping pack when a category already has 5+ saved personal dossiers; when blending drafts, keep 1 primary skeleton plus at most 1 secondary detail source.

## 3. Four Extraction Paths
1. **Connected Design Tool MCP** (Figma, Penpot, Pencil, Stitch): Query exact design tokens, typography scales, spacing/layout specs, and component trees directly instead of guessing from images.
2. **Live URL**: Open in a real browser at desktop (`1440px`) and mobile/pane (`390px`), capture views, and read computed CSS values (`background`, `surface`, `border`, `text`, `accent`, font families/sizes/weights, padding/gaps, radii, shadows). If gated by login or anti-bot verification, stop cleanly and ask the user for 1–2 screenshots.
3. **Frontend Codebase**: Audit theme CSS, design tokens, tailwind/config scales, typography rules, and flagship layout components statically (supports open-source templates or user-owned local templates without copying proprietary media).
4. **Screenshots**: Measure approximate canvas/surface/accent area balance (`60-30-10`), whitespace percentage, type-scale contrast between display/body/meta, border/shadow grammar, and explicit banned clichés; ask for 1 extra mobile or secondary-state screenshot when dynamic states are missing.

## 4. Required 4-Piece Dossier & Parity Check
Every extracted style MUST save all 4 files under `<store>/packs/<id>/` using `python3 <skill-dir>/tools/ui_taste.py save-dossier` (and snapshot project-chosen specs under `docs/design/references/` when needed):
1. `manifest.json`: `tags` (`category`, `surface`, `vibe`), `not_for`, `source_ref`, `plain_summary`, and `copy_voice`.
2. `DESIGN.md`: concise factual sections matching `Category Fit`, `Spatial & Grid Ratios`, `Typography Scale`, `Color Area & Surface`, `Component Grammar` (how controls look + what it strictly forbids), and `Signature Anchors` (1–2 structural differentiators).
3. `theme.css`: Light/Dark CSS custom properties passing WCAG contrast (`>= 4.5:1` body, `>= 3:1` muted/large), zero external URLs.
4. `specimen.html`: pure static HTML+CSS live specimen (zero `<script>`, zero `on*=` handlers, zero external URLs) rendering the real typography scale, 60-30-10 swatches, flagship layout skeleton, and primary/secondary controls.

Run `python3 <skill-dir>/tools/ui_taste.py validate-dossier <pack-dir>`, then view `specimen.html` alongside the reference source. If it collapses toward generic cards or feels interchangeable with another preset, re-extract structure before marking done.
