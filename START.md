<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Quick Start (v0.5.1)

[README](README.md) · **English** | [中文快速上手](docs/human/START.zh-CN.md) · [Cost / Quality / Time](docs/human/COST-QUALITY-TIME.md) · [Cross-Tool Setup](docs/human/HARNESS-INSTALL-PROMPT.md) · [Self-Hosting](docs/human/SELF-HOSTING.md) · Prior Benchmarks: [EN](docs/human/test-report.md) | [中文](docs/human/test-report.zh-CN.md)

Install MakeAUsefulSlop globally **for the client you use**, then turn it on per project (`standard` by default; `strict` only when auth/money/data boundaries require it). Users always keep full control to step between `standard` and `strict` at any stage. *(Skip this framework for tiny throwaway scripts.)*

---

## Step 0: Check Everything Works Locally (60s)

This script touches **zero** real repositories or global plugins: it spins up temporary git repos in `/tmp`, runs 150+ checks (commit gate, comment filter, silent error swallowing, bypass regressions, schema 0.5 report validation, per-client isolation, line budgets), and deletes `/tmp` automatically.

```bash
bash tests/guardrail-selftest/run.sh
# Optional: include TypeScript ESLint/tsc tests (requires typescript <= 6)
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

## Step 1: Install Globally (Lightweight Skill or Native Plugin)

| Client | Lightweight Skill (Tier 1) | Native Plugin (Tier 2) |
| :--- | :--- | :--- |
| **Antigravity** | `bash scripts/install-skill.sh --target antigravity-skill` (`~/.gemini/config/skills/...`) | `bash scripts/install-skill.sh --target antigravity` (`~/.gemini/config/plugins/...`, see [antigravity-plugin.md](docs/antigravity-plugin.md)) |
| **Codex** | `bash scripts/install-skill.sh --target codex` (`~/.codex/skills/...`) | `bash scripts/install-skill.sh --target codex-plugin --dest <marketplace_dir>` (see [codex-plugin.md](docs/codex-plugin.md)) |
| **Claude Code** | `bash scripts/install-skill.sh --target claude` (`~/.claude/skills/...`) | `bash scripts/install-skill.sh --target claude-plugin --dest <marketplace_dir>` (see [claude-plugin.md](docs/claude-plugin.md)) |
| **Markdown-only IDEs (Cursor, Windsurf, etc.)** | `bash scripts/install-skill.sh --target custom --dest <path> --markdown-only` (set `MAKEAUSEFULSLOP_HOME=<repo-path>`) | Stay on Skill unless host supports plugins/hooks; see [plugin-forging.md](docs/plugin-forging.md) |
| **Any other tool** | Use [HARNESS-INSTALL-PROMPT.md](docs/human/HARNESS-INSTALL-PROMPT.md) | Use the Plugin Forging prompt in [HARNESS-INSTALL-PROMPT.md](docs/human/HARNESS-INSTALL-PROMPT.md) |

*(Use `--dry-run` to preview without writing files.)*

## Step 2: Check Host Tools

Run `.guardrails/commit-gate.sh --doctor` inside MakeAUsefulSlop:
- **Core**: `git`, `python3`, `jq`. (`gitleaks` is **optional** in lightweight `standard` — run if installed, skipped with a note if absent — and **required** in `strict` or when `high_risk_paths` is set.)
- **By stack**: Go (`go`, `golangci-lint` v2) · Python (`ruff`, `mypy`) · TypeScript (`bun` or `npx`).

## Step 3: Copy-Paste Prompts for Your Target Project

Open your target project directory and pick the prompt matching your task:

- **New project or major feature (`standard` default — UI, CLI, everyday tools)**:
  > Use skill `make-a-useful-slop`: initialize this repo as **`standard`** (`procedures/bootstrap.md`), then run `procedures/product-critique.md` — run a 10s security screen, send me a 3–5 question intake quiz to clarify intent, study 1–2 reference tools for patterns only (no heavy scaffolding), run the 5-part critique across product/user/engineering lenses, write `docs/spec/01-scope.md` & `02-arch.md` (parking deferred items in `docs/spec/deferred.md`), and STOP at Gate 1 before writing source code. Goal: `<describe what you want to build>`

- **Small bugfix on an existing `standard` repo (Fast Path, 1–3 files)**:
  > Use skill `make-a-useful-slop`: follow the `standard` small-fix path (reproduce or write a failing test -> minimal fix -> `.guardrails/commit-gate.sh`; only add `.guardrails/verify.sh --since <base-sha>` + `security-check.md` if touching auth/money/data). Fix: `<describe the bug>`

- **Milestone verification & review (`slop-audit`)**:
  > Use skill `make-a-useful-slop`: drive the real CLI/UI and run all tests first (no fake in-memory mocks passing for E2E; disclose any missing real environment), then launch a fresh read-only `procedures/slop-audit.md` review (reading runtime evidence + `docs/spec/01-scope.md` before `git diff`), adding `procedures/security-check.md` if security boundaries apply.

- **Security-critical / payment / multi-tenant backend (`strict`)**:
  > Use skill `make-a-useful-slop`: initialize as **`strict`** (optional `high_risk_paths=internal/auth/**,internal/billing/**`), complete `product-critique.md` and stop at Gate 1, seal `.guardrails/`, and before delivery run `.guardrails/verify.sh` + fresh read-only `slop-audit.md` + `security-check.md`. Goal: `<describe your system>`

## Day-2 Operational Reference

| Situation | How It Works |
| :--- | :--- |
| **Unrequested feature pops up mid-task** | `product-critique.md` triggers the Anti-ADHD brake in <=5 lines and appends parked ideas into cold-storage `docs/spec/deferred.md` (never loaded into coding context by default). |
| **Reviewing previously deferred ideas** | Explicitly tell the agent: *"Check `docs/spec/deferred.md` and summarize what ideas we deferred earlier."* |
| **Silent-error lint failure (`nilerr`, `BLE001`, `no-empty`)** | Base lint configs reject swallowing or ignoring errors silently; handle, wrap, or explicitly propagate the error. |
| **Adding Rust, Shell, SQL, Ruby, C++** | Staging a new extension prompts `Invoke skill 'make-a-useful-slop' (procedure: lang-forge)` to wire stack checks. |
| **Small UI tweak on a repo that also has `internal/auth/`** | Run `.guardrails/verify.sh --since <pre-task-sha>` so only files changed in this task trigger `security-check`. |
| **Legitimate one-line linter exception** | Human adds one `relative/path:exact-substring` line in `.guardrails/approved-suppressions.txt`. |
| **AI repeats the same syntax mistake >= 2x** | Ask for `guardrail-forger` **Mode B** to harden it in priority order: architecture isolation -> strong types -> lint with fix guidance -> regression tests -> docs last. |
| **Cold-start agents keep guessing how to run/test the app** | Use `procedures/verify-forge.md` to generate & maintain `docs/spec/verify-playbook.md` so reviewers replay normal & edge paths without human relay. |
| **Local `git commit --no-verify` bypass risk** | Agents with local terminal access share your shell permissions; enforce remote CI (`templates/github/workflows/verify.yml`) + `CODEOWNERS` locking `.guardrails/` on protected branches. |
| **Upgrading Skill -> Plugin or forging for another client** | Start with the Lightweight Skill, then invoke `procedures/plugin-forge.md` (following [plugin-forging.md](docs/plugin-forging.md)) or use the forging prompt in [HARNESS-INSTALL-PROMPT.md](docs/human/HARNESS-INSTALL-PROMPT.md). |
| **Upgrading after `git pull`** | Run `bash tests/guardrail-selftest/run.sh`, then re-run `bash scripts/install-skill.sh --target <client>` (Antigravity preserves existing `handoff_mode` unless `--handoff-mode` is passed; Codex plugins use `--target codex-plugin --dest <marketplace_dir> --upgrade` and re-review Hook trust). |
