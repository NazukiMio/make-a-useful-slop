# onboarding

Set project package before coding and user report tier before the first report. Never ask what is already known; read-only reviewers and subagents skip onboarding and inherit the main session's report tier.

## 1. Triggers
- First use in repo: no package entry in `docs/spec/decisions.md` and `.maus/profile` (or legacy `.guardrails/profile`) is missing or invalid.
- User preference `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/prefs.json` is missing or invalid.
- User explicitly asks to re-onboard, or `.maus/requested-tier.json` exists (package picked in Studio: confirm file changes, apply, delete it). ("Make it simpler" / "more technical" only adjusts tier per section 4.)

## 2. Ask at Most 2 Questions (missing items only; use host native selector per adapter, else numbered options)
1. **Package** (replaces bootstrap step 1; never ask twice): Do a 10s risk screen (auth/money/privacy/public writes), propose 1 recommended package with a 1-sentence reason. User can confirm or add/remove modules; restate final selection.
   - **Light**: web toys, single-file scripts -> `lite.md`, no gates.
   - **Custom**: `preset=custom`, e.g. `modules=ui` alone. Copy requested modules/manual arrays as CSV. `gate` = engineering checks (keep `gate` when customizing from Standard/Strict unless user explicitly asks to turn off engineering checks).
   - **Standard** (default recommendation; daily tools & iterative products): `preset=medium` = `delivery`, `critique:brief`, `review`, `security:light`; add `critique:full` for long-lived products.
   - **Strict** (auth/money/privacy/core libs): `preset=heavy` = Standard + `critique:full`, `structure`, `security:full`, sealed gates; mention 1–2 extra approvals upfront (sealing, installing `gitleaks`).
   - On Standard/Strict, recommend optional modules when matching files appear: `prompt` for AI-facing text (`SKILL.md`, `prompts/`, persistent AI instruction files -> `prompt-check.md` section 1); `ui` for web frontend files (HTML/CSS/JSX/TSX/Vue/Svelte/Astro -> `frontend.md`).
   - Auto-add `review` for `security:full` (both automatic if security is automatic) and notify. If a sensitive repo omits `security:full`, remind once and record outcome in `decisions.md`.
2. **Report tier**: Show the 3 examples below **rendered naturally in the user's language**, noting they are sample phrasing (not their project), and recommend `plain`:
   - `plain`: "Once you delete a record, it's gone forever—one misclick wipes last month's bill and you have to retype it. Suggest adding an Undo button—add it?"
   - `balanced`: "Record deletion is permanent with no undo (impact: list page delete action). Suggest a 5-second undo toast—add it?"
   - `technical`: "`DELETE /records/:id` hard-deletes with no soft-delete or undo window; repro: delete any row and refresh. Suggest soft-delete + undo toast."
## 3. Persist
- Write package and module changes to `docs/spec/decisions.md` (format in `product-critique.md`). For Standard/Strict/Custom, continue to `bootstrap.md`. Editing `profile` triggers plugin confirmation (no-dialog clients ask user to approve gate config edits); sealed repos (`heavy` or `high_risk_paths`) also require `maus-gate reseal`.
- Write report tier to `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/prefs.json` (or `$MAUS_CONFIG_DIR/prefs.json`): `{"report": "plain|balanced|technical", "ask": "brief|thorough", "lang": "<auto, e.g. zh, en>", "preference_learning": "unset|off|ask|silent_promote|silent_wait", "updated_at": "YYYY-MM-DD"}`. Default to `plain` if skipped. Never ask for `lang` (plugin auto-records `lang_auto` from prose; explicit switch updates `lang` and removes `lang_auto`). When `preference_learning` is `unset`, append a 4-option opt-in (`off` / `ask` / `silent_promote` / `silent_wait`) per `spokesperson.md` (stop asking once set). Keep in-session in read-only sandboxes; never write secrets or project data.
- **Never persist interruption preference**: honor session-only phrasing (e.g., "going to sleep, use recommendations") via `product-critique.md` unattended rules; expires when session ends.

## 4. Ongoing Reporting
- Always use `prefs.json` report tier and `lang` (fallback: `plain`, user's own prose language). UI button/option labels (e.g., "Commit") do not switch language; switch `lang` only on explicit request.
- Under `plain`/`balanced`, translate `BLOCK`, `NEEDS_DECISION`, `PASS`, `[KEEP]`/`[CUT_CANDIDATE]`, and module IDs into user impact—never expose raw internal tags.
- If user says "too technical" / "simpler", immediately step down one tier and update `prefs.json`.

## 5. Pre-Coding Question Budget (`prefs.json` `ask`; affects pre-coding clarification only, never checkpoints or security gates)
- `brief` (default): Max 3 questions in the opening turn (up to 2 onboarding + 1 direction/critique check). Defer CI workflows/`CODEOWNERS` to first delivery; ask `high_risk_paths` only on Strict; offer plugin/model-routing setup only if user asks.
- `thorough`: Finish onboarding, deferred setup questions, and requirement details upfront (max 3 questions per round, multiple rounds allowed).
- Never ask a separate question for `ask`: append one line to the first report letting the user opt into thorough upfront questions; update `ask` whenever user requests more/fewer upfront questions.
