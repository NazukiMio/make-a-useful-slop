# model-routing

Run ONLY when the user explicitly asks to configure model routing (or states they use custom APIs/relays). **Never proactively send this questionnaire**; when unconfigured, route by the default Model Tier table and disclose actual models on delivery.

## Trigger & 4-Question Survey
If `artifacts/model-routing.md` exists, reuse it directly (treat unlabeled endpoints as `unreviewed` and ask only Q2's trust tier). Otherwise ask these 4 questions and wait:
1. **Multi-model switching**: Can the client/subagents select different models per role? (Switchable / single endpoint only)
2. **Tier mapping & trust level**: Provide model names and relative cost/strength for `Light` (search/smoke), `Standard` (coding), `Deep` (arch/high-risk/independent review), plus a trust tier per endpoint: `official-direct` / `vetted-third-party` / `unreviewed`.
3. **Budget strategy**: Cost-first (offload `Light`/`Standard`), quality-first (`Deep` for core & review), or single fixed model?
4. **Cross-family independent review**: Is a second model family available for independent review? (Specify if yes; else disclose degradation and advise cross-tool review on high-risk/`strict`.)

## Sensitivity Whitelist (evaluated by files touched in the current step)
- Strict package (all steps) and any step touching secrets, `.env*`, infra configs (CI/deploy/containers), auth, money, or `high_risk_paths`: **`official-direct` only** (overrides rules below).
- Ordinary business code: `official-direct` or `vetted-third-party`.
- Public docs / open-source deps: any tier, cheapest first; for `unreviewed` endpoints, paste only needed snippets and grant no repo-read tools.
- If no eligible endpoint exists for a step, main model handles it and notes this in delivery (do not interrupt user).
- Apply the same tier rule to the main session itself: if below required tier for a sensitive step, ask user once per session before continuing.

## Persistence & Security Rules
1. Save confirmed routing table (with trust tiers) to `artifacts/model-routing.md` (gitignored, does not dirty worktree, isolated per repo).
2. **NEVER** store API keys, bearer tokens, private relay URLs with credentials, or any secrets in `artifacts/model-routing.md`.
3. **NEVER** edit `.maus/profile` (or `.guardrails/profile`) or commit personal routing to Git; route subsequent subagents in this repo per table and disclose actual models + degradations in delivery.
