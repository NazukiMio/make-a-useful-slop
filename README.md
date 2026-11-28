# MakeAUsefulSlop v0.6.0

English | [中文版 README](docs/human/README.zh-CN.md) · [Quick Start](START.md) · [Cost / Quality / Time](docs/human/COST-QUALITY-TIME.md) · [Cross-Tool Setup](docs/human/HARNESS-INSTALL-PROMPT.md) · [Plugin Charter & Forging](docs/plugin-forging.md) · [Self-Hosting](docs/human/SELF-HOSTING.md) · Prior Benchmarks: [EN](docs/human/test-report.md) | [中文](docs/human/test-report.zh-CN.md)

> **Can't run commands?** Hand this folder to your AI tool (Claude Code, Codex, …) and say: "Install MakeAUsefulSlop for yourself by following INSTALL.md". It installs itself and tells you what to click next.

**I get it — vibe coding is too fast, the feedback is too addictive, and it feels amazing.**

**And because we can't stop, we are piling floors onto GitHub's mountain of slop at exponential speed.**

**So I wrote this workflow — to stop one casual idea from letting an AI help you churn out 20,000 lines of slop.**

---

MakeAUsefulSlop is a skill for AI coding combining **anti-fake-requirement filtering + design critique + quality review + lightweight Git gates**. At its core, it is an SOP built around better vibe coding: **establish good inputs before writing code, repeatedly verify and cut fake requirements while building, stop mid-build itchiness from bolting on bloatware, and bring in security checks and audits whenever the project actually calls for them.**

---

## What Pain Points Does It Solve?

1. **Bare natural language is the only input**: One-sentence coding sounds magical, except AI hallucinations amplify the ambiguity infinitely when there are no boundaries or concrete examples.
2. **Endless ideas + an agreeable AI**: While the AI writes code, you have idle time to overthink — so you get more and more ideas, and an overly agreeable AI happily piles up the slop for you.
3. **AI mistakes comments for real code**: AI wasn't born knowing how to code; it just keeps predicting the next token. Agents use comments as escape hatches to excuse broken code — and those bad comments sit inside the codebase like hidden prompts that fool the next reviewing AI. The slop becomes the elephant in the room.
4. **Zero big-picture awareness**: As code grows and context stretches out, AI attention scatters, forgets what the project was trying to win on, and wanders into strange directions.
5. **Security at two broken extremes**: Left to raw habit, you get either zero security checks at all or bank-vault gates bolted onto a tiny local script.

## How It Solves Them

1. **Start from planning**: We start from a plan — have the agent send a short questionnaire to sharpen your thoughts, pull good reference cases for you to inspect, run an upfront quality sanity check, and seed clean examples as healthy soil before growing features.
   ~~*Get the rules straight first so the road gets wider, not narrower; spend an extra ten minutes talking rather than dirtying the input and burning out fixing it later.*~~

2. **Mid-task drop-in ideas?**: Teach the agent to put a question mark first and challenge you instead of acting as a yes-man — check whether the new idea actually fits the main goal or just derails it, and park unqualified/unneeded ideas into a separate backlog doc.

3. **Comments doing the talking?**: Use soft rules to curb chatty AI comments, and pair them before kickoff and at review time with deterministic language lint rules that block useless comments outright.

   *~~You aren't even reading the code line by line anymore — who exactly are those flirty little comments written for?~~*

4. **Checkpoint reviews**: Make the AI slow down at real milestones, bring in testing and reviewing agents, and repeatedly challenge both itself and you: *What works well? Is this a fake need? Where is the friction? Is this just vanity engineering? Why would a user actually stick around? Where is the AI hallucinating — and where is the human hallucinating?* Every review must cite real evidence rather than making things up.
   *~~Yes, you read that right: humans hallucinate way worse than AI, mostly on architecture decisions that matter ten times more.~~*

5. **Agents stop flying blind**: Give agents runtime tools so they launch and interact with the real app like a human tester for end-to-end verification (when the host harness supports those tools).

6. **Right-sized security**: Screen lightweight security boundaries upfront and decide whether deeper checks are actually needed — let security rigor grow with what the project handles.

7. *~~**Wait — the guardrails still didn't stick?!**~~*: When a reviewer finds issues and human fixes intervene, don't stop at a one-line patch for recurring syntax/boundary failures — turn them into deterministic lint rules, strict types, or architecture boundaries.

## What You Get

1. **Shift what humans inspect**: Read less line-by-line boilerplate and focus instead on grounded review reports and concrete verification outputs.
   ~~*Even if I didn't say so, you wouldn't read every line anyway — might as well look at proof that is actually informative.*~~
2. **Respect human attention**: Human focus is just as scattershot as an agent's — or worse, quick to fixate or forget. Having the agent ask crisp targeted questions lowers cognitive load and makes decisions clearer.
3. **Far fewer fake requirements**: Vibe coding loves stacking unused features, overbuilt security theater, and vanity "user journeys" that get clicked once on install day and never again over the next 365 days. We make the agent cut them ruthlessly.
4. **Catch what you missed**: While fake needs explode, real user gaps get overlooked. Most people using coding agents are just cloning themselves and getting an echo chamber instead of real team pushback. Making the agent less obedient surfaces those blind spots.

## How v0.6.0 Works Under the Hood (Technical Details)

1. **`procedures/product-critique.md` (10s Screen, Short Quiz & Parked Ideas)**: Before writing source code, run a 10-second security boundary screen, proactively send a 3–5 question intake quiz to sharpen fuzzy ideas, and examine 1–2 real reference tools for patterns and pitfalls (strictly without copying enterprise scaffolding into small projects). Critique across Product / User / Engineering lenses into `docs/spec/01-scope.md` and `docs/spec/02-arch.md`, and stop at **Gate 1** for human approval. Mid-task feature creep makes the agent stop and ask first, then parks the idea in `docs/spec/deferred.md` (`<!-- COLD-STORAGE: DO NOT LOAD UNLESS HUMAN EXPLICITLY ASKS -->`, excluded from coding context unless the human explicitly asks to review it).
2. **`.guardrails/` & `templates/` (Code Hygiene & Commit Gates)**: On every `git commit`, `commit-gate.sh` and `comment-guard.py` mechanically block conversational/escape-hatch comments (cutting off AI comment collusion), inline suppressions (`//nolint`, `@ts-ignore`, `# noqa`, `pylint: disable`, `#![allow(`, etc.), silent error swallowing (Go `nilerr`/`errorlint`, Python `BLE001`/`S110`, TS `no-empty`/`no-floating-promises`; before a project has its own lint config, a built-in check still catches a catch-all Python `except` or an empty JavaScript `catch` that neither handles, logs nor re-raises), partial-staging mismatches, `--assume-unchanged` or external symlinks hiding code, and module import violations.
3. **`procedures/slop-audit.md` (Runtime Proof + Cross-Model Review)**: When the host supports browser/CDP or CLI execution, the builder launches the app like a human tester to gather real interaction outputs, errors/screenshots, and boundary tests first. A fresh read-only reviewer (ideally from a different model family) reads **runtime artifacts + `01-scope.md` BEFORE touching `git diff <diff_base>..HEAD`**. Every finding requires runtime proof or `file:line` grounding, fake in-memory mocks cannot pass for real integration/E2E coverage (missing real dependencies must be explicitly flagged), verdicts use `BLOCK / NEEDS_DECISION / PASS`, and reviews cap at 2 rounds to stop over-polishing.
4. **`procedures/security-check.md` & `.guardrails/verify.sh` (On-Demand Security Escalation)**: Lightweight `standard` skips gate-config locking and treats `gitleaks` as run-if-installed / warn-if-missing. As soon as changes touch auth, billing/money, PII, public write endpoints, `high_risk_paths`, or `strict`, full `gitleaks`, rule-hash locking, `verify.sh --since <base>` (schema 0.5 self-validated), and zero-waiver security checks (IDOR, integer overflow, secret masking/error echoes, exposed test hooks) turn on automatically.
5. **`procedures/guardrail-forger.md` & `lang-forge.md` (Linter Setup & Promotion)**: Configures stack lints and boundary rules verified with `/tmp` probes; promotes recurring syntax or boundary mistakes into lint rules (`guardrail-forger.md` section 2) only after **>= 2** occurrences (no bloating linters over one-off taste tweaks). Languages beyond Go / Python / TS wire 4-layer checks via `lang-forge.md`.

## Honest Talk: Token Cost & Over-Refinement

~~**Aren't you afraid of burning tokens?**: Sure, but I'm way more afraid of rewriting a mountain of slop three times over. Better to write less code cleanly than trash the workflow — slower at first, way fewer headaches later.~~

**Making AI ask questions first, run real integration tests, and bring in a second reviewer burns more tokens than saying "build me X" in one prompt** — you are trading machine verification cost upfront to avoid rebuilding thousands of lines later. Across larger benchmarks, roughly 70% of verification-driven token usage goes into testing and reviewing, and under 30% into writing code.

For small fixes and small tools, though, cranking up multi-round review backfires — just like changing a multiple-choice answer five times only to realize your first instinct was right, burning extra tokens for a worse answer.

So MakeAUsefulSlop matches effort to task size:

- **Light package (toy pages, single-file scripts)**: no gate; zero-token local checks and one optional requirements check.
- **Medium package (default for UI, CLI, and everyday tools)**: Small edits take the fast track (write failing test -> minimal fix -> commit gate, no heavy review rounds). At milestones, evaluate past design choices and deferred ideas across multiple lenses plus real runtime results; security rigor scales with what the code touches.
- **Heavy package (Auth, billing ledgers, multi-tenant backends, core libraries)**: Mandatory `gitleaks`, tamper-checked, locked `.guardrails/` config + `verify.sh` report verification, and cross-model `slop-audit` + `security-check` on every code change.
- **You keep the steering wheel**: Whether it is a major app or a small script, the workflow recommends a package, and you can add or drop its parts (independent review, security check, structure check, …) at any time; see [START](START.md#step-3-development-playbook--how-to-open-your-first-conversation).

## Run a 60-Second Self-Test First

This script **does not modify your global plugins or any real repository**: it spins up disposable Git repos inside `/tmp`, runs 150+ end-to-end checks (commit gate, comment blocking, silent error swallowing, anti-bypass regressions, schema 0.5 validation, per-client install isolation, plugin hook & upgrade verification, and file line budgets), and cleans up `/tmp` automatically so you can verify your local setup in 60 seconds before installing.

```bash
bash tests/guardrail-selftest/run.sh
# Optional: include TypeScript ESLint/tsc cases (requires typescript <= 6)
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

Next: **[Quick Start (START.md)](START.md)** — new here? read its **Step 3: Development Playbook** first · **[Cross-Tool Setup Guide](docs/human/HARNESS-INSTALL-PROMPT.md)** · **[Plugin Charter & Forging](docs/plugin-forging.md)** · **[Self-Hosting Guide](docs/human/SELF-HOSTING.md)**.

## Repository Structure

```text
MakeAUsefulSlop/
├── README.md                          # English overview
├── START.md                           # English quick start
├── .guardrails/                       # Git commit gate, verify.sh, comment-guard.py & schema 0.5
├── templates/                         # Go / Python / TS base lint configs + downstream CI workflow
├── skills/make-a-useful-slop/         # Cross-client skill package (v0.6.0)
│   ├── SKILL.md                       # Entry router (<=30 lines)
│   ├── profiles/{standard,strict}.md  # Two-level workflow rules
│   ├── procedures/                    # bootstrap / product-critique / guardrail-forger / lang-forge / verify-forge / slop-audit / security-check / plugin-forge / model-routing
│   ├── adapters/{gemini,claude,codex}.md
│   └── resources/                     # Synced 0-diff copy of .guardrails/ + templates/
├── scripts/
│   ├── install-skill.sh               # Skill & native plugin installer, --upgrade & --sync helper
│   ├── lib/handoff_core.py            # Shared verification-report & Git handoff check core
│   ├── lib/commit_guard.py            # Shared git commit --no-verify / core.hooksPath detector
│   ├── antigravity-plugin/            # Antigravity root hooks.json, maus_hook.py & maus-reviewer agent
│   ├── claude-plugin/                 # Claude Code manifest, maus_hook.py, maus-reviewer agent & upgrade packager
│   └── codex-plugin/                  # Codex marketplace manifest, handoff hooks & upgrade packager
├── tests/guardrail-selftest/          # End-to-end sandbox regression, plugin & red-team suite
└── docs/                              # Bilingual human guides, plugin docs, prior reports & audit archive
```

## Honest Boundaries

- **Local Git hooks catch slips, not deliberate terminal bypasses**: `--no-verify` is a standard Git flag (`git commit --no-verify`) that tells Git to skip all local `pre-commit` hooks. Because a local coding agent runs terminal commands inside your workspace with the same shell and file write permissions you have, a corner-cutting model can technically pass `--no-verify` or edit `.guardrails/` locally. For high-risk repos, real tamper resistance comes from remote protected-branch CI (`templates/github/workflows/verify.yml`) plus `CODEOWNERS` locking `.guardrails/`.
- **Process rigor still depends on host client capabilities**: Mechanisms like intake quizzes, live browser/CLI walkthroughs, fresh read-only cross-model reviewers, and keeping `docs/spec/deferred.md` out of coding context rely on skill discipline and whether your client supports subagents and browser/runtime tools. When the host lacks a capability, the workflow enforces honest disclosure of what real environments went untested rather than faking a full closed loop.
- **Review amplifies your judgment — it cannot replace your direction**: This SOP cuts fake requirements, blocks sycophantic feature bloat and sloppy shortcuts, and surfaces real tradeoffs as `NEEDS_DECISION` items for you — but deciding whether something is worth building and feels right still belongs to you.
