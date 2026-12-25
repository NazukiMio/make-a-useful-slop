# frontend-visual-review

Source-blind **Visual Blind Review** for module `ui`. Run in an isolated visual session—NEVER inside the coding session. Judge against top-craft teams in the target category; mark defects you see, never invent praise, and never prescribe source CSS edits.

## 1. Blind Handoff Rules (Strict Context Wall)
- **Allowed inputs ONLY**: current viewport captures (`desktop-1440.png`, `mobile-390.png`, dark capture if present), `480px`/`180px` thumbnails (`thumb-desktop-480.png`, `thumb-mobile-180.png`), a 1-sentence product fact blurb, 5-axis target tone, and hard brand constraints (plus `DESIGN.md` for existing-app polish). Do NOT pass coder prose "visual north stars".
- **Forbidden inputs**: source HTML/CSS/JS, `frontend-craft.md`, coder rationale, or prior review scores.

## 2. Five Hard Veto Rules (Any Hit = UNSHIPPABLE, Score Cap <= 7)
1. **Illegible real text**: overlapping, clipped (including vertical CJK clipping in `<select>`/`<input>`), overflowed, or broken CJK orphan lines (`number + unit` split, 1–2 char trail) at 100% viewport scale.
2. **Lazy / placeholder hero visual**: a generic gradient blob, thin icon, pasted rectangular box, garbled AI-text image, or empty box standing in for a declared visual asset.
3. **Skin-swap & AI-safe template flatness**: fails if swapping the product name leaves the hero indistinguishable, OR if any surface (including workbenches) collapses into a uniform card wall mirroring top navigation, hides concrete domain artifacts behind text summaries, or reads as a generic admin template against top-craft category peers.
4. **3-second thumbnail & first-action failure**: looking at `thumb-desktop-480.png` (or `thumb-mobile-180.png`) for 3 seconds fails to identify BOTH the sole hero subject AND the unambiguous #1 next action.
5. **Affordance & primary-accent indiscipline**: static meters, badges, secondary buttons, or simulated buttons inside miniature previews steal the sole primary CTA accent, OR guidance copy contradicts real controls (e.g. instructing users to "tick/check" with no checkbox, or covering cards with an empty 0-selected dock).

## 3. Structural Craft & Category Bar Audit
- **Category comparison test**: judge as if placed side-by-side in a blind lineup against 3 top-craft category products—flag generic template flatness in skeleton, type scale, or material.
- **Alignment & repetition**: keep `<= 3` vertical X anchor lines; flag consecutive or `>= 3` repeated section patterns.
- **Border, tone & realism**: flag card-in-card nesting, double dividers, flattened loud/dark/dense briefs, and fake template numbers (`1,000`, `+10%`, `2 hours ago`).

## 4. Output Format (Max 2 Visual Fix Rounds)
- Scores: 6 = usable without embarrassment, 7–8 = better than most products of its kind, 9–10 = rare. `UNSHIPPABLE` is always below 6.
- Open with `STATUS: SHIPPABLE | UNSHIPPABLE (score X/10)` + triggered Veto number(s) if any, followed by a compact checklist (`[VETO|ISSUE|POLISH] area: visible symptom -> verifiable fix`) sorted by impact; end with one `Keep:` line so fixes do not flatten strong choices.
