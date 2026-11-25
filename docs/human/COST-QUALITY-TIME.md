<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MakeAUsefulSlop Cost, Quality & Time Overview (v5.0)

[中文汇总](COST-QUALITY-TIME.zh-CN.md) · **English Summary** | [README](../../README.md) · [Quick Start](../../START.md) · [Cross-Tool Setup](HARNESS-INSTALL-PROMPT.md) · [Benchmarks](test-report.md)

When evaluating MakeAUsefulSlop, the three practical questions are: **what each tier actually checks, how much extra time/tokens/money it costs, and how much routing + rework prevention save in return.** Below, **measured repository data** and **engineering estimates** are explicitly separated.

> Note: v4.1 removed the bypass-prone legacy `L1` tier; v5.0 keeps only `standard` and `strict` in `.guardrails/profile`. In daily practice, execution scales across **Light / Medium / Heavy** modes (plus skipping the framework altogether for tiny throwaway scripts).

---

## 1. What Each Tier Actually Checks and Audits

| Practical Tier | v5.0 Path | Best For | Mechanical Gates (0 Tokens, Local Scripts) | Process & AI Review | Delivery & Security Closure |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Light** | `standard` small-fix fast path (1–3 files, no new scope/arch) | Bugfixes, copy tweaks, small UI fixes | On commit, `.guardrails/commit-gate.sh` blocks narration/TODO comments, inline suppressions (`noqa`/`nolint`/`@ts-ignore`), silent error swallowing, boundary violations, partial staging, hidden symlinks; `gitleaks` runs if installed | **Skips Gate 1 and multi-round heavy review** (0 extra orchestration rounds); requires a failing reproduction test + minimal fix | No SHA sealing or independent review by default; **only** escalates to `verify.sh --since` + `security-check` if touching auth/money/data or `high_risk_paths` |
| **Medium** | `standard` new project / feature / milestone | Everyday UI, CLI, utilities, iterative features | Same commit gates + Stage 2 `guardrail-forger` / `lang-forge` boundary lints & `/tmp` probes (lint promotion only after >= 2 occurrences) | **Full 0–5 lifecycle**: 10s security screen + short intake quiz + 5-part critique cutting fake scope + **Gate 1 sign-off on normal/edge cases & tradeoffs before coding** + Anti-ADHD brake (`deferred.md`) + Phase 4 **real CLI/UI walkthrough first**, then fresh read-only `slop-audit` (<= **2** rounds) | No SHA sealing ceremony unless `high_risk_paths` is configured and touched (which auto-triggers sealing, `verify.sh`, and `security-check.md`); optional `MAUS 交付检查` hook in plugins |
| **Heavy** | `strict` high-assurance mode | Auth, billing ledgers, multi-tenant backends, PII, core libraries | Full gates + **mandatory `gitleaks`** + **tamper seals** (`gate2.sha`, `gate2-init.sha`, `manifest.sha256` tracking `profile` & Schema) + full-repo historical suppression scan + remote CI & `CODEOWNERS` recommended | Full 0–5 lifecycle + threat-modeled `02-arch.md` + boundary tests per security `[KEEP]` + **unconditional** fresh read-only Deep `slop-audit.md` + `security-check.md` on every code change (IDOR, integer overflow, state replay, secret masking, no exposed test hooks; confirmed flaws cannot be downgraded to Low) | Mandatory `.guardrails/verify.sh` (`overall_pass=true`, `head_sha==HEAD`, Schema 5.0) + traceable native reviewer `PASS` reply; cross-pool degradation must be disclosed for human review |

---

## 2. Incremental Cost (Tokens, Time & Money) vs. Unaudited Coding (`1.0x`)

Static instruction overhead is **measured and tiny** ([test-report.md](test-report.md#L57-L63)): loading `SKILL.md` + 1 `profile` + 1 `adapter` + 1 on-demand `procedure` costs roughly **1.8k–2.5k tokens** total, and `.guardrails/commit-gate.sh` / `verify.sh` run locally at **0 tokens**.

Real incremental usage comes from Gate 1 clarification, boundary tests, live runtime verification, and a **fresh read-only reviewer** inspecting runtime evidence + diffs.

| Tier | Tokens / Time vs. `1.0x` Baseline | Spend Multiplier (Before Tiered Routing) | Basis (Measured vs. Estimated) |
| :--- | :--- | :--- | :--- |
| **Light** (`standard` small fix) | **~1.1x – 1.4x** *(est.)* | ~1.1x – 1.4x | Local gates use 0 tokens; only adds a failing test + verification run. Historical v4.0 lightweight Arm B measured **1.26x** wall time ([test-report.md](test-report.md#L31)). |
| **Medium** (`standard` new feature/milestone) | **~2.0x – 3.5x** *(est.)* | ~2.0x – 3.5x | Adds Gate 1 quiz/specs, boundary tests, real app walkthroughs, and 1–2 read-only review rounds; skips sealing rituals. |
| **Heavy** (`strict` full dual audit) | **~3.0x – 4.5x** *(measured anchor **~3.4x**)* | ~3.5x – 6.0x *(if `BLOCK` triggers round 2)* | v4.0 1.5k–1.95k LoC Go A/B benchmark ([test-report.md](test-report.md#L31)): Arm C took **9m57s vs. 2m56s (3.4x)**; large-project rule of thumb: **~70% tokens on planning/testing/review, <30% on writing code** (~3.3x). |

---

## 3. Putting Steel on the Blade: How Much Good Model Routing Saves

Without orchestration routing, teams usually fall into one of two traps:
1. **Flagship Deep model for everything**: Burning top-tier pricing and tight quota on test runners, log inspection, file lookups, and routine CRUD.
2. **Tiny model for everything**: Looks 5x–10x cheaper per call, until fuzzy scope, architectural drift, and missed security bugs trigger expensive full-module rewrites.

### Transparent Cost Illustration for Tiered Routing (Plug In Your Own Rates)

Suppose relative per-token cost across tiers is roughly `Light = 0.10`, `Standard = 0.35`, `Deep = 1.00` (so running everything on `Deep` = `1.00` baseline):

| Workload Slice | Target Tier | Est. Share | Weighted Cost |
| :--- | :--- | :---: | :---: |
| Running tests, builds, log checks, file lookups | **Light** (@ 0.10) | ~35% | 0.035 |
| Orchestration, routine single-module coding & tests | **Standard** (@ 0.35) | ~40% | 0.140 |
| Gate 1 decisions, concurrency/security core, independent review | **Deep** (@ 1.00) | ~25% | 0.250 |
| **Blended Spend** | — | 100% | **~0.425 (~57.5% savings vs. all-Deep)** |

- **Estimated Routing Savings**: Proper `Light / Standard / Deep` routing typically cuts **45%–65% of spend and high-tier quota** compared to running a flagship model across all roles.
- **Combined Effect**: Even when a Medium/Heavy MakeAUsefulSlop run uses 2.5x–3.4x total tokens, blending at ~0.425x unit cost brings the **real dollar bill down to ~1.0x–1.5x of an unaudited all-Deep run** — roughly the same spend while gaining Gate 1 scope cuts, boundary tests, and independent review.

---

## 4. Custom API / BYOK Setups Where Auto-Routing Cannot See Quotas

When using custom API keys, private proxies, or local endpoints, the host client often cannot read built-in quota pools (`quota_remaining`), so automatic tier routing fails.

- **Use `procedures/model-routing.md`**: On a medium/long-term project (or whenever requested), the orchestrator runs a **4-question intake quiz** covering per-role model switching, your `Light / Standard / Deep` model names & relative cost/strength, budget priority, and whether a second model family is available for independent review.
- **Project-Scoped Temporary Routing**: Saves the agreed routing table into **`artifacts/model-routing.md`** (already gitignored and excluded from worktree-clean checks; **never stores API keys, tokens, or secret URLs**), keeping projects isolated without dirtying Git.
- **Copy-Paste Prompt**:
  > Use `procedures/model-routing.md` from skill `make-a-useful-slop`: I am on a custom API setup. Run the 4-question intake quiz so we can configure a temporary `Light / Standard / Deep` routing table in `artifacts/model-routing.md`.

---

## 5. Return on Investment: Rework & Polish Savings

| Project Shape | Net Effect | Measured Repository Evidence | Full-Cycle Time / Spend Estimate |
| :--- | :--- | :--- | :--- |
| **Throwaway scripts / tiny fixes** | Heavy process is **net negative** (skip or use Light 1.1x–1.4x) | `standard` small-fix path bypasses Gate 1 and heavy review | Avoiding ceremony is what saves time here |
| **Medium/long iterative projects** (`standard` features/milestones) | **Major time savings; total spend break-even or lower** | v4.0 Go A/B: **-20.5% code volume** (1,550 vs. 1,950 LoC), unified lint issues **11 -> 0**, 2 real bugs caught by commit gate; `cfgmask` Gate 1 cut 2 heavy fake requirements upfront | **Est. 40%–70% less human debugging and direction rework time**; unaudited builds that hit 1–2 full-module rewrites quickly compound to 4x–8x+, making total tokens break-even or **30%–50% lower** |
| **Security-critical systems** (`strict`) | **Trades upfront checks for incident prevention** | Mechanical sealing blocks `--no-verify`, partial staging, and downgrade tampering; checklist targets IDOR/overflow/masking flaws | Priced against avoiding one catastrophic security breach or ledger rework, not saving routine tokens |

### Honest Boundaries
1. The repository has **150+ automated checks** and **1.5k–1.95k LoC A/B runs**, but has **not yet run multi-week multi-team longitudinal trials** — the 40%–70% rework time and 30%–50% lifecycle token estimates above are engineering projections grounded in measured code-reduction rates.
2. Even under `strict`, a weak reviewer lacking targeted security tests can still miss deep logic bugs (observed in the v4.0 A/B run); final human judgment on high-risk changes remains essential.
