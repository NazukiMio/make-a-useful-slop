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

## 3. Preference Entry Shape & Learning Modes
- Learning modes in `prefs.json` `preference_learning`: `"unset"` | `"off"` (legacy `"declined"`) | `"ask"` (legacy `"enabled"`) | `"silent_promote"` (3-hit auto-promote) | `"silent_wait"` (queue candidates).
- Every preference item exchanged between MAUS and an external memory plugin uses:
  - `id`: slug (`^[a-z0-9][a-z0-9-]{0,39}$`)
  - `scope`: `"global"` | `"project"`
  - `project_key`: normalized workspace path or repo slug when `scope == "project"`, empty when `"global"`
  - `trigger`: `"report"` | `"ui"` | `"code"` | `"scope"`
  - `tags`: optional list of up to 6 lowercase category tags (e.g. `["docs", "frontend"]`)
  - `scale`: `"any"` | `"light"` | `"standard"` | `"strict"`
  - `rule`: concise instruction (`<= 240` chars); **when `scope == "global"`, must strip project paths, repo names, and feature-specific nouns**
  - `user_phrase_hint`: optional trigger cue (`<= 160` chars)
  - `enabled`: boolean
  - `source`: `"manual"` | `"captured_from_rejection"` | `"learned_in_chat"` | `"promoted_from_project"` | `"auto_promoted"`

## 4. Lifecycle Hooks for AI Assistants
1. **Read once at session start**: Hooks inject enabled local rules once in `<maus-profile>`; when external provider (such as ValiseMemo) is active, query with `memory_search` (e.g. `MAUS偏好`, `<repo-name>`) and merge.
2. **Respect learning mode**: If `"off"` / `"declined"`, do not observe or prompt; `"ask"` prompts once after a reusable correction/hand-edit; `"silent_promote"` / `"silent_wait"` observe quietly (`3` hits auto-promote in `silent_promote`).
3. **Sync confirmed rules**: On confirmed save/promotion, call `memory_remember` with prefix `[MAUS全局偏好]` or `[MAUS项目偏好:<repo-name>]` when using standard natural-language MCP tools (or namespace tags if supported).
4. **Silent fallback**: If the external MCP/tool is offline or unreachable, fall back to local JSON storage without blocking coding or delivery.
