# frontend-craft

On-demand visual, layout, copy, and modern CSS craft for module `ui`. Load ONLY after `docs/spec/03-frontend-pack.md` is confirmed and you are about to write or edit UI pages, components, or stylesheets. Skip during initial discovery or pure backend work.

## 1. Layout Archetype, Whitespace & Anti-Crowding
- Honor the exact `layout_archetype` and `Must Fold` list in `docs/spec/03-frontend-pack.md`. Never flatten every app into a generic "4 equal KPI cards + 50/50 symmetric 2-column cards" clone.
- Enforce a clear single visual focal point and deliberate breathing whitespace: actively fold secondary utilities (test/sample toggles, bulk actions, secondary history, verbose metadata) behind tabs, drawers, or quiet corners.
- **Progressive Disclosure & Attention Flow**: Resist the AI "task-completion dump" reflex (cramming every control, metric, raw spec, and secondary tool onto screen 1 just to prove everything was built). Design an explicit **attention flow** (1st glance: primary status or goal -> next step: primary action) and enforce `03-frontend-pack.md` **L0/L1/L2 disclosure tiers** (`L0` screen-1 = core status + 1–2 primary actions; `L1` on-demand = filters/details/inline edit; `L2` deep = drawers/modals/secondary pages) whenever secondary items would compete with current attention. Let L0-subtraction push clutter out while PEO catches over-folding.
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
- **Task-fit navigation**: Navigation must harmonize with core content and remain naturally reachable when users need to switch or go back—whether sticky, auto-hiding for fullscreen reading/canvas, bottom bar, or drawer depends on the product category and design. Never force one admin-bar template onto every app.
- **Perceivable in-viewport feedback**: Action outcomes (success, field error, fallback guidance) must be immediately perceivable in the user's current view—via button state change, inline nearby feedback, local reveal, or overlay—never silently injected off-screen. Clear stale notices on view switches and keep narrow-pane buttons legible without cramped 1-character vertical wrapping.
- **Context continuity & scope isolation**: Keep typing focus continuous during live input (avoid tearing down the root DOM on keystrokes), isolate local preview toggles from global app theme/state, and ensure edit actions make their target immediately visible (inline or scrolled/focused).

## 6. Real States Before Polish
- Implement and verify four real states before claiming done: (1) empty state with plain next action; (2) long-text wrapping/truncation; (3) geometry-preserving loading state; (4) actionable field-level error state that **preserves all user-typed values**.
- **Real Side Effects & Sandboxed Host Fallback**: Every primary button must produce its promised external effect (real file/config write, real host message, real plugin/tool detection, or verified clipboard write). Never claim success when a browser or sandboxed iframe blocks an API (e.g., `navigator.clipboard` blocked by Permissions Policy); instead open an in-viewport fallback panel with selectable text or a direct host-send action.

## 7. Interface Copy Craft & De-AI Audit
- Do NOT rely on rigid word blacklists while drafting (they cause stiff over-correction). Instead, follow the `Copy Voice` in `03-frontend-pack.md`: write short, concrete facts and actions.
- Avoid empty poetic taglines under the app title, stacked marketing adjectives, generic cheerleading welcome copy, and stiff translationese button labels. Cut subtitles that merely restate the heading, cut persistent "how this works" banners above workspaces, and cut full-sentence explanations beside self-evident buttons or inputs (defer genuinely needed help on demand without cluttering screens with icon badges).
- During independent review, extract ALL visible headings, subtitles, chart/section titles, button labels, and corner badges and ask for each: "Would a real user naturally call it this?" Flag three recurring AI tells: forced sci-fi/coined chart names (e.g., calling a 30-day billing list a "pulse rail"), fake telemetry badges (`LIVE` on an offline tool), and butler/marketing taglines ("smart manager"). Fix clearly broken empty/error copy into plain words, and list tone trade-offs with original phrase + suggested rewrite for the user to choose.
- **Audience-Matched Language & Mental Model**: Match interface language and concepts to the actual target user. Keep one coherent language for non-technical users and avoid leaking raw internal filenames, schema IDs, CLI flags, or untranslated specs into their primary flow; developer-facing tools may show technical parameters where natural for that audience.

## 8. Real-Host Verification & Product Experience Officer
1. **No Fixture-Only Sign-off**: Standalone mock/fixture previews are for local styling only and NEVER qualify as acceptance proof. Verify against a real backend cold-start empty state (0 preloaded user records) and real target-host constraints (e.g., sandboxed iframe permissions, narrow side pane, desktop wide viewport).
2. **Verify Real Side Effects**: Exercise each primary action and confirm its real external outcome (persisted change, actual clipboard/host delivery or usable in-viewport fallback, accurate detection of installed tools, genuinely working controls). Dead stubs, silent no-ops, or off-screen-only feedback fail verification.
3. **Real-Viewport Continuity & Feedback**: During realistic scrolling and interaction, verify navigation fits the task without fighting core content, feedback/errors stay perceivable in-viewport, live typing keeps focus, edit triggers reveal their target, and local previews do not mutate global shell state.
4. **Product Experience Officer (Separate Source-Blind Session)**: Run the black-box UX walkthrough in a separate session following `procedures/peo-walkthrough.md`—NEVER inside the engineering review session and NEVER reading `frontend-craft.md`, `review-pack.md`, or `docs/spec/decisions.md`. Downstream engineering review cross-checks PEO's raw report against `docs/spec/decisions.md` (waiving documented human trade-offs, failing unwaived core blockers) and embeds it into `artifacts/audit-board.html` via `ui_audit_board.py --novice-audit`. Any future aesthetic/attention-flow Design Experience Officer stays session-isolated and advisory-only (pairwise comparison & risk tags, no veto power).
