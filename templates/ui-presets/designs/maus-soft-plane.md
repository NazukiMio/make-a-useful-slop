# MAUS Studio — Soft Plane Workbench

Calm tool surface for an AI coding companion: cool blue-grey canvas, floating rounded planes, one indigo accent, one amber signal, near-black primary. Source: the MAUS Studio v10 concept (the panel this plugin ships).

## Category Fit
- Workbench / control panel / settings-heavy tools, dashboards with few high-signal numbers, configuration "workshops" with live preview.
- Not for: marketing landing pages, dense data tables (>8 columns), editorial reading.

## Spatial & Grid Ratios
- Shell: 76px top bar + content; content padding 24px desktop, 16px mobile; plane gap 14px.
- Planes: radius 20px, padding 20–24px; inner controls radius 8px; content thumbnails radius 4px. Radius steps down as depth goes in (20 → 8 → 4); never nest two 20px planes.
- Overview uses a bento of planes over a glass layer; settings pages use one plane per section with a sticky section rail.
- Wide workshop pages: `1fr 320px` (main + sticky summary panel); container query at 600px flips side-by-side picker → stacked.
- Breakpoints checked at 1440 / ~1000 / 390.

## Typography Scale
- System stack (SF Pro / PingFang SC / Microsoft YaHei), mono = SF Mono.
- View title 26/600, letter-spacing -0.025em. Plane title 18/600, -0.01em. Body 14/1.5. Controls 13.5/500. Meta 13 `--ink-3`, tabular numbers everywhere a count appears.
- Max 2 weights per surface (500/600); no all-caps eyebrows.

## Color Area & Surface
- 70% canvas (vertical gradient `--canvas` → `--canvas-2`), 25% planes (`--plane`, `--plane-hi` for raised, `--plane-sunk` for wells/inputs), 5% accent.
- Indigo `--accent` (#4f54e0 / dark #8d91ff) = selection, progress, focus only. Amber (#c96d0a / dark #f0a243) = "needs attention / pending" only. Primary buttons are ink-black (`--primary`), not accent.
- Home view: three slow-drifting radial color fields (indigo / amber / teal, 40s alternate) behind frosted-glass planes (`blur(22px) saturate(1.2)`); off on other views.
- Inputs have no borders: sunk fill + 2px accent focus ring. Lines (`--line`, 7–8% ink) only as hairline separators.
- Dark theme is a first-class pair, not an inversion: planes lift by lightness, shadows become 1px inner highlights.

## Component Grammar
- Chip button (34px, radius 8, sunk hover, `scale(.97)` press); `is-primary` = ink fill; `is-ghost` = transparent.
- Segmented control with sliding thumb (`.seg.slide` + thumb element), pressed segment = `--plane-hi` + 600 weight.
- Switch 44×26, accent when on. Round icon buttons 40px. Square status dots 10px radius 3 (accent / amber / idle).
- Floating tray / dock at the bottom using `--bar-glass` + blur, `--float-shadow`.
- Tooltips via `data-tip="Title|desc"`: explanations live there, never as paragraphs beside obvious controls.
- Full-page "workshop" overlay: leaves the app shell with a staggered clear (exit ease-in-quint, ~140ms + 12ms/item), enters with ease-out-expo, state kept on return.
- Demo previews play once on pick (iteration 0.74, fill both) with a replay control; nothing loops in the periphery.

## Signature Anchors
- Floating rounded planes on a cool gradient canvas with drifting color fields behind glass on the home view.
- Ink-black primary + single indigo accent + amber "pending" signal; no other hues.
- Radius ladder 20 / 8 / 4 and borderless sunk inputs.
- Motion: ease-out `cubic-bezier(.22,1,.36,1)` 420ms in / ease-in 260ms out; overlapping view transitions, no blank frame; reduced motion keeps fades only.
- Copy voice: short concrete labels in the user's language, tips on hover/tap, advanced options folded.
