# team (Single-Agent First & Review Delegation)

Read before spawning any subagent or running verification/review.

## Core Rule: Single-Agent Iterative Loop First

Follow the entry skill's single-agent rule: plan, edit, run every check, and read errors in the main session.

- Never offload small search/read lookups to weaker models when the main session would need the full context anyway.

## Model Tier (version-free)

| Model Tier | Use |
| :--- | :--- |
| Standard | Default main-session planning, coding, diagnosis, and verification |
| Deep | High-risk security, concurrency, complex architecture, and independent review |

Match Model Tier dynamically to host models and reasoning levels; never hardcode version numbers.

## Main-Session Verification Log

Before claiming delivery on substantial changes:
1. Overwrite `artifacts/verify-output.log` with header `HEAD <git rev-parse HEAD> clean|dirty content <maus-gate content>`.
2. Append each verification command via `cmd 2>&1 | tee -a artifacts/verify-output.log`.
3. Inspect the tail and `artifacts/verify-report.json` directly. Never fake E2E runs with in-memory mocks.

## Independent Review Delegation (When the Profile Asks)

Spawn a subagent **only** for the independent review that the active profile asks for (`review` subscribed; see its Risk-Tiered Triggers), for a visual review, product score or prompt check whose procedure asks for a fresh reviewer, or when running isolated multi-candidate bake-offs (`worktree_arena.py`).

- **Initial review**: Spawn a fresh read-only reviewer (no inherited conversation history, read-only tools/commands only). Follow the checklist of the review you were asked for: `procedures/slop-audit.md` for code, otherwise the procedure that asked for the fresh reviewer, including its limits on what the reviewer may see.
- **Round-2 re-review (after fixing `BLOCK` findings)**: Continue/message the same read-only reviewer with a fresh `artifacts/review-pack.md`, updated `artifacts/verify-output.log`, and updated `artifacts/verify-report.json` (or spawn fresh if the host cannot continue).
- **Cross-family preference**: On Strict or high-risk changes, prefer a different model family from the coder when available; otherwise disclose degradation.
- On Strict, disclose the actual reviewer model and reasoning tier in delivery (`unknown` if hidden). Never fabricate self-certification files.
