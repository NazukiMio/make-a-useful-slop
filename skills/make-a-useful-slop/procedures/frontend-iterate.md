# frontend-iterate

Polish loop for module `ui` after a UI or prototype is delivered: load when the user returns feedback on it (screenshots, issue lists, "still not right"), and skip §1–§3 of the `ui` module's entry procedure. A new page, or feedback that changes the palette, layout skeleton, or hero visual, goes back to §3 of that entry procedure instead.

## 1. One Round = One Version
- Prototypes: copy to `-v<N+1>` before editing and keep the previous one to compare. If a draft's layout skeleton is weak or variants only swap headers with identical lower bodies, rebuild from scratch rather than patching. App code: one round per commit.
- Port a prototype into product code only after the user confirms its direction.

## 2. Sort Every Feedback Item Before Editing
- **Bug** (broken, overlapping, jumping, flashing): fix at the cause.
- **Stated change** (the user named what to change): do it.
- **Open direction** (taste, naming, product scope): offer 2–3 options with a recommendation, wait for the choice, then build; never guess and build. Questions follow the 1–3 limit in `product-critique.md`; park the rest as pending in `docs/spec/decisions.md` instead of half-building them.
- When feedback implies something is missing, check the code and backend first; it may exist and only be unwired in the UI.

## 3. Record Each Round
- Settled decisions go to `docs/spec/decisions.md`; per-round notes and open threads may go to `docs/design/iterations.md`.
- New state, fields, or APIs the UI now implies: list them, then run `product-critique.md` scope checks before building them.

## 4. Verify the Extremes Each Round
- Run `python3 <skill-dir>/tools/ui_runtime_check.py --url <running app URL> --strict-visual --capture-dark` (or `--dir <static dir>` instead of `--url`); fix hard failures, never waive. Before final sign-off, inspect at ~200% zoom for edge artifacts and optical centering (editing only flagged areas, leaving settled work intact), plus ~1000px mid-width and mobile dark.
- Also check the real empty cold start and overloaded data (names over 60 characters, 50+ items). Reach those states with dev-only toggles kept out of product commits.
- Layout or direction changed this round: rerun `frontend-visual-review.md`. Small fixes: self-check the captures; the profile's review rules still apply.

## 5. Motion Timing
- Feedback starts within 100 ms of input; eased motion must reach its target before it reads as lag (most UI transitions under 400 ms). View changes overlap outgoing and incoming views so no blank frame appears. Reduced motion keeps fades only.
- Decorative demos play on user action, not in endless loops.

## 6. Checker Warnings
- Reproduce each warning; fix real ones at the root cause instead of hiding the symptom. Only warnings may be judged false positives, with the reason logged in `artifacts/iterate-notes.md`; if another implementation keeps the effect and removes the ambiguity, switch to it.

## 7. Copy Pass Every Round
- Re-read every visible string. Move explanations into an info drawer or tap-to-open tip, rename coined or meme labels to plain terms, and fold advanced settings behind progressive disclosure.
- Cut filler taglines, marketing adjectives, cheerleading welcome copy, headings repeated as subtitles, and full-sentence explanations beside obvious controls.
- Flag coined sci-fi labels, fake live telemetry badges, and parenthetical defensive-excuse copy echoing AI rules (e.g., `"(stores links only, does not host)"`).
- Make gallery thumbnails direct click targets without redundant "View Detail" buttons.

## 8. Round Report
- Use the 3-item delivery report in the user's report tier: under "what works now", one line per feedback item (done, changed, or waiting on the user), then what was and was not verified. Never name internal files or tools to the user.
