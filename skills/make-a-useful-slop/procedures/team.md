# team (Single-Agent First & Review Delegation)

Read before spawning any subagent or running verification/review.

## Core Rule: Single-Agent Iterative Loop First

Software engineering is stateful and tightly coupled. Default to a **single-agent iterative loop** in the main session: read code, edit files, run real tests/linters, read errors, and iterate.

- Do **not** split routine coding, repo exploration, or test execution across multiple subagents.
- Never offload small search/read lookups to weaker models when the main session would need the full context anyway.
- Run all build, test, linter, `maus-gate verify`, and playbook checks **directly in the main session**.

## Model Tier (version-free)

| Model Tier | Use |
| :--- | :--- |
| Standard | Default main-session planning, coding, diagnosis, and verification |
| Deep | High-risk security, concurrency, complex architecture, and independent review |

Match Model Tier dynamically to host models and reasoning levels; never hardcode version numbers.

## Main-Session Verification Log

Before claiming delivery on substantial changes:
1. Overwrite `artifacts/verify-output.log` with header `HEAD <git rev-parse HEAD> clean|dirty`.
2. Append each verification command via `cmd 2>&1 | tee -a artifacts/verify-output.log`.
3. Inspect the tail and `artifacts/verify-report.json` directly. Never fake E2E runs with in-memory mocks.

## Independent Review Delegation (Substantial / High-Risk Work Only)

Spawn a subagent **only** when independent review is genuinely warranted (`review` subscribed on substantial/feature-sized or high-risk changes) or when running isolated multi-candidate bake-offs (`worktree_arena.py`).

- **Initial review**: Spawn a fresh read-only reviewer (no inherited conversation history, read-only tools/commands only). Follow the active review checklist (`procedures/slop-audit.md`).
- **Round-2 re-review (after fixing `BLOCK` findings)**: Continue/message the same read-only reviewer with the incremental `git diff <prev_sha>..HEAD`, updated `artifacts/verify-output.log`, and updated `artifacts/verify-report.json` (or spawn fresh if the host cannot continue).
- **Cross-family preference**: On Strict or high-risk changes, prefer a different model family from the coder when available; otherwise disclose degradation.
- Disclose the actual reviewer model and reasoning tier in delivery (`unknown` if hidden); never fabricate self-certification files.
