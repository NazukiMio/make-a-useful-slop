# spokesperson ("Get to Know You")

Portable personal engineering-habit profile ("Get to Know You") — not an extra audit gate. Honor `MAUS_CONFIG_DIR` or `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop` across harnesses. Skip loading only when `preference_learning` is `off`/`declined`, global/project rules are empty, and `memory_provider.mode == "builtin"`.

## 1. Four Learning Modes (`prefs.json` `preference_learning`)
- `unset`: Ask once naturally at wrap-up (during onboarding or for legacy `prefs.json` missing this field) which mode the user wants, then save via `set_learning_mode` or `python3 tools/spokesperson.py set-learning <mode>`.
- `off` (alias `declined`): Never observe, prompt, or auto-record new habits (manual panel edits still apply).
- `ask` (alias `enabled`): After fixing a reusable correction or human file diff, ask once if MAUS should remember it; save only on confirmation via `record_engineering_habit(action="remember")`.
- `silent_promote`: Stay silent (never ask). Quietly record reusable engineering habits via `record_engineering_habit(action="observe")` matching existing `candidate_id` when similar; 3 hits auto-promote to active rules.
- `silent_wait`: Stay silent (never ask). Queue candidates via `record_engineering_habit(action="observe")` for later review in Studio.

## 2. Tagged Full-Profile Injection & Scope Split
- Hooks inject `<maus-profile>` once per session with `[tags·scale]` labels so the model applies all matching habits naturally (`tags`: e.g. `docs`, `frontend`, `cli`, `backend`, `review`; `scale`: `any | light | standard | strict`).
- **Global** (`habits.json`): strip repo paths, repo names, and feature nouns first (`scope="global"`).
- **Current Project** (`<repo>/.maus/preferences.json`): keep repo-specific conventions scoped locally (`scope="project"`).
- Never persist secrets, PII, or session interruption rules (`interruption`, `cadence`, `sleep_mode`, `unattended`).
- When `memory_provider.mode == "external"`, also call registered external memory tools (`memory_search` to recall, `memory_remember` with `[MAUS全局偏好]` or `[MAUS项目偏好:<repo>]` prefix on confirmed writes); fall back silently to local JSON if unavailable.
