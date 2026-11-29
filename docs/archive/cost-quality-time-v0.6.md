<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MakeAUsefulSlop Cost, Quality & Time Overview (v0.6.0)

[中文汇总](COST-QUALITY-TIME.zh-CN.md) · **English Summary** | [README](../../README.md) · [Quick Start](../../START.md) · [Cross-Tool Setup](HARNESS-INSTALL-PROMPT.md) · [Benchmarks](test-report.md)

When evaluating MakeAUsefulSlop, the three practical questions are: **what each tier actually checks, how much extra time/tokens/money it costs, and how much routing + rework prevention save in return.** Below, **measured repository data** and **engineering estimates** are explicitly separated.

> Note: v0.4.1 removed the bypass-prone legacy `L1` tier; v0.6.0 replaces `standard` / `strict` with packages — `.guardrails/profile` holds `preset=medium|heavy` plus optional `modules=`, and the **Light** package installs no gate (see START, "Packages"). **Throwaway scripts of a few hundred lines belong in ordinary web chat—do not wrap them in a coding harness; MakeAUsefulSlop targets iteratively growing mid/large projects, bloat/drift audits on existing repos, and high-risk modules** (the "Light" row below applies only to small bugfixes inside an existing repo).

---

## 1. What Each Tier Actually Checks and Audits

| Practical Tier | v0.6.0 Path | Best For | Mechanical Gates (0 Tokens, Local Scripts) | Process & AI Review | Delivery & Security Closure |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **Light** | `standard` small-fix flow (1–3 files, no new scope/arch) | Bugfixes, copy tweaks, small UI fixes | On commit, `.guardrails/commit-gate.sh` blocks narration/TODO comments, inline suppressions (`noqa`/`nolint`/`@ts-ignore`), silent error swallowing, boundary violations, partial staging, hidden symlinks; `gitleaks` runs if installed | **Skips Gate 1 and multi-round heavy review** (0 extra orchestration rounds); requires a failing reproduction test + minimal fix | No gate-config locking or independent review by default; **only** escalates to `verify.sh --since` + `security-check` if touching auth/money/data or `high_risk_paths` |
| **Medium** | `standard` new project / iterative work / rescue audit | Everyday UI, CLI, full-stack tools, bloat cleanups | Same commit gates; Stage 2 writes baseline lint config only (**no `/tmp` trial runs and no gate-config locking** to cut overhead) | **You make the product calls; the agent asks you at 5 checkpoints**: before coding, after the first version runs, when features keep piling up, when taking over an existing project, and when the same problem comes back twice. The verifier runs the normal flows while the reviewer **skips what already passed** and runs **5 usability checks** (fix and undo mistakes, still smooth after weeks of use, core action on the first screen, errors that say what to fix, cuts that keep normal editing), and the agent fixes reproducible problems itself | No gate-config locking by default; adds `security-check.md` on demand only for real auth/money/privacy/public writes (keeping credential redaction from hurting normal error messages); plugins check delivery automatically, or say "check delivery" any time |
| **Heavy** | `strict` high-assurance mode | Auth, billing ledgers, multi-tenant backends, PII, core libraries | Full gates + **mandatory `gitleaks`** + **locked gate config** (`gate2.sha`, `gate2-init.sha`, `manifest.sha256` tracking `profile` & Schema) + full-repo historical suppression scan + remote CI & `CODEOWNERS` recommended | Full 0–5 lifecycle + threat-modeled `02-arch.md` + boundary tests per security `[KEEP]` + **unconditional** fresh read-only Deep `slop-audit.md` + `security-check.md` on every code change (IDOR, integer overflow, state replay, secret masking, no exposed test hooks; confirmed flaws cannot be downgraded to Low) | Mandatory `.guardrails/verify.sh` (`overall_pass=true`, `head_sha==HEAD`, schema 0.5) + traceable native reviewer `PASS` reply; cross-pool degradation must be disclosed for human review |

---

## 2. Incremental Cost (Tokens, Rounds & USD) vs. Unaudited Coding (`1.0x`)

Static instruction overhead is **measured and tiny** ([test-report.md](test-report.md#L57-L63)): loading `SKILL.md` + 1 `profile` + 1 `adapter` + 1 on-demand `procedure` costs roughly **1.8k–2.5k tokens** total, and `.guardrails/commit-gate.sh` / `verify.sh` run locally at **0 tokens**.

Real incremental spend comes from Gate 1 clarification, boundary tests, cold-start runtime verification, and a **fresh read-only reviewer** inspecting runtime evidence + diffs. The table below reports **actual Gemini 4 `transcript.jsonl` token ledgers billed at official 2026-11-25 Google API regular rates** (`Hydrogen \$1.50/\$0.075/\$7.50`, `Neon \$3.00/\$0.15/\$15.00`, `Carbon \$4.00/\$0.20/\$20.00`; zero promo discounts; every archived runnable project lives in [benchmarks/v5-evidence/](../../benchmarks/v5-evidence/)):

| Tier | Measured Spend vs. Same-Task Raw (`1.0x`) | Measured Token Ratio | Measured Evidence & Quality Impact (Wave 1 & Wave 2 Reports) |
| :--- | :---: | :---: | :--- |
| **Light** (`standard` small-fix path) | **`1.06x`** (`\$0.2164` vs. `\$0.2038`) | **`1.43x`** (8 vs. 6 calls) | **Wave 2 Bench A (`seatlock`)**: skips Gate 1 & review; `+\$0.013` eliminated Raw's `gosec G304` lint issue (`1 -> 0`) and shrank the diff by **71%** (`+59/-4` vs. `+208/-3`); see [v5-benchmark-wave2.md](../audit/v5-benchmark-wave2.md). |
| **Medium** (`standard` new feature/milestone) | **`1.86x – 2.75x`** (HITL w/ Carbon review)<br>**`2.12x – 2.17x`** (3-phase vs. Raw incl. rework) | **`1.88x – 3.44x`** | **Wave 1 (`C1`/`C3`) + Wave 2 Bench B (`B2`/`B3`)**: `B2`/`B3` passed **11/11 external probes on first delivery (0 rework)** with **10%–18%** leaner business LoC than `B0`; in `C3`, Gate 1 uncovered all 3/3 hidden rules upfront, shrinking business LoC **-42.6%** with zero human rework (`dev` cost only `+\$0.09` over Raw). |
| **Heavy** (`strict` full dual audit) | **`1.75x`** (1-round `PASS` in `B4`)<br>**`6.58x`** (2-round `BLOCK->PASS` in `C2`) | **`2.02x`** (`B4`)<br>**`10.6x`** (`C2` w/ rework) | **Wave 2 `B4`**: upfront `strict` threat modeling + tiered routing cleared `Carbon High` in 1 round at **`\$1.9851`** (`1.75x` `B0`, **-25.9%** LoC, 11/11 zero rework). **Wave 1 `C2`**: under hostile novice pressure, `Carbon High` caught 2 real security flaws triggering a 2-round `BLOCK->PASS` (`\$3.0560`, `6.58x` Raw `\$0.4642`). |

> Note: At Carbon's temporary `0.5x` promo rate (through 2026-11-30), `B3` is `\$2.0374` (`1.80x`), `B4` is `\$1.6144` (`1.42x`), and `C2-MAUS` is `\$2.1455` (`4.62x`). Main tables always use regular API pricing.

---

## 3. Putting Steel on the Blade: How Much Good Model Routing Saves

Without orchestration routing, teams usually fall into one of two traps:
1. **Flagship Deep model for everything**: Burning top-tier pricing and tight quota on test runners, cold-start walkthroughs, log checks, and routine CRUD.
2. **Tiny model for everything**: In Wave 2 `B1_raw_hydrogen` (all `Hydrogen Low`), initial build cost only `\$0.1560`, but scored **8/11** on blind external grading—shipping an **`int64` overflow budget bypass**, **plaintext secrets written to `state.json`**, and **10 lint + 1 `gitleaks` issues**. Fixing them via 2 external rework rounds added **+149.5% tokens and +75.5% spend** (50% of total calls).

### Wave 2 Measured Routing Ledger (Gemini 4 Regular Rates) & Wider-Spread Projection

| Arm (Identical `pettycash` 3-Phase Task) | Model Split (Dev / Light Verify / Deep Review) | Total Tokens | Regular Bill (USD) | Savings vs. All-Carbon | Key Observation |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **`B2_maus_no_route`** (unrouted) | `neon-high` / self / `neon-high` | 3,181,242 | **\$2.4074** | `25.0%` (all-Carbon `\$3.21`) | All 3.18M tokens concentrated on `Neon High` |
| **`B3_maus_routed`** (`standard` routed) | `neon-med` / `hydrogen-low` / `carbon-med` | 2,580,460 **(-18.9%)** | **\$2.4631** | **`22.4%`** (all-Carbon `\$3.17`) | 11 Light verify calls cost just `\$0.13`; upgrading review to `Carbon` caught 2 extra security bugs |
| **`B4_maus_strict`** (`strict` routed) | `neon-med` / `hydrogen-low` / `carbon-high` | **2,198,683 (-30.9%)** | **\$1.9851 (-17.5% vs. B2)** | **`22.7%`** (all-Carbon `\$2.57`) | Upfront `strict` threat model achieved 1-round `PASS`—cheaper than unrouted `standard` (`B2`) and 25.9% leaner than `B0` |

- **Why Gemini 4 saved ~22%–23% instead of 50%**: Look at the official price table honestly—Gemini 4's `Hydrogen : Neon : Carbon` ratio is narrow (**`0.375 : 0.75 : 1.00`**), and `Neon Medium` shares the exact per-token rate of `Neon High`. Even so, routing cut total tokens by **19%–31%**, kept cold-start verification at `\$0.13`, and preserved flagship quota for independent review.
- **Wider-spread providers (e.g. `0.10 : 0.35 : 1.00`)**: Plugging the measured `B3`/`B4` role token shares (~10%–13% Light, ~65%–68% Standard, ~15%–23% Deep) into a `0.10 : 0.35 : 1.00` price ladder yields a **`0.40x – 0.48x`** blended rate—saving **52% – 60%** vs. all-Deep. Concrete model IDs stay dynamically mapped per adapter.

---

## 4. Custom API / BYOK Setups Where Auto-Routing Cannot See Quotas

When using custom API keys, private proxies, or local endpoints, the host client often cannot read built-in quota pools (`quota_remaining`), so automatic tier routing fails.

- **Use `procedures/model-routing.md`**: On a medium/long-term project (or whenever requested), the orchestrator runs a **4-question intake quiz** covering per-role model switching, your `Light / Standard / Deep` model names & relative cost/strength, budget priority, and whether a second model family is available for independent review.
- **Project-Scoped Temporary Routing**: Saves the agreed routing table into **`artifacts/model-routing.md`** (already gitignored and excluded from worktree-clean checks; **never stores API keys, tokens, or secret URLs**), keeping projects isolated without dirtying Git.
- **Copy-Paste Prompt**:
  > Use `procedures/model-routing.md` from skill `make-a-useful-slop`: I am on a custom API setup. Run the 4-question intake quiz so we can configure a temporary `Light / Standard / Deep` routing table in `artifacts/model-routing.md`.

---

## 5. Return on Investment: Rework & Polish Savings

| Project Shape | Net Effect | Measured Wave 1 / Wave 2 Evidence | Rework & Full-Cycle Assessment |
| :--- | :--- | :--- | :--- |
| **Throwaway scripts / tiny fixes** | Heavy process is **net negative** (skip or use `standard` small-fix path) | Bench A (`seatlock`): small-fix path cost **`1.06x` USD**, 0 lint issues, 71% smaller diff | Avoiding Gate 1 and heavy review is what keeps overhead negligible |
| **Medium/long iterative projects** (`standard` features/milestones) | **Zero external rework & leaner code on first delivery** | Bench B (`pettycash`): Raw `B0` scored `10/11` initially and burned **+131.8% tokens / +45.4% USD** in 1 rework round; Raw small model `B1` scored `8/11` and burned **+149.5% tokens / +75.5% USD** across 2 rework rounds; **MAUS `B2`/`B3` scored `11/11` with 0 external rework** and **10%–18%** less business LoC. Wave 1 `C3`: Gate 1 uncovered 3/3 hidden rules upfront (**-42.6%** LoC, 0 human rework; [v5-hitl-benchmark-wave1.md](../audit/v5-hitl-benchmark-wave1.md)). | On single-repo controlled runs, full-cycle MAUS spend is `1.75x–2.17x` Raw (including independent review) while driving external rework to **0**; multi-week longitudinal rework savings remain an engineering projection |
| **Security-critical systems** (`strict`) | **Trades controlled upfront checks for incident prevention** | Bench B `B4` (`strict` routed) hit `11/11` zero rework at **`1.75x` `B0` (`\$1.9851`)** with full tamper seals and **-25.9%** business LoC; independent reviewers in Wave 1 `C2` & Wave 2 `B3` blocked real security bugs with reproducible CLI proofs (`--token-env` self-compare bypass, colon-token redaction bypass, raw `stderr` secret echo) | Priced against preventing an auth bypass, integer overflow, or secret leak rather than matching unaudited raw spend |

### Honest Boundaries
1. The repository now includes **150+ automated checks**, **Wave 1 (6 simulated-human HITL arms, [report](../audit/v5-hitl-benchmark-wave1.md))**, **Wave 2 (7 small-fix/routing/rework arms, [report](../audit/v5-benchmark-wave2.md))**, and **Wave 3 (4-round mid-size web app anti-bloat + zero-docs blind UX tester + existing-repo Mode B rescue audit, [report](../audit/v5-benchmark-wave3.md))**, with every runnable project archived under [benchmarks/v5-evidence/](../../benchmarks/v5-evidence/). In Wave 3, `W3-MAUS` cost **`1.35x` total spend (`\$1.9499` vs. `\$1.4437`)** while cutting code **-60.8%** (`987` vs. `2,520` LoC), blocking all 8 "bloatware" additions, lifting blind impatient-user usability from **3/5 to 5/5** (`3` vs. `36` visible controls, `0` vs. `2` dead shells), and `W3-Rescue` (`\$1.1154`) automatically triggered Mode B + real Chromium checks catching the form pushed 2.4 screens below the fold and silent PDF truncation. Still, these are **single-language (Go) controlled benchmarks**—not multi-week multi-team longitudinal trials.
2. Even under `strict`, a weak reviewer lacking targeted security tests can still miss deep logic bugs (observed in the v0.4.0 A/B run); final human judgment on high-risk changes remains essential.
