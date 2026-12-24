# onboarding

Set the repository mode once when starting on a new repo. Never ask what is already known, and never interrupt a clear small fix with a multi-question survey. Read-only reviewers and subagents always skip onboarding.

## 1. When to Run

- First use in a repo: no mode/package entry exists in `docs/spec/decisions.md` and `.maus/policy.json` is missing or invalid (an old `.maus/profile` or `.guardrails/` needs `maus-gate migrate`, not onboarding).
- The user explicitly asks to change mode/modules, or `.maus/requested-tier.json` exists (picked in Studio: confirm file changes, apply, and delete it).

## 2. Two-Speed Mode Choice (Ask at Most 1 Question)

Do a 10-second risk screen (auth, money, privacy, public writes), recommend the right mode in one sentence, and let the user confirm or customize:

1. **Explore (`light` / exploration)** — *Best for prototypes, wish-first building, and single-file scripts*
   - Zero-friction coding via `procedures/lite.md`: no `.maus/policy.json`, no pre-coding questionnaire, no delivery check. Secret protection is an instruction to you, not an enforced check.
   - Upgrade to Ship anytime when the prototype is ready to maintain.

2. **Ship (`standard` / `strict` / `custom`)** — *Best for daily tools, iterative products, and high-risk repos*
   - **Standard (`"level": "standard"`)**: modules `gate`, `delivery`, `critique:brief`, `review`, `security:light`.
   - **Strict (`"level": "strict"`)**: Standard with `critique:full`, `structure`, `security:full`, and sealed gates (recommended for auth/money/privacy/core libs; note upfront that sealing and `gitleaks` require 1–2 extra approvals).
   - **Custom**: `"level": "standard"` with any `modules` list and optional `manual` list (keep `gate` unless the user explicitly turns off engineering checks).
   - Optional Ship modules: `ui` (web frontends -> `procedures/frontend.md`) and `prompt` (on-demand prompt audit -> `procedures/prompt-check.md`).
   - If `security:full` is enabled, auto-include `review` and inform the user. If a sensitive repo omits `security:full`, remind once and record the outcome in `docs/spec/decisions.md`.

## 3. Report Tone (Default Plain, Zero Extra Quiz)

- Default to `plain` language matching the user's prose language automatically — **do not** force a 3-example report-tier quiz on first run unless the user asks to configure reporting style.
- If the user asks for more or less technical detail ("simpler" / "more technical"), adjust `prefs.json` (`plain` / `balanced` / `technical`) immediately.
- When writing `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/prefs.json` (or `$MAUS_CONFIG_DIR/prefs.json`), store:
  `{"report": "plain|balanced|technical", "ask": "brief|thorough", "ambition": "base|boost|wild", "lang": "<auto, e.g. zh, en>", "updated_at": "YYYY-MM-DD"}`
  Never store secrets, project data, or session interruption preferences (`Never persist interruption preference`).

## 4. Persist & Ongoing Reporting

- Record mode/package changes in `docs/spec/decisions.md`. For Ship (`standard` / `strict` / `custom`), continue to the repo bootstrap procedure (in sealed repos the user then runs `maus-gate reseal` in their own terminal).
- Under `plain` / `balanced`, always lead with concrete user impact and translate internal labels (`BLOCK`, `NEEDS_DECISION`, `PASS`, `[KEEP]`/`[CUT_CANDIDATE]`, module IDs) into plain words. UI button labels (e.g., "Commit") do not switch reply language.
- Question budget (`ask` in `prefs.json`): `brief` (default) keeps opening questions to 1–2 max and defers CI/`CODEOWNERS` setup until first delivery; `thorough` allows upfront architecture discussion only when requested.
