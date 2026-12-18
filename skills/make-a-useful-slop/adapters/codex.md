# Codex Adapter

Client-specific rules for Codex paired with `profiles/{standard,strict}.md`. Read `procedures/team.md` before delegating any reviewer or subagent.

- **Single-Session Default**: Do planning, coding, and build/test/`maus-gate verify` verification directly in the main session. Do not spawn subagents for routine edits, search lookups, or test runs.
- **Model Tier**: Match host models and reasoning effort dynamically; never hardcode version numbers.
- **Questions**: When an ambiguity-gated question or `onboarding.md` prompt is needed, use numbered text options (e.g., `1 (Recommended) / 2 / 3`) so the user can reply with a single number.
- **Independent Review**: Codex has no bundled reviewer agent. When `review` is subscribed on substantial or high-risk work, spawn a fresh read-only Deep subagent for initial review (mention `slop-audit` in the prompt). For round-2 re-review after fixing `BLOCK` findings, continue the same reviewer with incremental `git diff <prev_sha>..HEAD` and updated `artifacts/` evidence, then close temporary subagents once finished. Cite the reviewer's native reply from this session.
