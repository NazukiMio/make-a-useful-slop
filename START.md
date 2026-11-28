# Quick Start (v0.6.0)

[README](README.md) · **English** | [中文快速上手](docs/human/START.zh-CN.md) · [Cost / Quality / Time](docs/human/COST-QUALITY-TIME.md) · [Cross-Tool Setup](docs/human/HARNESS-INSTALL-PROMPT.md) · [Self-Hosting](docs/human/SELF-HOSTING.md) · Prior Benchmarks: [EN](docs/human/test-report.md) | [中文](docs/human/test-report.zh-CN.md)

> **Can't run commands?** Hand this folder to your AI tool (Claude Code, Codex, …) and say: "Install MakeAUsefulSlop for yourself by following INSTALL.md". It installs itself and tells you what to click next.

Install MakeAUsefulSlop globally **for the client you use**, then turn it on per project. The agent recommends a package — light, medium, or heavy — and you can add or drop parts of it at any stage. *(Skip this framework for tiny throwaway scripts.)*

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
- **Core**: `git`, `python3`, `jq`. (`gitleaks` is **optional** in the medium package — run if installed, skipped with a note if absent — and **required** in the heavy package or when `high_risk_paths` is set.)
- **By stack**: Go (`go`, `golangci-lint` v2) · Python (`ruff`, `mypy`) · TypeScript (`bun` or `npx`).

## Step 3: Development Playbook — How to Open Your First Conversation

**1. Opening line (copy it; no file names or commands to remember)**
> Use make-a-useful-slop to help me build: `<one sentence about what you want>`

The agent first asks you at most two questions, remembers the answers, and does not ask again. By default the first conversation asks at most 3 questions in total (the two setup questions plus one direction check); everything else waits until it is actually needed.

**2. The two setup questions**
- **Which package?** The agent first checks in 10 seconds whether the project touches accounts, money, private data, or public writes, then recommends a package with a one-line reason. Reply "OK" and it starts; or adjust it, e.g. "no independent review" or "just a light security check".
- **How should the agent report to you?** Here is the same issue written three ways — pick the one you find easiest to read:

| Style | The same issue, written this way |
| :--- | :--- |
| **Plain** (recommended) | Once you delete a record there is no way to get it back, so one slip loses it forever. For example, deleting last month's bill means typing it in again. I suggest an "Undo" button — want it? |
| **Balanced** | Deleting a record cannot be undone; a mistaken delete is permanent (affects the list page with the delete button). Suggest a 5-second undo prompt — add it? |
| **Technical** | `DELETE /records/:id` hard-deletes with no soft delete or undo window; repro: delete any record and refresh. Suggest soft delete + toast undo. |

Your reporting style and reply language are stored on your own machine (`~/.config/make-a-useful-slop/prefs.json`) and shared by all projects; the language is taken from your first message without asking and is re-stated to the agent after the conversation is compacted (say "reply in Chinese from now on" to change it); the package is stored in the project (`.guardrails/profile`, plus a line in `docs/spec/decisions.md`), so different projects can use different packages.

**3. Packages**

| Part | What it does | Light | Medium | Heavy |
| :--- | :--- | :---: | :---: | :---: |
| Commit gate | Checks formatting and leaked keys before each commit | — | ✓ | ✓ |
| Delivery check | When the agent says it is done, checks the result automatically; on failure it goes back to the agent once | — | ✓ | ✓ |
| Requirements check | Restates your idea, cuts features you do not need, stops scope creep | asked once | short | full |
| Independent review | A second agent with no shared context checks usability and code problems | — | ✓ | ✓ |
| Structure check | Shows which features get tangled with each other (a hint, never forced) | — | can add | ✓ |
| Security check | Light: a 5-point self-check when login, permissions, money, or personal data is touched. Full: a separate security review | — | light | full |
| Tamper protection | Locks the gate settings; changing them needs your OK | — | — | ✓ |

- **Light** fits toy web pages and single-file scripts: no gate; it can only add the requirements check and the light security list — anything else means moving to Medium.
- **Medium** (recommended) fits everyday tools and long-lived products; for a long-lived product, ask for the full requirements check.
- **Heavy** fits accounts, money, privacy, and core libraries. Starting it takes 1–2 extra approvals (locking the gate config, installing gitleaks). Adding ordinary dependencies later needs no re-lock; only changes to the check tools or their config do.
- **Adding or dropping parts**: just say so. Some parts need others — the structure check needs the requirements check, and the full security check needs the independent review — so the agent adds or drops those together and tells you. The plugin asks before any change to the package or gate config (in Codex, which cannot show a prompt, say "this time you may edit the gate config"); in Heavy the gate config is locked, so the change also needs re-locking (`reseal.sh`).
- **Sensitive project without the full security check**: the agent reminds you once and records your answer; it does not ask again.
- **Known gap**: the requirements check and the independent review are followed as instructions; if the agent skips one, no code catches it.
- **Cost**: each part adds some tokens — the independent review and the full security check add the most; the exact amount depends on the project.

**4. During the work you only do three things**
- **Answer decision lists**: at most 3 questions at a time, each with a recommended option; replying "go with the recommendations" is enough.
- **Say "simpler please" when something is unclear**: the agent drops one level and remembers it; say "more technical" for detail.
- **Prefer everything clarified before any code? Say "ask me everything first"**: the agent asks all its questions up front (at most 3 per round, several rounds allowed); say "fewer questions, just start" to switch back. Both are remembered.
- **Leaving? Say "I'm off, go with the recommendations"**: for this conversation the agent continues with the safe recommended options, never removes approved features, and saves every decision for you to review when you return. It only applies to the current conversation.

**5. Where decisions are kept**: `docs/spec/decisions.md`, one line per decision. To overturn one, just say so — the agent appends a new line and never edits old ones.

**6. Checking the delivery**: with a plugin installed, whenever a turn changed code and the agent says it is done, the plugin checks the verification result automatically — no phrase to type. If the check fails, the agent fixes it itself first; you only get a notice if it still fails. To run the check yourself at any time, say "check delivery" (or 「再检查一遍」) and the plugin tells you the result, pass or fail. The agent tells you three things — what works now, how to try it yourself, and what still needs your decision. Follow the "how to try it" steps and describe anything that looks wrong.

## Step 4 (Optional): Full Prompts per Scenario

For experienced users who want precise control; newcomers only need the opening line above. Open your target project directory and pick the prompt matching your task:

- **New project or major feature (Medium package — UI, CLI, everyday tools)**:
  > Use skill `make-a-useful-slop`: initialize this repo with the **Medium** package (`procedures/onboarding.md`, then `procedures/bootstrap.md`), then run `procedures/product-critique.md` — run a 10s security screen, send me a 3–5 question intake quiz to clarify intent, study 1–2 reference tools for patterns only (no heavy scaffolding), run the 5-part critique across product/user/engineering lenses, write `docs/spec/01-scope.md` & `02-arch.md` (parking deferred items in `docs/spec/deferred.md`), and STOP at Gate 1 before writing source code. Goal: `<describe what you want to build>`

- **Small bugfix on an existing Medium repo (Fast Path, 1–3 files)**:
  > Use skill `make-a-useful-slop`: follow the Medium small-fix path (reproduce or write a failing test -> minimal fix -> `.guardrails/commit-gate.sh`; only add `.guardrails/verify.sh --since <base-sha>` + `security-check.md` if touching auth/money/data). Fix: `<describe the bug>`

- **Milestone verification & review (`slop-audit`)**:
  > Use skill `make-a-useful-slop`: drive the real CLI/UI and run all tests first (no fake in-memory mocks passing for E2E; disclose any missing real environment), then launch a fresh read-only `procedures/slop-audit.md` review (reading runtime evidence + `docs/spec/01-scope.md` before `git diff`), adding `procedures/security-check.md` if security boundaries apply.

- **Security-critical / payment / multi-tenant backend (Heavy package)**:
  > Use skill `make-a-useful-slop`: initialize with the **Heavy** package (optional `high_risk_paths=internal/auth/**,internal/billing/**`), complete `product-critique.md` and stop at Gate 1, lock the gate config (`.guardrails/`), and before delivery run `.guardrails/verify.sh` + fresh read-only `slop-audit.md` + `security-check.md`. Goal: `<describe your system>`

## Everyday Reference (after you have used it for a while)

| Situation | How It Works |
| :--- | :--- |
| **Changing how the agent reports to you** | Just say "simpler please", "more technical", or "redo the setup questions". |
| **Removing MakeAUsefulSlop from a project** | Run `.guardrails/uninstall.sh --dry-run` to see what it would remove, then run it without `--dry-run`; nothing is committed and it prints how to undo. |
| **Unrequested feature pops up mid-task** | `product-critique.md` stops and asks you in <=5 lines, and by default parks the idea in `docs/spec/deferred.md` (never loaded into coding context by default). |
| **Reviewing previously deferred ideas** | Explicitly tell the agent: *"Check `docs/spec/deferred.md` and summarize what ideas we deferred earlier."* |
| **Silent-error failure (`nilerr`, `BLE001`, `no-empty`, or "error is swallowed")** | The gate rejects swallowing or ignoring errors silently; handle, log, or re-raise the error. If ignoring it is truly intended, you add `path:<text on that line>` to `.guardrails/approved-suppressions.txt`. |
| **Adding Rust, Shell, SQL, Ruby, C++** | Staging a new extension prompts `Invoke skill 'make-a-useful-slop' (procedure: lang-forge)` to wire stack checks. |
| **Small UI tweak on a repo that also has `internal/auth/`** | Run `.guardrails/verify.sh --since <pre-task-sha>` so only files changed in this task trigger `security-check`. |
| **Legitimate one-line linter exception** | Human adds one `relative/path:exact-substring` line in `.guardrails/approved-suppressions.txt`. |
| **AI repeats the same syntax mistake >= 2x** | Ask the agent to turn it into a rule (`guardrail-forger.md` section 2), in in priority order: architecture isolation -> strong types -> lint with fix guidance -> regression tests -> docs last. |
| **Cold-start agents keep guessing how to run/test the app** | Use `procedures/verify-forge.md` to generate & maintain `docs/spec/verify-playbook.md` so reviewers replay normal & edge paths without human relay. |
| **Local `git commit --no-verify` bypass risk** | Agents with local terminal access share your shell permissions; enforce remote CI (`templates/github/workflows/verify.yml`) + `CODEOWNERS` locking `.guardrails/` on protected branches. |
| **The gate says the gate config needs re-locking** | The agent first runs `.guardrails/reseal.sh --dry-run` to show you which guardrail files changed; once you agree it re-locks and commits normally, and the plugin asks you to confirm once. |
| **Upgrading Skill -> Plugin or forging for another client** | The agent never asks on its own; just say "upgrade to the plugin". Start with the Lightweight Skill, then invoke `procedures/plugin-forge.md` (following [plugin-forging.md](docs/plugin-forging.md)) or use the forging prompt in [HARNESS-INSTALL-PROMPT.md](docs/human/HARNESS-INSTALL-PROMPT.md). |
| **Upgrading after `git pull`** | Run `bash tests/guardrail-selftest/run.sh`, then re-run `bash scripts/install-skill.sh --target <client>` (Codex plugins use `--target codex-plugin --dest <marketplace_dir> --upgrade` and re-review Hook trust). |
