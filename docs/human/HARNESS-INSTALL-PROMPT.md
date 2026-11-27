<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Cross-Tool Setup Guide (v0.5.1)

[English](HARNESS-INSTALL-PROMPT.md) · [中文安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md) · [Quick Start](../../START.md) · [README](../../README.md) · [Plugin Charter & Forging Guide](../plugin-forging.md)

MakeAUsefulSlop supports **two installation tiers** (non-conflicting — keep Lightweight Skill or upgrade to a Plugin whenever you want):

1. **Tier 1: Lightweight Skill (Standalone Skill / Markdown Rules)**: Installs only the shared workflow and single-client adapter, with zero lifecycle hooks. Best for fast local fixes, one-off audits, or as the starting point on clients without an official plugin yet.
2. **Tier 2: Harness-Native Plugin (Recommended for Medium/Long-Term Projects)**: Bundles the same skill alongside host-specific lifecycle hooks, read-only reviewer subagents, and upgrade-safe preference preservation. Clients with an official package (Antigravity, Codex, Claude Code) can install directly; clients without one start from the Lightweight Skill and use `procedures/plugin-forge.md` + `docs/plugin-forging.md` to forge a native plugin tailored to their real capabilities. *(When entering a medium/long-term project in Skill mode, the workflow also asks once whether to upgrade; declining is saved in user-level config and never asked again unless you bring it up.)*

## Supported Tools, Tiers & Commands

| Client | Lightweight Skill (Tier 1) | Native Plugin (Tier 2) | Allows Scripts? | Adapter Kept |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `bash scripts/install-skill.sh --target antigravity-skill`<br>(`~/.gemini/config/skills/make-a-useful-slop/`) | `bash scripts/install-skill.sh --target antigravity`<br>(`~/.gemini/config/plugins/make-a-useful-slop/`, optional `--handoff-mode remind\|enforce`; see [Antigravity Plugin](../antigravity-plugin.md)) | Yes | `gemini.md` |
| **Codex** | `bash scripts/install-skill.sh --target codex`<br>(`~/.codex/skills/make-a-useful-slop/`) | `bash scripts/install-skill.sh --target codex-plugin --dest <marketplace_dir>`<br>(pass `--upgrade` for in-place updates; see [Codex Plugin](../codex-plugin.md)) | Yes | `codex.md` |
| **Claude Code** | `bash scripts/install-skill.sh --target claude`<br>(`~/.claude/skills/make-a-useful-slop/`) | `bash scripts/install-skill.sh --target claude-plugin --dest <marketplace_dir>`<br>(then `claude plugin marketplace add` + `claude plugin install`; pass `--upgrade` for in-place updates; see [Claude Code Plugin](../claude-plugin.md)) | Yes | `claude.md` |
| **Gemini CLI / Extensions** | `--markdown-only` or prompt below | Only if host extension hooks/manifest are supported (without weakening host permission gates) | Yes (extension) / No (`GEMINI.md`) | `gemini.md` |
| **Cursor / Windsurf / Copilot / Restricted IDEs** | `bash scripts/install-skill.sh --target custom --dest <dir> --markdown-only` | Only if host supports plugins & hooks; otherwise stay on Lightweight Markdown Skill | **No (Markdown only)** | `none` or one `<=35L` file |

---

## 1. Copy-Paste Setup Prompt for Any Client (Lightweight Skill)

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

---

## 2. Upgrade Skill to Plugin / Forge a Custom Plugin (for Clients Without an Official Package)

Once the client has the Lightweight Skill installed (or is opened inside the MakeAUsefulSlop repository), send this prompt so it probes its real capabilities against the unified charter first:

```text
Read `<MAKEAUSEFULSLOP_PATH>/docs/plugin-forging.md` and `<MAKEAUSEFULSLOP_PATH>/skills/make-a-useful-slop/procedures/plugin-forge.md`, and propose a native MakeAUsefulSlop plugin upgrade plan for this client:

1. Probe this client's real documented plugin manifest, lifecycle hooks (specifically whether pre-tool hooks support safe abstention without weakening host permission checks), bundled read-only subagents, persistent data directory, and native tool routing. Never invent unsupported capabilities.
2. Follow all non-intrusion and upgradeability rules in `docs/plugin-forging.md`: `maus-` namespacing, zero noise outside MAUS repos, shared `scripts/lib/handoff_core.py` report verification, client-neutral shared skill files, upgrade preference preservation, and end-to-end self-tests.
3. Present the capability matrix, planned file list, and verification plan (Gate 1) for my approval before writing code or wiring the target into `scripts/install-skill.sh` and `tests/guardrail-selftest/run.sh`.
```
