# frontend-craft (Physical Floor & Anti-Laziness Defaults)

Load right before writing or revising UI code when module `ui` is subscribed. These are the **default, zero-controversy physical & product floors**. For stricter anti-AI-template micro-rules (recommended mainly for weaker models or on explicit request), load optional `procedures/ui-anti-slop-taste.md`.

## 1. Three Anti-Laziness Principles (Default Always On)

AI frontends rarely fail because they are "ugly" — they fail from **narration-style laziness** and **hollow templates**:
1. **No narration-style UI**: Replace explanatory paragraphs, "how this works" workspace banners, and text-only summaries with direct interactive controls, live previews, and real state.
2. **No fake data or dead stubs**: Every primary control must trigger a real side effect (persisted config, backend call, clipboard/fallback). Never ship dead buttons or fabricated demo rules posing as user settings.
3. **One real visual anchor**: Lead with concrete domain content or a real visual/interactive canvas — never hide the product behind a generic card wall or placeholder gradient blob.

## 2. Physical & Accessibility Floor (Deterministically Verifiable)

- **Responsive integrity**: Always include `width=device-width, initial-scale=1` (never `user-scalable=no` or `maximum-scale=1`). Enforce zero horizontal overflow (`scrollWidth <= clientWidth`) at `320px`, `390px`, and `1440px`.
- **Contrast & legibility**: Source colors from `docs/spec/03-frontend-pack.md` (when present) passing WCAG (`>= 4.5:1` body, `>= 3:1` large/icons). Keep one `<h1>` per view and mobile inputs `>= 16px` to prevent iOS focus zoom.
- **Usable controls & focus**: Interactive targets `>= 44x44px`; icon-only buttons have accessible names; inputs have `<label>`; modals trap and restore keyboard focus; typing focus stays continuous without tearing down the root DOM on keystrokes.
- **Reduced motion**: Honor `@media (prefers-reduced-motion: reduce)` by disabling movement/scale loops while preserving short opacity fades.
- **Progressive Disclosure (`L0/L1/L2`)**: Keep primary heading, summary, and #1 action above the fold on desktop (`1440px`) and mobile (`390px`), folding secondary settings into drawers/popovers (`Must Fold`).

## 3. Four Real States Before Polish

Implement and verify four real states from a real backend cold start (**No Fixture-Only** sign-off):
1. Empty state (with a plain next action);
2. Long-text wrap/truncate;
3. Geometry-preserving loading state;
4. Actionable field errors that preserve typed values and show feedback in-viewport.

## 4. Real-Host Visual Gate & Spatial Feedback

1. Run `python3 <skill-dir>/tools/ui_runtime_check.py --url <running app URL> --strict-visual` (or `--dir <static dir>` instead of `--url`) (fails non-zero on overflow, broken images, console errors, stuck `opacity: 0` regions, `< 16px` mobile inputs, or placeholder hero text; outputs `480px`/`180px` thumbnails).
2. For visual review and spatial feedback, push rendered drafts to MAUS Studio Canvas (`push_canvas_draft`) or `artifacts/artboard.html` so the user can annotate directly with exact coordinates.
3. Run `procedures/frontend-visual-review.md` on major UI changes; apply `procedures/ui-anti-slop-taste.md` only when opted in or using weaker models.
