# team (Delegation & Roles; read before subagents, verification, or review)

## Model Tier (version-free)
| Model Tier | Use |
| :--- | :--- |
| Light | Scoped searches, quick lookups, small prompt smoke checks |
| Standard | Routine orchestration, single-module implementation, general diagnosis |
| Deep | Core security, concurrency, complex architecture, independent review |

Match Model Tier to host models, reasoning levels, delegation support, and quota—never hardcode version numbers. On deprecation/quota exhaustion, switch to same tier first, then higher tier; if none available, report impacted work and keep evidence. For custom APIs, follow `model-routing.md`.

## Roles
| Role | Tier & Ownership |
| :--- | :--- |
| Orchestrator (main session) | Standard (Deep for complex arch). Owns scope, decisions, verification, and evidence end-to-end |
| Domain Coder | Standard (Deep for core/high-risk). Implements feature + tests only; disjoint file scopes when parallel; briefs list only agreed deliverables and existing-feature boundaries (omit rejected new ideas) |
| Verification (main session) | Run tests, linters, `maus-gate verify`, and normal playbook flows **directly in the main session** (never spawn a subagent just to run tests/`verify`). Truncate and start `artifacts/verify-output.log` with `HEAD <git rev-parse HEAD> clean\|dirty` for the current run (preventing multi-run bloat), append each command's output via `2>&1 \| tee -a artifacts/verify-output.log`, and inspect tail + `artifacts/verify-report.json`. Never fake E2E with in-memory mocks |
| Independent Reviewer | Deep. Follow "Review Delegation" below and the active review checklist |
| Targeted Researcher | Light (Deep if complex). Read-only; stop once answered |

## Cheap-Model Delegation
Delegate only self-contained, low-context read tasks (searching a symbol, checking one file, prompt smoke). Give minimal context and request compact output (`path:line + finding`); write long output to `artifacts/` (or OS temp dir under Light) and return only the path. Skip delegation if the main model would have to re-read the same files anyway. Parallel writers must own disjoint files.

## Review Delegation
- **Initial review**: Spawn a fresh read-only reviewer (no inherited conversation context, read + read-only commands only); scope, criteria, and max 2 rounds follow the active review checklist.
- **Round-2 re-review (after fixing `BLOCK`s)**: May continue/message the same read-only reviewer with the incremental `git diff <prev_sha>..HEAD`, updated `artifacts/verify-output.log`, and updated `artifacts/verify-report.json` to save re-reading unchanged context (or spawn fresh if client lacks continuation).
- Prefer a different model family from the coder; if unavailable, use a different tier and disclose degradation (under Strict or high-risk changes, suggest cross-tool review).
- Disclose actual reviewer model and reasoning tier in delivery (`unknown` if hidden); never fabricate schema-less self-certification files.
