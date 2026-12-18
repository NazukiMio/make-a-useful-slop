# ui-anti-slop-taste (Optional Anti-AI-Template Aesthetic Pack)

**Optional module — OFF by default for strong multimodal models.** Load ONLY when:
- Working with a weaker or open-weight model that tends to produce generic template UIs, OR
- The user explicitly asks to remove "AI-template sameness" or tighten visual/motion/copy craft.

Do not force these micro-rules onto strong multimodal models during exploratory prototyping.

## 1. Layout & Anti-Template Discipline
- Break away from reflexive 50/50 text-left/image-right hero splits and uniform card walls mirroring top navigation.
- Keep `<= 3` vertical alignment anchor lines; avoid card-in-card nesting, double dividers, and 3+ consecutive identical section patterns.
- Reserve the primary CTA accent strictly for the page's sole primary action (neutral ink/graphite for static meters and read-only counts; mute mock buttons inside miniature previews; hide 0-selected floating docks).
- Derive 5-axis tone (`Energy`, `Finish`, `Density`, `Weight`, `Tone`) from product evidence — never flatten dark, loud, raw, playful, or high-density briefs into quiet beige whitespace.

## 2. Typography, CJK Craft & Realistic Data
- Cap font families `<= 2`; use `font-variant-numeric: tabular-nums` on numbers, dates, and tables.
- CJK legibility: use `14–16px` product body (`16–18px` reading) at `1.6–1.75` line-height, and `1.2–1.35` on multi-line CJK headings; use `min-height >= 40px`, `height: auto`, `line-height >= 1.5` on `<select>`/`<input>` so strokes never clip; keep compound units tight (`1,310°C`) and wrap `number + unit` pairs (`38 秒`) with `nowrap`.
- Ban template numbers (`1,000`, `+10%`, `2 hours ago`, `Sample Title`, `Learn More`); use irregular realistic domain metrics and concrete action verbs.

## 3. Motion Craft & 6 Production Pitfalls
- Lead with native CSS `@keyframes`/`transition` + tuned `cubic-bezier` (exits 30–40% faster than entries, transitions `< 400ms`, feedback within `100ms`).
- Guard 6 motion bugs: (1) cross-aspect containers use uniform `scale` + `clip-path`, never non-uniform `scale(sx, sy)`; (2) collapsible sidebars fade/translate fixed-width inner content instead of squishing text; (3) overlay closes use interruptible `transitionend` + fallback; (4) modals lock background scroll, close on `Escape`, and restore focus; (5) `@media (prefers-reduced-motion: reduce)` zeros movement/scale/loops while keeping `120–180ms` opacity fades; (6) pre-hide scroll reveals before paint and overlap view transitions so zero blank frames appear.

## 4. De-AI Copy Audit
- Cut filler taglines, marketing adjectives, cheerleading welcome copy, headings repeated as subtitles, and full-sentence explanations beside obvious controls.
- Flag coined sci-fi labels, fake live telemetry badges, and parenthetical defensive-excuse copy echoing AI rules (e.g., `"(stores links only, does not host)"`).
- Make gallery thumbnails direct click targets without redundant "View Detail" buttons.
