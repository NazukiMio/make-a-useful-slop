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

## 3. Board-First Private Template vs. Lightweight MAUS & Four Extraction Paths
- **Board-first routing**: Check `extraction_mode` in `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/ui-taste/profile.json` (`board_first` default, or `maus_light`) and detect connected write-capable design boards (Figma, Penpot, Pencil, Stitch).
  - If a write-capable board is connected and neither the user nor `extraction_mode` asks for lightweight mode, **prefer creating a private board template first** (reproducing layout skeleton, variables, and core components — never tracing raster photos/illustrations) and explicitly give the 1-line option **"不做画板版本，制作简单的 MAUS 版"** (saves quota/time). Then read exact tokens/structure back into MAUS via `save_style_pack` with `design_library_ref` (auto-linked for 1-click re-sync).
  - **Sync-from-board requests**: When updating an existing pack linked to `design_library_ref`, do NOT create a duplicate board file; read updated variables/styles directly from `design_library_ref.location` and overwrite in-place via `save_style_pack` keeping the same `id`.
  - If no write-capable board is connected or the user picks lightweight mode, extract directly into the 4-piece MAUS dossier.
1. **Connected Design Tool MCP** (Figma, Penpot, Pencil, Stitch): Query exact design tokens, typography scales, spacing/layout specs, and component trees directly instead of guessing from images.
2. **Live URL**: Open in a real browser at desktop (`1440px`) and mobile/pane (`390px`), capture views, and read computed CSS values (`background`, `surface`, `border`, `text`, `accent`, font families/sizes/weights, padding/gaps, radii, shadows). If gated by login or anti-bot verification, stop cleanly and ask the user for 1–2 screenshots.
3. **Frontend Codebase**: Audit theme CSS, design tokens, tailwind/config scales, typography rules, and flagship layout components statically (supports open-source templates or user-owned local templates without copying proprietary media).
4. **Screenshots**: Run `python3 <skill-dir>/tools/ui_ref_measure.py <image> --palette 8` (adding `--sample name=x,y,w,h` and `--box name=x,y,w,h --css-width 1440` when needed) to extract true pixel HEX colors, edge backdrop tone, WCAG contrast pairs, and logical layout ratios instead of guessing from sight; measure `60-30-10` area balance, whitespace, type-scale contrast, border/shadow grammar, and ask for 1 extra mobile or secondary-state screenshot when dynamic states are missing.

## 4. Naming & the Six-Piece Pack
- **Naming rule**: If the user names the card, use that exact name. If reproducing an existing reference site, Dribbble shot, or template, default `name` to `<Case Name> Reproducted` (and derive the slug `id` from it) — never invent unrelated poetic names. Any personal pack can be renamed later in MAUS Studio.
- Every pack ships six pieces; the Studio gallery card, the workshop style bar and the detail sheet read them directly, so a missing piece shows up as a blank or generic card:
1. `manifest.json` fields: `name`; `plain_summary` (one sentence: layout + surface + signature); `color_rationale` (why these colors fit the category, which color means what); `copy_voice` (font pairing + how the copy talks); `not_for` (2–3 mismatched uses); `anti_slop` (3–4 patterns this style refuses); `tags` (`category`, `surface`, `vibe`); `source_ref`.
2. `DESIGN.md`: concise factual sections `Category Fit`, `Spatial & Grid Ratios`, `Typography Scale`, `Color Area & Surface`, `Component Grammar` (how controls look + what it forbids), `Signature Anchors` (1–2 structural differentiators).
3. `theme.css`: `:root` + `[data-theme="dark"]` (a designed pair, not an inversion) with `--ui-bg`, `--ui-surface`, `--ui-surface-muted`, `--ui-border`, `--ui-text`, `--ui-text-muted`, `--ui-accent`, `--ui-accent-contrast` passing WCAG (`>= 4.5:1` body, `>= 3:1` muted/large), zero external URLs.
4. `specimen.html`: self-contained static HTML+CSS (inline `<style>` only, NEVER `<link rel="stylesheet">`, zero `<script>`, zero `on*=` handlers, zero external URLs). Wrap the hero in `<section data-slide="showcase">` laid out for a 1024×1024 stage: real domain content (not lorem, not 4 fake KPIs) showing the type scale, the signature layout, primary/secondary controls and the palette in use.
5. `art.svg`: the gallery cover. Square `viewBox="0 0 400 400"`, an abstract poster composition in the style's own palette and signature shapes (one giant glyph or numeral at most; no UI screenshots, no names, no photos). Keep the top-left and bottom-left ~25% quiet: Studio overlays the category tag and the pack name there, in the theme's ink. Allowed: shapes, gradients, blur/shadow filters, `<text>`. Refused: `<script>`, `<image>`, `<use>`, `<foreignObject>`, links, `on*=`, external `url()`; ≤ 40 000 chars.
6. `art-dark.svg`: the same composition for the dark theme (dark quiet corners so the light name stays readable).
- Save via the MCP tool `save_style_pack` (`art_svg`, `art_dark_svg`, `color_rationale`, `anti_slop` included; works without a project or shell), or `python3 <skill-dir>/tools/ui_taste.py save-dossier --art art.svg --art-dark art-dark.svg ...` into `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/ui-taste/packs/<id>/`; snapshot project-chosen specs under `docs/design/references/` when needed.

## 5. Render Check Before Done
- Run `python3 <skill-dir>/tools/ui_taste.py validate-dossier <pack-dir>`; it must report `valid: true` with no cover warning.
- Open the specimen at 1024px and both art files in a real browser (light and dark), and look at them as a 3-across gallery card: the cover must read as this style at 120px wide, nothing may collide with the tag/name corners, and the specimen must not fall back to generic cards.
- Compare side by side with the reference source; if the pack feels interchangeable with another preset, re-extract structure before marking done.
