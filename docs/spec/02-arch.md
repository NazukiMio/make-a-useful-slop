# 02-arch — MakeAUsefulSlop (v0.8.0-beta)

## Stack & Verification
- Runtime: Python 3 stdlib (`src/guardrails/`, `src/studio/maus_mcp_server.py`, `scripts/lib/`, `skills/make-a-useful-slop/tools/`) + vanilla ES modules (`src/studio/ui-src/`, bundled by `esbuild` into single-file `src/studio/studio.html`) + Bash (`src/guardrails/*.sh`, `scripts/install-skill.sh`).
- Verification: `tests/guardrail-selftest/run.sh --suite studio|docs|all`, `scripts/install-skill.sh --check-sync`.

## Feature-Module Table
| Feature | Primary Module | Also Uses |
| :--- | :--- | :--- |
| Commit & static guardrails | guardrails | - |
| Studio MCP backend | studio-server | skill-tools |
| Studio UI state core | studio-core | - |
| Studio UI views & city | studio-ui | studio-core |
| Studio host adapters & entry | studio-adapters | studio-core, studio-ui |
| Zero-dep analysis tools | skill-tools | - |
| Harness plugins & hooks | harness-plugins | studio-server |

## Module-Path Table
| Module | Path |
| :--- | :--- |
| guardrails | src/guardrails/** |
| studio-server | src/studio/maus_mcp_server.py |
| studio-server | src/studio/web_server.py |
| studio-core | src/studio/ui-src/core/** |
| studio-ui | src/studio/ui-src/kits/** |
| studio-adapters | src/studio/ui-src/adapters/**, src/studio/ui-src/main.js, src/studio/ui-src/build.mjs |
| skill-tools | skills/make-a-useful-slop/tools/** |
| harness-plugins | scripts/antigravity-plugin/**, scripts/claude-plugin/**, scripts/codex-plugin/** |
| (shared) | scripts/lib/** |
