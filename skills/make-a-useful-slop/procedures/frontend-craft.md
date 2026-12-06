# frontend-craft

On-demand visual, layout, copy, and modern CSS craft for module `ui`. Load ONLY after `docs/spec/03-frontend-pack.md` is confirmed and you are about to write or edit UI pages, components, or stylesheets. Skip during initial discovery or pure backend work.

## 1. Layout Archetype, Whitespace & Anti-Crowding
- Honor the exact `layout_archetype` and `Must Fold` list in `docs/spec/03-frontend-pack.md`. Never flatten every app into a generic "4 equal KPI cards + 50/50 symmetric 2-column cards" clone.
- Enforce a clear single visual focal point and deliberate breathing whitespace: actively fold secondary utilities (test/sample toggles, bulk actions, secondary history, verbose metadata) behind tabs, drawers, or quiet corners.
- Keep primary heading, core summary, and primary action above the fold on desktop (`1440px`), AND ensure narrow mobile (`390px`) shows primary records on screen 1 (cap top summary on mobile to a compact strip or low-height `2x2` grid, never a tall vertical stack of 4 full cards).
- **Creative mode self-driven divergence**: When `03-frontend-pack.md` specifies Creative mode, do BOTH without waiting for extra hints: (a) break uniform symmetric card grids with bold poster-scale typographic hierarchy and asymmetric/staggered layout rhythm; (b) invent and wire **1 genuine data-driven domain graphic** (scale, gauge, timeline, distribution bar, or coordinate plot driven by live app state—never decorative fake charts) while protecting contrast, hit targets, and zero horizontal overflow.

## 2. Typography & Readability
- Cap total font families to `<= 2` per product matching `03-frontend-pack.md`.
- Maintain distinct size, weight, and line-height steps across display title, section heading, body copy, and muted metadata.
- Enable `font-variant-numeric: tabular-nums` on counters, prices, dates, and table columns so digits stay aligned.
- Keep body text and form inputs `>= 16px` on mobile to prevent auto-zoom on focus; preserve one `<h1>` per view with non-skipping heading levels.

## 3. Color & Surface Craft
- Drive all component colors, surfaces, borders, radii, and shadows from semantic CSS variables declared in `docs/spec/03-frontend-pack.md` and the chosen preset CSS.
- Respect the 60-30-10 balance and domain-derived color rationale; never introduce unregistered `#hex` / `rgb()` / `hsl()` or Tailwind arbitrary bracket values (`bg-[#...]`, `w-[...px]`).
- Verify contrast in BOTH Light and Dark themes: body text `>= 4.5:1`, large headings and functional icons/borders `>= 3:1`.
- Avoid unmotivated purple-blue gradients and heavy glassmorphism; if translucent surfaces are explicitly approved, increase text weight and backdrop separation so legibility never drops.

## 4. Motion with Purpose
- Use motion strictly to communicate state changes (loading, saving, feedback, reveal), never as idle decoration.
- Keep micro-interactions within `120–240ms` using `transform` and `opacity`; every stylesheet or component with transitions/animations MUST include a `@media (prefers-reduced-motion: reduce)` fallback.
- Prefer native CSS Grid, container queries, `clamp()`, and View Transitions gated with `if (document.startViewTransition)` over heavy JS animation libraries.

## 5. Responsive & Accessible Interaction
- Never disable user zoom (`user-scalable=no` and `maximum-scale=1` are forbidden); always include `width=device-width, initial-scale=1`.
- Enforce zero horizontal overflow (`scrollWidth <= clientWidth`) at `320px`, `390px`, and `1440px` (`max-width: 100%` on media, `min-width: 0` on grid/flex children).
- Ensure interactive targets meet `>= 44x44px` (`48x48px` preferred for touch controls), every icon-only button has an accessible name, every input has an associated `<label>`, and keyboard focus stays visible and properly trapped/restored in modals.
- **Scrolled navigation reachability**: For multi-view consoles, settings panels, or side-pane apps taller than 1.5 viewports, pin primary navigation (`position: sticky` or a fixed rail) so users never lose navigation after scrolling.
- **In-viewport feedback & narrow-pane controls**: Render toasts, validation errors, and fallback prompts inside the active viewport (`position: fixed` overlay or anchored beside the triggering action)—never silently inject them off-screen at the top of the document. Clear stale page toasts on route switches and keep narrow-pane buttons single-row (`white-space: nowrap` or stacked layout, never vertical 1-character wrapping).
- **Input continuity & scope isolation**: Never destroy and rebuild the whole root DOM on `input` events (prevents typing focus loss/truncation); isolate component/style preview light/dark toggles from the app shell's global theme; when an edit button targets a distant form, expand inline or scroll into view and focus it.

## 6. Real States Before Polish
- Implement and verify four real states before claiming done: (1) empty state with plain next action; (2) long-text wrapping/truncation; (3) geometry-preserving loading state; (4) actionable field-level error state that **preserves all user-typed values**.
- **Real Side Effects & Sandboxed Host Fallback**: Every primary button must produce its promised external effect (real file/config write, real host message, real plugin/tool detection, or verified clipboard write). Never claim success when a browser or sandboxed iframe blocks an API (e.g., `navigator.clipboard` blocked by Permissions Policy); instead open an in-viewport fallback panel with selectable text or a direct host-send action.

## 7. Interface Copy Craft & De-AI Audit
- Do NOT rely on rigid word blacklists while drafting (they cause stiff over-correction). Instead, follow the `Copy Voice` in `03-frontend-pack.md`: write short, concrete facts and actions.
- Avoid empty poetic taglines under the app title, stacked marketing adjectives, generic cheerleading welcome copy, and stiff translationese button labels.
- During independent review, extract ALL visible headings, subtitles, chart/section titles, button labels, and corner badges and ask for each: "Would a real user naturally call it this?" Flag three recurring AI tells: forced sci-fi/coined chart names (e.g., calling a 30-day billing list a "pulse rail"), fake telemetry badges (`LIVE` on an offline tool), and butler/marketing taglines ("smart manager"). Fix clearly broken empty/error copy into plain words, and list tone trade-offs with original phrase + suggested rewrite for the user to choose.
- **Language Consistency & Zero Internal Leakage**: Keep one coherent user-facing language across the interface (do not dump untranslated English specs, raw token tables, or internal schema/CLI flags such as `--drafts-dir` into a non-technical user's main workflow).

## 8. Real-Host Verification & Unscripted Novice Walkthrough
1. **No Fixture-Only Sign-off**: Standalone mock/fixture previews are for local styling only and NEVER qualify as acceptance proof. Verify against a real backend cold-start empty state (0 preloaded user records) and real target-host constraints (e.g., sandboxed iframe permissions, `390px` narrow side pane, and desktop wide viewport).
2. **Verify Real Side Effects**: Exercise each primary button and confirm its real external outcome (file persisted, clipboard actually populated or in-viewport fallback usable, installed tools accurately detected, toggles genuinely actionable). Dead stubs, silent no-ops, or off-screen feedback = failure.
3. **Scrolled Navigation, In-Viewport Feedback & Focus Continuity**: While scrolled mid/bottom (`scrollY > 400`), verify primary navigation remains reachable, errors/toasts appear inside the viewport, continuous typing in search/forms never loses focus, edit triggers reveal their target, and local previews never mutate the global shell theme.
4. **Unscripted Novice Walkthrough**: Before reading `git diff`, run a fresh zero-spoiler browser walkthrough given ONLY a 1-sentence public product summary and 3–5 natural beginner goals (no source code, no design specs). Record every blocker ("no clear first step", "looks clickable but inert", "no visible result after clicking", "unexplained jargon or untranslated language wall") and embed them into `artifacts/audit-board.html` via `ui_audit_board.py --novice-audit`. Any finding blocking a core goal fails verification.
