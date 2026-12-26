# Architecture on One Page

MakeAUsefulSlop combines a **thin, unpacked skill layer** with **deterministic local guardrails**, **shared cross-client hooks**, and a **local Studio MCP/Web companion**.

## Layer Map

| Layer | Source Path | Responsibility |
| :--- | :--- | :--- |
| **Skill & Procedures** | `skills/make-a-useful-slop/` | Entry `SKILL.md` (Explore/Ship two-speed routing), `profiles/`, `adapters/` (host-specific rules only), `procedures/` (on-demand workflows incl. `graduate.md`, `ui-anti-slop-taste.md`), `tools/` (Python CLI helpers incl. `maus_erosion.py`, `hard_verify_runner.py`, `ui_runtime_check.py`, `review_pack.py`). |
| **Deterministic Guardrails** | `src/guardrails/` & `templates/` | Model-agnostic commit & verify gates: `maus-gate`, `pre-commit`, `commit-gate.sh`, `verify.sh`, `comment-guard.py`, `ui-check.py`, `freeze.py` (frozen verifiers for long runs), `lib.sh`, plus base linter/CI templates. Synced into `skills/.../resources/`. |
| **Text for people** | `src/guardrails/messages.py` | Every message people see, as zh/en pairs, picked by `lang` in `prefs.json`. Used by plugin hooks, the delivery check, skill tools and human-only gate commands. Studio is separate: the English text in the code is the key and `src/studio/ui-src/core/zh.js` holds the Chinese; the server writes English through `say(...)` and the page translates it. |
| **Shared Hook Kernel** | `scripts/lib/` | Cross-client Python runtime: `handoff_core.py` (SessionStart/Stop cues & explore-turn bypass), `policy.py` (secret/config read-write guards), `commit_guard.py` (blocks `--no-verify` & `core.hooksPath` tampering), `runtime.py` (atomic frozen runtime install). |
| **Host Plugins** | `scripts/{antigravity,claude,codex}-plugin/` | Thin per-client hook/MCP/agent wrappers delegating to `scripts/lib/` and the frozen runtime. |
| **MAUS Studio** | `src/studio/` | Stdio MCP server (`maus_mcp_server.py`), loopback browser host (`web_server.py`), and bundled UI (`ui-src/` -> `studio.html`). Target v1.0 focus: Artboard spatial annotation + Delivery Proof Board. |
| **Selftest Harness** | `tests/guardrail-selftest/` | End-to-end bash + Python tests (`run.sh` with `--suite docs|studio|all`). |

## Repo Config: `.maus/policy.json`

One file holds a target repo's gate settings (Batch 9b): `level` (`standard`|`strict`), `modules` (explicit list), `manual`, `high_risk` (globs) and `verify` (commands). Nothing else is read; an old `.maus/profile` or `.guardrails/` makes the gate stop and point to `maus-gate migrate`.

Four places read it, and a format change must touch all of them plus the selftest fixtures:

| Reader | Function | Used for |
| :--- | :--- | :--- |
| `src/guardrails/lib.sh` | `parse_policy` (sets `POLICY_*`) | commit gate, verify, reseal; the validator of record |
| `scripts/lib/handoff_core.py` | `read_policy`, `policy_summary`, `policy_warning` | session context line and Stop checks in all host hooks |
| `src/studio/maus_mcp_server.py` | `_parse_policy_file`, `_write_policy` | Studio tier buttons and module switches (tier is derived: strict → heavy, default set → medium, else custom) |
| `skills/make-a-useful-slop/tools/ui_brief.py` | `read_profile_summary` | package label in the design brief |

## What the Studio overview reads

All files live in the project's `artifacts/`; `_read_verify_summary` and `_read_handover` in `src/studio/maus_mcp_server.py` are the only readers.

| File | Written by | Shown as |
| :--- | :--- | :--- |
| `verify-report.json`, `review.json` | `maus-gate verify`, the reviewer round | headline and per-check rows; a result is outdated once the content id (`src/guardrails/snapshot.py`) or the brief's proof commands moved on; reports without an id fall back to comparing commits |
| `brief.json` | the assistant before coding | goal, and `proof_labels` as plain names for the proof commands |
| `handover.json` | the assistant at delivery | untried cases, decisions to make, issues pinned on screenshots; ignored when its `head_sha` matches neither `HEAD` nor the report |

## What a result belongs to

`src/guardrails/snapshot.py` gives the current files one id: the git tree of everything not ignored, minus MAUS's records, worked out in a temporary index and object folder. Committing unchanged files keeps the id, so verify results (`content_id` in the report), `review.json` and rounds in `review-history.json` follow the content, not the commit. `artifacts/snapshots/<id>` keeps the file list so the panel can name what changed. `overall_pass` still means passed and committed; `checks_passed` with exit 3 means ready to commit. A sealed or strict project needs one more verify after the commit, because its seal compares commits.

## Key Invariants

- **Single-agent iterative loop first**: Planning, coding, and verification run in the main session; subagents are reserved for independent review or isolated `worktree_arena` bake-offs.
- **Client-neutral core**: Shared skill files (`SKILL.md`, `profiles/`, `procedures/`) and `src/guardrails/` never hardcode host names (`claude`, `codex`, `gemini`, `swarm`); host specifics live strictly in `adapters/` and `scripts/*-plugin/`.
- **Frozen runtime isolation**: Installed plugins run against `~/.local/share/maus/runtime/` so developing inside this repo never breaks the user's active installed runtime.
