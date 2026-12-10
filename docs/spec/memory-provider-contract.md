# MAUS External Memory Provider Contract (`maus-memory-v1`)

This contract lets external personal-memory plugins (such as `ValiseMemo`) act as the persistent preference backend behind **「我的代言人」 (My Spokesperson)** while keeping MAUS lightweight and standalone by default.

## 1. Registration Descriptor
Place a JSON descriptor at `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/tools/<provider-id>.json` (or register it under `tools` in MAUS Studio). **Never include API keys, tokens, cookies, or secrets.**

Example for `valise-memo.json`:

```json
{
  "id": "valise-memo",
  "name": "ValiseMemo",
  "category": "memory",
  "pricing": "self-hosted",
  "probe_mcp_keywords": ["valise"],
  "capabilities": ["maus-spokesperson-read", "maus-spokesperson-write"],
  "usage_guide": "Read MAUS global and project preferences before planning/reporting; write back only after user confirms.",
  "quick_prompts": ["Sync confirmed MAUS spokesperson preferences with ValiseMemo"],
  "official_url": "https://github.com/NazukiMio/ValiseMemo"
}
```

## 2. Activation State (`habits.json`)
Global `habits.json` (`schema: maus-habits-1`) stores the active provider pointer without changing or breaking the `habits` list:

```json
{
  "schema": "maus-habits-1",
  "memory_provider": {
    "mode": "external",
    "tool_id": "valise-memo",
    "tool_name": "ValiseMemo"
  },
  "habits": []
}
```

When `mode == "builtin"`, MAUS reads only local `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/habits.json` and `<repo>/.maus/preferences.json`.

## 3. Preference Entry Shape
Every preference item exchanged between MAUS and an external memory plugin uses:

- `id`: slug (`^[a-z0-9][a-z0-9-]{0,39}$`)
- `scope`: `"global"` | `"project"`
- `project_key`: normalized workspace path or repo slug when `scope == "project"`, empty when `"global"`
- `trigger`: `"report"` | `"ui"` | `"code"` | `"scope"`
- `rule`: concise instruction (`<= 240` chars); **when `scope == "global"`, must strip project paths, repo names, and feature-specific nouns**
- `user_phrase_hint`: optional trigger cue (`<= 160` chars)
- `enabled`: boolean
- `source`: `"manual"` | `"captured_from_rejection"` | `"learned_in_chat"` | `"promoted_from_project"`

## 4. Lifecycle Hooks for AI Assistants
1. **Read before planning & wrap-up**: Query the external memory provider using tag/namespace `maus:global` plus `maus:project:<repo-name>` (and merge with local `habits.json` / `<repo>/.maus/preferences.json`).
2. **Respect opt-in gate**: Check `prefs.json` `preference_learning`. If `"declined"`, do not prompt the user to record new preferences during daily revisions.
3. **Confirm before write-back**: Only record or promote a preference after the user explicitly chooses **Global** or **Current Project**.
4. **Silent fallback**: If the external MCP/tool is offline or unreachable, fall back to local JSON storage without blocking coding or delivery.
