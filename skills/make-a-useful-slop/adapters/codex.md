# Codex Adapter

Client-specific rules for Codex paired with `profiles/{standard,strict}.md`. Read `procedures/team.md` before delegating subagents, verifying, or reviewing (Model Tier, cheap-model delegation, and review protocol).

- **Model Tier**: Match host models and reasoning effort dynamically; never hardcode version numbers.
- **Questions**: Use numbered text options (e.g., `1 (Recommended) / 2 / 3`) for onboarding (`onboarding.md`) and Decisions so the user can reply with a number.
- **Subagents & Review**: Run build/test verification directly in the main session (do not spawn a subagent just for tests/`verify.sh`). Codex has no bundled reviewer agent: spawn a fresh read-only Deep subagent for initial review (mention `slop-audit` in prompt). For round-2 re-review after fixing `BLOCK`s, you may message/continue the same reviewer with incremental `git diff <prev_sha>..HEAD` and updated `artifacts/` evidence; close temporary subagents once finished. Cite the reviewer's native reply from this session.
