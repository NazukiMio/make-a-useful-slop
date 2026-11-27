# Claude Code Native Plugin

[English](claude-plugin.md) · [中文](claude-plugin.zh-CN.md) · [Plugin Charter & Forging](plugin-forging.md)

The plugin bundles the same MakeAUsefulSlop skill and Claude adapter as `--target claude`, plus hooks and a read-only reviewer agent. It needs Claude Code with plugin support, Git, Bash and Python 3, and it has been tested with Claude Code 2.1.330.

| Component | What it does |
| :--- | :--- |
| Skill `make-a-useful-slop` | The same workflow as the standalone skill, with only `adapters/claude.md` |
| `maus-session` (`SessionStart`) | In a repo with a valid `.guardrails/profile`, adds the reply language, the package, its subscribed modules, and `high_risk_paths` to session context (at startup and again after every compaction, so the agent keeps your language; the plugin records the language in `prefs.json` from your first message in such a repo, and English button labels don't count); if `.guardrails/` exists but the profile is broken, says so instead |
| `maus-guard` (`PreToolUse`) | Asks you before the agent reads `docs/spec/deferred.md` (parked ideas; appending to it and reading your other docs is fine) or the contents of a secret file (`.env`, `.env.*` except example/sample/template files, private keys such as `*.pem`/`*.key`/`id_rsa`, anything under `.ssh/`; listing variable names with `cut -s -d= -f1 .env`, `grep -q`, `ls`/`test`, running a program with `--env-file`, using a key with `ssh -i`/`ssh-add`, and `.pub`, `config` or `known_hosts` under `.ssh/` are fine; `source .env` still asks because it loads values into the agent's shell), edits gate or linter config (`.guardrails/` including the package in `profile`, `.gitleaks.toml`, `.golangci.*`, `eslint.config.*`, `ruff.toml`, `mypy.ini`, `.github/workflows/`) with `Edit`/`Write` or an obvious shell write, or runs `reseal.sh` / `uninstall.sh`; denies `git commit --no-verify`, `-n` and `-c core.hooksPath=…`. Saying "this time you may edit the gate config" (or "read the parked ideas", "you may read the .env file", "reseal") in your own message lifts that ask for the rest of the session. When `high_risk_paths` is set, an edit to a file under those paths adds one line to the agent's context (keep the change minimal, run the checks, get an independent review before delivery, use only official direct model endpoints); it neither asks nor blocks, fires once per rule per conversation (each subagent counts separately), and once more after the conversation is compacted; writing a whole directory such as `rm -rf src/auth` counts too. Every other call gets no output |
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

Add `--dry-run` to the first command to preview it. The installer refuses a `--dest` inside Claude Code's own plugin storage.

If `~/.claude/skills/make-a-useful-slop` also exists, the installer warns you. Claude Code would load both copies of the skill, so remove the standalone one once the plugin works.

## Upgrade in place

Run this from the newer checkout, using the same marketplace directory:

```sh
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir" --upgrade --dry-run
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir" --upgrade
```

Then start a new session, or run `/reload-plugins` in an open one. `claude plugin update` is not needed: Claude Code reports that a local-folder plugin has nothing to update and picks up the new files on reload.

An upgrade leaves `${CLAUDE_PLUGIN_DATA}` and your Claude Code settings alone, and removes the `hooks/handoff-mode.txt` left by older versions. The installer records a checksum for every packaged file. It refuses to upgrade a directory it did not create, or one containing edited or extra files, so it never overwrites your changes. Repackage into a new directory in that case.

## Delivery check

**It runs automatically; there is nothing to memorize.** In a repository initialized with MakeAUsefulSlop whose package includes the delivery check (Medium and Heavy do by default), whenever a turn changed code files (web files such as HTML/CSS/Vue/Svelte included) and the agent announces it is done ("done", "fixed", "ready"…), the plugin checks `artifacts/verify-report.json` and the Git state; if the package includes independent review and the turn delivered a new feature (new code files or a large change), it also checks that a reviewer subagent was dispatched this turn. If the check fails, it sends the agent back once to commit and run `.guardrails/verify.sh` itself; you only see a plain-language notice if it still fails after that. Docs-only turns and turns where the agent is still asking you something stay silent.

To force a check this turn even without code changes, just say so in the chat: "check delivery", "recheck", or in Chinese 「再检查一遍」「帮我检查一下交付」. Then you always get the result when the turn ends: a pass note, or what is missing. Negated phrasing such as "no need to recheck" does not trigger it. It has to be its own sentence ("recheck why the login test fails" does not count), and it does not switch off the automatic check for that turn.

The check reuses `scripts/lib/handoff_core.py`, so it applies the same Git and `artifacts/verify-report.json` rules as the Antigravity and Codex plugins. For automatic checks, a valid report, an ordinary turn, plan mode and a turn you interrupt all stay silent. Each request is checked at most once, and the hook stands down when `stop_hook_active` is set, so it cannot loop.

## Verified behavior

`tests/guardrail-selftest/claude-plugin.py` checks the package, the hooks against synthetic Claude Code events, and the installer's upgrade rules. It runs as part of `bash tests/guardrail-selftest/run.sh`. Before release, the plugin was also checked by hand in Claude Code 2.1.330:

- `claude plugin validate --strict` passes for the marketplace and the plugin.
- `marketplace add` and `install` work from an isolated `CLAUDE_CONFIG_DIR`, and `claude plugin details` lists the skill, `maus-reviewer` and the 4 hooks.
- Live `claude -p --plugin-dir` sessions showed the session context and the read guard (in both `default` and `bypassPermissions` mode), and denied `--no-verify` without creating a commit. (These live runs predate 0.6.0; the delivery check now runs automatically or when you ask for it, as described above, and is covered by the selftest.) A non-MAUS repo stayed silent.

The commit guard reads the command text: it catches `git` behind wrappers (`env`, `sudo`, `time`…), inside `( )`, `$( )`, backticks, `bash -c` and `eval`, and `GIT_CONFIG_*` overrides of `core.hooksPath`. Commands it cannot see, such as a script file or a git alias, still get through, and `.guardrails/verify.sh` remains the check that catches commits made without the gate. It may also deny harmless text like `echo git commit --no-verify`.

The guard reads the paths given to `Read`, `Grep`, `Edit`, `Write`, `MultiEdit` and `NotebookEdit`, plus obvious shell forms (`cat`, redirects, `sed -i`, `cp`/`mv`/`rm`, `git checkout --`). Indirect forms such as `cd docs/spec && cat deferred.md`, `python -c "open('.env')"`, `f=.env; cat "$f"`, a recursive `grep -r KEY .` over the project, a `Grep` with a broad glob such as `*`, `docker run --env-file .env … env` printing the values, a `Grep` over a parent folder, or a script that writes files itself are not intercepted; it is a guardrail, not a sandbox. Non-interactive `claude -p` cannot answer the guard's question, so it treats the read as refused.
