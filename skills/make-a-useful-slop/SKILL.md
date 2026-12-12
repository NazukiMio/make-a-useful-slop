---
name: make-a-useful-slop
description: Use when planning, coding, reviewing, or gating a repository under MakeAUsefulSlop v0.8.0-beta (short alias: maus) — product critique, scope control, evidence-first review, and on-demand security.
---
# MakeAUsefulSlop v0.8.0-beta

Packages: Light (`light`, no `.maus/profile`, recorded in `docs/spec/decisions.md`, runs `procedures/lite.md`), Standard (`medium`/`standard`), Strict (`heavy`/`strict`), Custom (`custom`). Translate package names for users. First read `.maus/profile` (or legacy `.guardrails/profile`: `preset=medium|heavy|custom`, optional `modules=`, `high_risk_paths=`; Custom needs explicit modules, e.g. `modules=ui`; other presets default if omitted. Treat IDs in `manual=` as inactive throughout all procedures unless explicitly requested. Run only the requested module and prerequisites, keep settings unchanged), `docs/spec/decisions.md`, and user `prefs.json`. If profile is missing/invalid or report tier is unset, run `procedures/onboarding.md` (for read-only audits, proceed with recommended package and ask in Decisions; read-only reviewers/subagents never run onboarding).

## Core Rules
1. **User makes product decisions only**: Never ask the user to memorize commands or trigger audits. AI handles gates, verification, independent review, and fixing reproducible issues; ask only 1–3 product Decisions (with recommendations) at the 5 checkpoints in `product-critique.md`. Speak in the user's `prefs.json` report tier and language (default: plain words, user's own prose language). Keep `BLOCK`/`NEEDS_DECISION`/`PASS`, bracket tags, module IDs, and internal filenames AI-only; translate into user impact.
2. **Smooth main flow before adding features**: Pause on unplanned features, explain disruption to the main flow, and record them in `docs/spec/deferred.md`.
3. MUST NOT read `docs/spec/deferred.md` unless the user explicitly asks to review it. For secret files (`.env`, private keys), inspect variable names only (`cut -s -d= -f1 .env` or `.env.example`); ask with a reason before reading values.
4. Load only the active profile (`profiles/standard.md`; for Strict, read `standard.md` then `strict.md`). **Never run unsubscribed modules.** Coder MUST NOT edit `.maus/` (except `.maus/preferences.json`), `.guardrails/`, `.git/hooks/pre-commit`, linter configs, or `.github/workflows/` (exceptions: user-approved `maus-gate reseal` via forger/bootstrap, or user-requested module changes in `profile` per `onboarding.md`, using `maus-gate reseal` if sealed).

## Routing & On-Demand Procedures
| Intent | First Step |
| :--- | :--- |
| First time in repo / unset report tier | `procedures/onboarding.md` (with an active task: set missing package first; if only report tier is missing, merge that question into the first prompt/report without interrupting small fixes) |
| New project / new feature | If `critique` active, run `product-critique.md` "Before Coding" (`brief` = short form; Light uses `lite.md` single opt-in offer) |
| Audit / review existing repo | `product-critique.md` "Existing Project" (explicit audit/review request = consent, no re-ask, ignores package limits), then `slop-audit.md` |
| Bugfix / small edit | Small-fix path in active profile |
| Delivery / wrap-up | Run verification directly in main session; if `delivery` is active and code changed, commit and run `maus-gate verify` (legacy `.guardrails/verify.sh`) before claiming done (`delivery` plugin auto-checks and bounces once; `review` checks independent review on feature-sized work); report the 3 delivery items below |

- If `adapters/` inside this skill contains a file, read that single file directly (do not guess by client name). Minimal diff; prefer deleting over wrapping; write zero narration/filler comments.
- Module -> file (load only if subscribed): `critique` -> `product-critique.md`; `review` -> `slop-audit.md`; `security:light` -> `security-check.md` Light Checklist, `security:full` -> full file; `delivery` -> plugin-enforced; `structure` -> `structure-check.md`; `ui` -> `frontend.md` (feedback on delivered UI: `frontend-iterate.md`); `prompt` -> `prompt-check.md` (load only when subscribed, editing `prompt-budget`-limited files, or blocked by it). On-demand: `onboarding.md`, `frontend-extract.md` (standalone style extraction; works with no target repo), `spokesperson.md` (if preference learning enabled or preferences configured), `lite.md`, `bootstrap.md`, `upgrade.md`, `guardrail-forger.md`, `lang-forge.md`, `verify-forge.md`; read `team.md` before delegating subagents, verifying, or reviewing; load `plugin-forge.md` and `model-routing.md` only when user explicitly asks.

## Implementation & Delivery
- Apply security per subscribed tier (never obscure normal validation errors); if unsubscribed yet touching auth/money/privacy, remind once per `onboarding.md`. Standard local small fixes skip review.
- Write raw verification output to `artifacts/` per `team.md`; never forge schema-less self-certification files. When `review` is subscribed, follow `slop-audit.md`: AI fixes reproducible issues and re-reviews, surfacing only product choices.
- Delivery reports 3 items only: what works now and how to try it, Decisions (if any), and verifiable run/review evidence (never paste raw lint/SHA logs to the user).
