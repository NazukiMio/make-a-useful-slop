<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Cross-Tool Setup Guide (v5.0)

[English](HARNESS-INSTALL-PROMPT.md) · [中文安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md) · [Quick Start](../../START.md) · [README](../../README.md)

Different AI coding tools look for skills in different folders, and some allow helper scripts inside skill directories while others **only allow Markdown rules**.

Use `scripts/install-skill.sh` for your client below, or paste the setup prompt into any new client so it installs MakeAUsefulSlop cleanly without rewriting the workflow.

## Supported Tools & Install Paths

| Client | Global Install Path | Allows Scripts? | Adapter Kept | Command |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/plugins/make-a-useful-slop/` | Yes | `gemini.md` | `bash scripts/install-skill.sh --target antigravity` |
| **Claude Code** | `~/.claude/skills/make-a-useful-slop/` | Yes | `claude.md` | `bash scripts/install-skill.sh --target claude` |
| **Codex** | `~/.codex/skills/make-a-useful-slop/` | Yes | `codex.md` | `bash scripts/install-skill.sh --target codex` |
| **Gemini CLI / Extensions** | `~/.gemini/` extension or custom dir | Yes (extension) / No (`GEMINI.md`) | `gemini.md` | Use the prompt below (`--markdown-only` for rule-only mode) |
| **Cursor / Windsurf / Copilot / Restricted IDEs** | `.cursor/rules/`, `.windsurfrules`, `.github/copilot-instructions.md` | **No (Markdown only)** | `none` or one `<=35L` file | `scripts/install-skill.sh --target custom --dest <dir> --markdown-only` |

---

## Copy-Paste Setup Prompt for Any Client

Replace `<MAKEAUSEFULSLOP_PATH>` with your local repo path and paste this into the client you want to configure:

```text
Install the skill at `<MAKEAUSEFULSLOP_PATH>/skills/make-a-useful-slop/` into this client's global skill/rule directory. Follow these 5 rules strictly:

1. Wire ONLY — do NOT rewrite the workflow:
   - Copy `SKILL.md`, `profiles/*`, `procedures/*`, `.guardrails/*`, and `templates/*` as-is. Do not rephrase, merge, expand, or "improve" them.
   - If this client needs a wrapper file (`.mdc`, `plugin.json`, `openai.yaml`, `GEMINI.md` / `AGENTS.md`), write only a short <=15-line pointer to `make-a-useful-slop` — never copy workflow steps into the wrapper.

2. Leave the source repository untouched:
   - Do not modify anything inside `<MAKEAUSEFULSLOP_PATH>`.
   - Copy a frozen snapshot by default (do not create symlinks unless I ask for one).

3. Keep only one adapter:
   - Keep ONLY the matching file under `adapters/` (`gemini.md`, `claude.md`, or `codex.md`) and remove the others.
   - For a different client, add at most ONE <=35-line adapter covering Light/Standard/Deep `Model Tier` mapping and fresh read-only reviewer isolation, with no hardcoded model version numbers.

4. Scripts vs. Markdown-only:
   - If this client allows scripts in skills, copy `resources/` as-is and confirm `diff -rq -x .DS_Store` matches `<MAKEAUSEFULSLOP_PATH>/.guardrails` and `templates`.
   - If this client rejects scripts in skills/rules, omit `resources/` completely (zero `.sh`/`.py`/`.json`/`.toml`/`.yml`/`.mjs` files) and record `MAKEAUSEFULSLOP_HOME=<MAKEAUSEFULSLOP_PATH>` so `bootstrap.md` and `guardrail-forger.md` know where to copy templates from.

5. Keep your reply under 20 lines:
   - Report only: files written, sync or Markdown-only check result, how to invoke the skill here, and any single-line capability gaps (e.g., if fresh read-only cross-model reviewers are unavailable, note `audit_required=true`/`strict` reviews need another client; if browser/runtime E2E tools are unavailable, note real UI/app walkthroughs must disclose untested environments).
```
