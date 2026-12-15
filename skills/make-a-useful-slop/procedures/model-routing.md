# model-routing

Run ONLY when the user explicitly asks to configure model routing (or states they use custom APIs/relays). **Never proactively send this questionnaire**; when unconfigured, route by the default Model Tier table and disclose actual models on delivery.

## Task-Typed Multi-Harness Routing (`routing.json`)
- Routing by task domain (`arch` planning, `backend` core engineering, `frontend` UI polish, `tests_grunt` boilerplate/scripts, `review` independent critique) beats blind cheap-subagent offloading.
- During opt-in routing setup, run `python3 tools/harness_probe.py init-draft` (or let the user open MAUS Studio Settings) to detect installed local coding CLIs/active sessions and generate `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/routing.json` (or repo-local `.maus/routing.local.json`).
- If a host cannot spawn another tool, stay on the current host (`main_harness`) and disclose any cross-family degradation.

## Survey (only if probe & user need extra endpoint context)
Reuse `routing.json` or `artifacts/model-routing.md` when present (ask only missing trust tiers). Otherwise confirm:
1. **Multi-model / CLI switching**: Can roles route to different models or probed CLIs?
2. **Slot & trust mapping**: Assign `arch`/`backend`/`frontend`/`tests_grunt`/`review` + `official-direct` / `vetted-third-party` / `unreviewed` per endpoint.
3. **Budget strategy**: Quality-first (`Deep` for core & review), task-typed split, or single fixed model?
4. **Cross-family independent review**: Second model family available for review, or disclose degradation on high-risk/`strict`.

## Sensitivity Whitelist (evaluated by files touched in the current step)
- Strict package (all steps) and any step touching secrets, `.env*`, infra configs (CI/deploy/containers), auth, money, or `high_risk_paths`: **`official-direct` only** (overrides slot choices; fall back to `main_harness` when unavailable).
- Ordinary business code: `official-direct` or `vetted-third-party`.
- Public docs / open-source deps: any tier, cheapest first; for `unreviewed` endpoints, pass only needed snippets and grant no repo-read tools.
- Apply the same tier rule to the main session itself: if below required tier for a sensitive step, ask user once per session before continuing.

## Persistence & Security Rules
1. Save task-typed routing to `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/routing.json` (or local `.maus/routing.local.json` / `artifacts/model-routing.md`).
2. **NEVER** store API keys, bearer tokens, private relay URLs with credentials, cookies, or secrets in any routing file.
3. **NEVER** edit `.maus/profile` or commit personal routing to Git; route subsequent work per table and disclose actual models + fallbacks in delivery.
