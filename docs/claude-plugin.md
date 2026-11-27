<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->

# Claude Code Native Plugin

[English](claude-plugin.md) · [中文](claude-plugin.zh-CN.md) · [Plugin Charter & Forging](plugin-forging.md)

The plugin bundles the same MakeAUsefulSlop skill and Claude adapter as `--target claude`, plus hooks and a read-only reviewer agent. It needs Claude Code with plugin support, Git, Bash and Python 3, and it has been tested with Claude Code 2.1.330.

| Component | What it does |
| :--- | :--- |
| Skill `make-a-useful-slop` | The same workflow as the standalone skill, with only `adapters/claude.md` |
| `maus-session` (`SessionStart`) | In a repo with a valid `.guardrails/profile`, adds the package, its subscribed modules, and `high_risk_paths` to session context; if `.guardrails/` exists but the profile is broken, says so instead |
| `maus-guard` (`PreToolUse`) | Asks you before `Read` / `Grep` touches `docs/human/` or `docs/spec/deferred.md`; denies `git commit --no-verify`, `-n` and `-c core.hooksPath=…`. Every other call gets no output, so your permission mode and other plugins decide as usual |
| `maus-handoff` (`UserPromptSubmit` + `Stop`) | Opt-in delivery check, described below |
| Agent `maus-reviewer` | Fresh-context reviewer on the Deep tier (`model: opus`) with `Read, Grep, Glob, Bash, Skill` and no edit or write tools |

Outside a repository with a valid `.guardrails/profile`, every hook stays silent and writes nothing.

## Install

Run this from the MakeAUsefulSlop checkout. Keep the marketplace directory: Claude Code reads the plugin straight from it.

```sh
marketplace_dir="$HOME/.local/share/make-a-useful-slop/claude-marketplace"
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir"
claude plugin marketplace add "$marketplace_dir"
claude plugin install make-a-useful-slop@make-a-useful-slop-local
```

Add `--handoff-mode enforce` to the first command to make enforce the default for the delivery check, and `--dry-run` to preview it. The installer refuses a `--dest` inside Claude Code's own plugin storage.

If `~/.claude/skills/make-a-useful-slop` also exists, the installer warns you. Claude Code would load both copies of the skill, so remove the standalone one once the plugin works.

## Upgrade in place

Run this from the newer checkout, using the same marketplace directory:

```sh
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir" --upgrade --dry-run
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir" --upgrade
```

Then start a new session, or run `/reload-plugins` in an open one. `claude plugin update` is not needed: Claude Code reports that a local-folder plugin has nothing to update and picks up the new files on reload.

An upgrade keeps your `handoff-mode` unless you pass `--handoff-mode`. It leaves `${CLAUDE_PLUGIN_DATA}` (including your own `handoff-mode` override) and your Claude Code settings alone. The installer records a checksum for every packaged file. It refuses to upgrade a directory it did not create, or one containing edited or extra files, so it never overwrites your changes. Repackage into a new directory in that case.

## Delivery check

**It runs automatically; there is nothing to memorize.** In a repository initialized with MakeAUsefulSlop whose package includes the delivery check (Medium and Heavy do by default), whenever a turn changed code files (web files such as HTML/CSS/Vue/Svelte included) and the agent announces it is done ("done", "fixed", "ready"…), the plugin checks `artifacts/verify-report.json` and the Git state. If the check fails, it sends the agent back once to commit and run `.guardrails/verify.sh` itself; you only see a plain-language notice if it still fails after that. Docs-only turns and turns where the agent is still asking you something stay silent.

The first-line phrases below still work, to force a check this turn even without code changes or to switch the mode for one turn:

| First line | Mode |
| :--- | :--- |
| `MAUS 交付检查` | The default: `${CLAUDE_PLUGIN_DATA}/handoff-mode`, then the installer's `--handoff-mode`, otherwise `remind` |
| `MAUS 交付检查 提醒` or `MAUS 交付检查 --remind` | `remind`: when the turn ends, Claude Code shows a notice if the report is missing, stale, failing, or the worktree has uncommitted changes |
| `MAUS 交付检查 拦回` or `MAUS 交付检查 --enforce` | `enforce`: in the same cases, the `Stop` hook sends Claude back once to fix the evidence or explain why it is stopping |

The check reuses `scripts/lib/handoff_core.py`, so it applies the same Git and `artifacts/verify-report.json` rules as the Antigravity and Codex plugins. A valid report, an ordinary turn, plan mode and a turn you interrupt all stay silent. Each request is checked at most once, and the hook stands down when `stop_hook_active` is set, so it cannot loop.

## Verified behavior

`tests/guardrail-selftest/claude-plugin.py` checks the package, the hooks against synthetic Claude Code events, and the installer's upgrade rules. It runs as part of `bash tests/guardrail-selftest/run.sh`. Before release, the plugin was also checked by hand in Claude Code 2.1.330:

- `claude plugin validate --strict` passes for the marketplace and the plugin.
- `marketplace add` and `install` work from an isolated `CLAUDE_CONFIG_DIR`, and `claude plugin details` lists the skill, `maus-reviewer` and the 4 hooks.
- Live `claude -p --plugin-dir` sessions showed the session context and the read guard (in both `default` and `bypassPermissions` mode), and denied `--no-verify` without creating a commit. Enforce mode sent Claude back once and the turn ended after 2 turns. Remind mode showed one notice. A non-MAUS repo stayed silent.

The commit guard reads the command text: it catches `git` behind wrappers (`env`, `sudo`, `time`…), inside `( )`, `$( )`, backticks, `bash -c` and `eval`, and `GIT_CONFIG_*` overrides of `core.hooksPath`. Commands it cannot see, such as a script file or a git alias, still get through, and `.guardrails/verify.sh` remains the check that catches commits made without the gate. It may also deny harmless text like `echo git commit --no-verify`.

The read guard sees only paths given to `Read` and `Grep`. A shell command such as `cat docs/human/x`, or a `Grep` over a parent folder such as `docs`, is not intercepted. Non-interactive `claude -p` cannot answer the guard's question, so it treats the read as refused.
