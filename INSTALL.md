# Install MakeAUsefulSlop — instructions for the AI

You are an AI coding tool. The user asked you to install MakeAUsefulSlop for yourself. If they gave you a link instead of a folder, get the folder first: `git clone --depth 1 https://github.com/NazukiMio/make-a-useful-slop` into a new temporary folder, then work from there. Follow this file step by step instead of improvising. The user may not know any commands: talk to them in their own language and in plain words, and run the commands yourself.

Keep the release folder together. A full install sets up or reuses the shared Runtime in `~/.local/share/maus/runtime/`. Removing a plugin leaves the Runtime and project data in place.

## 1. Decide what to install

- **Which tool you are**: Claude Code, Codex, Antigravity, or another tool.
- **What the user asked for**: "install the skill" means the skill only. "Install the plugin", "install the skill and then upgrade it to a plugin", or no preference means the plugin when your tool has one below, otherwise the skill. The plugin already contains the skill, so install the plugin directly instead of a separate skill first.
- The plugin is the same skill plus automatic checks (a delivery check when you say you are done, asking before reading secret files or changing gate config, keeping the reply language after compaction). Recommend it when your tool has one.

## 2. Install (run from this folder; needs git, bash, python3 and jq; never use sudo, never edit files in this folder)

If `git`, `python3` or `jq` is missing (on macOS a window may offer to install developer tools), tell the user what is missing and stop until they have installed it.

| Tool | Plugin | Skill only |
| :--- | :--- | :--- |
| Claude Code | block A below | `bash scripts/install-skill.sh --target claude` |
| Codex | block B below | `bash scripts/install-skill.sh --target codex` |
| Antigravity | `bash scripts/install-skill.sh --target antigravity` (Subagent Edition, aliases `make-a-useful-slop` / `maus`) or `--target antigravity-official` (Official Edition, built-in subagents only, aliases `make-a-useful-slop-official` / `maus-o`; both can coexist, enable one at a time) | `bash scripts/install-skill.sh --target antigravity-skill` |
| Other tools | only if the user asks for one: follow `docs/maintainer/plugin-forging.md`, and show the user your plan before building anything | default: `bash scripts/install-skill.sh --target custom --dest <the folder your tool loads skills from>/make-a-useful-slop` (note the last folder); add `--markdown-only` if your tool may not run scripts from a skill |

Block A (Claude Code plugin):

```sh
d="$HOME/.local/share/make-a-useful-slop/claude-marketplace"
bash scripts/install-skill.sh --target claude-plugin --dest "$d"
claude plugin marketplace add "$d"
claude plugin install make-a-useful-slop@make-a-useful-slop-local
```

Block B (Codex plugin; if `codex` is not on PATH, use the CLI bundled with the desktop app, e.g. `/Applications/ChatGPT.app/Contents/Resources/codex-cli/bin/codex` on macOS):

```sh
d="$HOME/.local/share/make-a-useful-slop/codex-marketplace"
bash scripts/install-skill.sh --target codex-plugin --dest "$d"
codex plugin marketplace add "$d"
codex plugin add make-a-useful-slop@make-a-useful-slop-local
```

- **Already installed** (the installer says so): for `claude-plugin` and `codex-plugin` rerun the `install-skill.sh` line with the same `--dest` plus `--upgrade`; for Codex also rerun `codex plugin add …` to refresh its installed copy. Other targets: rerun the same line.
- If Codex says the marketplace `make-a-useful-slop-local` "is already added from a different source" (an older install used another folder), run `codex plugin marketplace remove make-a-useful-slop-local` and repeat block B.
- Add `--dry-run` to any `install-skill.sh` line to preview it first.
- If the installer warns about another copy of the skill, tell the user and ask before deleting anything.
- **Uninstall** (only when the user asks): rerun the same `install-skill.sh` line with `--uninstall` instead of `--upgrade` (drop `--markdown-only` if it was there); it prints any plugin command still needed (such as `claude plugin uninstall …`).

## 3. Check

- Plugin: `claude plugin list` or `codex plugin list` shows `make-a-useful-slop` as installed and enabled; for Antigravity, `~/.gemini/config/plugins/make-a-useful-slop/` (or `make-a-useful-slop-official/`) exists.
- Skill: the installer printed a folder named `make-a-useful-slop`, and `SKILL.md` is directly inside it.

## 4. Tell the user (at most 8 short lines, plain words)

1. What you installed (plugin or skill) and that it worked.
2. The one thing they must do now:
   - Claude Code: start a new conversation, or type `/reload-plugins`.
   - Codex: start a new chat, then open Settings → Hooks (or type `/hooks`) and trust the MakeAUsefulSlop hooks.
   - Antigravity: turn the plugin on under Customizations.
3. How to start a project: open a new project folder and say "Use make-a-useful-slop (or `maus`; `maus-o` for Antigravity Official Edition) to build: <what you want>" (or the same in their language). It does not switch itself on in every folder, so research or writing work is left alone.
4. The downloaded folder is not needed to run it, except after a `--markdown-only` install, which reads templates from it (keep it then, outside any temporary folder); to upgrade later, they ask you to install it again from the link.
