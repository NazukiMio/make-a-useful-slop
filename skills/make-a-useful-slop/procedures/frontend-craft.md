# frontend-craft

On-demand visual, layout, copy, and modern CSS craft for module `ui`. Load ONLY after `docs/spec/03-frontend-pack.md` is confirmed and you are about to write or edit UI pages, components, or stylesheets. Skip during initial discovery or pure backend work.

## 1. Layout Archetype, Whitespace & Anti-Crowding
- Honor the `layout_archetype` and `Must Fold` list in `docs/spec/03-frontend-pack.md`; never flatten apps into "4 KPI cards + 50/50 2-col" clones.
- Keep one clear visual focal point and deliberate whitespace: fold secondary utilities behind tabs, drawers, or quiet corners.
- **Progressive Disclosure & Attention Flow**: Resist the AI "dump everything on screen 1" reflex. Design an explicit attention flow (primary status -> primary action) and enforce `03-frontend-pack.md` **L0/L1/L2 disclosure tiers** (`L0` screen-1 = status + 1–2 actions; `L1` = filters/details/inline edit; `L2` = drawers/modals). Let L0-subtraction cut clutter while PEO catches over-folding.
- Keep primary heading, summary, and CTA above the fold on desktop (`1440px`), and show primary records on screen 1 on mobile (`390px`) via a compact strip or `2x2` grid.
- **No redundant overview pages**: Overview screens must show live state, metrics, or quick actions—never mirror top navigation links as oversized cards.
- **Viewport-locked pickers & collection escape hatches**: In browse-and-select galleries/filters, pin top filters and a bottom live-count action bar while only the middle list scrolls; every preset collection needs a clear "+ Add / Import / Learn New" exit.
- **Creative mode self-driven divergence**: Break uniform grids with bold typographic hierarchy and asymmetric rhythm, and wire **1 genuine state-driven domain graphic** (scale, gauge, timeline, plot—never fake charts) while keeping contrast, hit targets, and zero overflow.

## 2. Typography & Readability
- Cap total font families to `<= 2` per product matching `03-frontend-pack.md`.
- Maintain distinct size, weight, and line-height steps across display title, section heading, body copy, and muted metadata.
- Enable `font-variant-numeric: tabular-nums` on counters, prices, dates, and table columns so digits stay aligned.
- Keep body text and form inputs `>= 16px` on mobile to prevent auto-zoom on focus; preserve one `<h1>` per view with non-skipping heading levels.

## 3. Color & Surface Craft
- Drive all component colors, surfaces, borders, radii, and shadows from semantic CSS variables declared in `docs/spec/03-frontend-pack.md` and the chosen preset CSS.
- Respect the 60-30-10 balance and domain-derived color rationale; never introduce unregistered `#hex` / `rgb()` / `hsl()` or Tailwind arbitrary bracket values (`bg-[#...]`, `w-[...px]`).
- Verify contrast in BOTH Light and Dark themes: body text `>= 4.5:1`, large headings and functional icons/borders `>= 3:1`.
- **Dark-mode optical physics**: Never invert light-mode black hard-offset shadows into bright or neon solid offset shadows in dark themes (causes chromatic ghosting). In dark themes, convey elevation via surface lightness steps, restrained borders, and dark translucent shadows.
- Avoid unmotivated purple-blue gradients and heavy glassmorphism; if translucent surfaces are explicitly approved, increase text weight and backdrop separation so legibility never drops.

## 4. Motion with Purpose
- Use motion strictly to communicate state changes (loading, saving, feedback, reveal), never as idle decoration.
- Keep micro-interactions within `120–240ms` using `transform` and `opacity`; every stylesheet or component with transitions/animations MUST include a `@media (prefers-reduced-motion: reduce)` fallback.
- Prefer native CSS Grid, container queries, `clamp()`, and View Transitions gated with `if (document.startViewTransition)` over heavy JS animation libraries.

## 5. Responsive & Accessible Interaction
- Never disable user zoom (`user-scalable=no` and `maximum-scale=1` are forbidden); always include `width=device-width, initial-scale=1`.
- Enforce zero horizontal overflow (`scrollWidth <= clientWidth`) at `320px`, `390px`, and `1440px` (`max-width: 100%` on media, `min-width: 0` on grid/flex children).
- Ensure interactive targets meet `>= 44x44px` (`48x48px` preferred for touch controls), every icon-only button has an accessible name, every input has an associated `<label>`, and keyboard focus stays visible and properly trapped/restored in modals.
- **Task-fit navigation**: Navigation must harmonize with core content and remain naturally reachable when users need to switch or go back—whether sticky, auto-hiding for fullscreen reading/canvas, bottom bar, or drawer depends on the product category and design. Never force one admin-bar template onto every app.
- **Perceivable in-viewport feedback**: Action outcomes (success, field error, fallback guidance) must be immediately perceivable in the user's current view—via button state change, inline nearby feedback, local reveal, or overlay—never silently injected off-screen. Clear stale notices on view switches and keep narrow-pane buttons legible without cramped 1-character vertical wrapping.
- **Context continuity & scope isolation**: Keep typing focus continuous during live input (avoid tearing down the root DOM on keystrokes), isolate local preview toggles from global app theme/state, and ensure edit actions make their target immediately visible (inline or scrolled/focused).

## 6. Real States Before Polish
- Implement and verify four real states: empty (with plain next action), long-text wrap/truncate, geometry-preserving loading, and actionable field errors preserving user input.
- **Real Side Effects & Sandboxed Fallback**: Primary actions must trigger real external effects (persisted config, host message, tool detection, or clipboard). When a sandbox blocks clipboard/send APIs, open an in-viewport selectable fallback panel.
- **No fake placeholder config & real persistence**: Never seed personal rules panels with fabricated demo rules posing as user settings; use an honest empty state and capture rules lazily from work. Persist cross-session state in the real backend rather than ephemeral iframe storage.

## 7. Interface Copy Craft & De-AI Audit
- Follow `Copy Voice` in `03-frontend-pack.md` instead of rigid blacklists: short concrete facts/actions. Cut filler taglines, marketing adjectives, cheerleading welcome copy, headings repeated as subtitles, "how this works" workspace banners, and full-sentence explanations beside obvious controls.
- On independent review, check every visible label ("Would a real user say this?"), flagging sci-fi/coined chart names, fake live telemetry badges, and butler/marketing slogans. Rewrite broken copy plainly; list tone trade-offs with alternatives.
- **Audience-Matched & Concrete Copy**: Keep one coherent language matching the user (no leaked schemas/CLI flags for non-technical users). Use concrete domain labels ("Visual & Copy", "Code & Security") over vague buckets; showcase design items with previews/sliders and swatch strips rather than 4-part essays.
- **Ban Defensive Compliance Copy & Redundant Card CTAs**: Never echo AI rules, persistence details, or negative constraints into UI headings/labels/buttons via parenthetical excuses (e.g. "(stores links only, does not host)", "(auto-added to filter)"). Make gallery preview thumbnails the direct click target without redundant "View Detail" buttons, and lead detail pages with real rendered canvases (`>= 80%` visual area) + oversized `Aa` swatch/type blocks + 1-sentence summary, hiding secondary tags/specs behind an `(i)` info drawer. Never put engineering rules inside sample previews as fake UI copy.

## 8. Real-Host Verification & Product Experience Officer
1. **No Fixture-Only Sign-off**: Mock previews are for local styling only. Verify against a real backend cold-start empty state and real host constraints (sandboxed iframe, narrow pane, desktop, and **dark-mode capture & inspection** when dark mode exists).
2. **Verify Real Side Effects**: Confirm persisted state survives reload/reopen, clipboard/host actions or fallbacks work, installed tools are accurately detected across real profile/symlink setups, and controls have no dead stubs.
3. **Real-Viewport Continuity & Feedback**: Verify task-fit navigation, in-viewport feedback/errors, continuous input focus, visible edit targets, and isolated local previews.
4. **Product Experience Officer (Source-Blind Session)**: Run black-box UX tests in a separate session via `procedures/peo-walkthrough.md` (NEVER reading `frontend-craft.md`, `review-pack.md`, or `docs/spec/decisions.md`). Downstream review cross-checks PEO findings against `decisions.md` and embeds them into `artifacts/audit-board.html` via `ui_audit_board.py --novice-audit`. Any future Design Experience Officer stays session-isolated and advisory-only.
