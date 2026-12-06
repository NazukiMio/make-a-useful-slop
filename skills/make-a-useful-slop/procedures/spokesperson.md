# spokesperson

Decoupled preference memory ("My Spokesperson") for recurring user corrections and external memory plugins. Skip loading when `prefs.json` `preference_learning` is `declined` and global/project preferences are empty with `memory_provider.mode == "builtin"`.

## 1. Onboarding Opt-In (Ask Once)
- Check `preference_learning` in `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/prefs.json` (`unset | enabled | declined`, default `unset`).
- If `unset` during onboarding (or before first wrap-up after setup), ask once in plain words: "Want MAUS to learn your recurring preferences during revisions?"
- Save `"enabled"` or `"declined"` in `prefs.json`. If `"declined"` or skipped, stop asking and stay silent unless user explicitly re-onboards or enables it later.

## 2. Pre-Check Before Planning & Reporting
- Read global rules from `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/habits.json` and project rules from `<repo>/.maus/preferences.json` via `python3 tools/spokesperson.py show --workspace <repo>`.
- If `memory_provider.mode == "external"` in `habits.json`, also query the registered external memory plugin tool for tags `maus:global` and `maus:project:<repo-name>`; if unavailable, fall back silently to local JSON files. External memory descriptors live at `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/tools/<id>.json` (`category: "memory"`, `capabilities: ["maus-spokesperson-read", "maus-spokesperson-write"]`, zero secrets/tokens).
- Apply enabled rules silently before proposing plans or claiming delivery. Never persist secrets or session interruption rules (`interruption`, `cadence`, `sleep_mode`, `unattended`).

## 3. Daily Learning & Scope Split
- Only when `preference_learning == "enabled"` and a user correction looks reusable across turns (style, phrasing, verification, or scope judgment), ask once after fixing the issue whether to remember it:
  - **Global** (`habits.json`): strip project paths, repo names, and feature-specific nouns first (`tools/spokesperson.py add --scope global`).
  - **Current Project** (`<repo>/.maus/preferences.json`): keep project-specific constraints scoped to `<repo>` (`--scope project`).
- Never auto-write without confirmation. When `memory_provider.mode == "external"`, sync newly confirmed items through the registered memory plugin after user approval.
