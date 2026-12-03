# Claude Code Adapter

Client-specific rules for Claude Code paired with `profiles/{standard,strict}.md`. Read `procedures/team.md` before delegating subagents, verifying, or reviewing (Model Tier, cheap-model delegation, and review protocol).

- **Model Tier**: Match host model aliases and reasoning levels dynamically; never hardcode version numbers.
- **Questions**: Use `AskUserQuestion` for onboarding (`onboarding.md`) and Decisions, putting the recommended option first; fall back to numbered options if unavailable.
- **Subagents & Review**: Run build/test verification directly in the main session (do not spawn a subagent just for tests/`verify.sh`). For initial independent review, spawn the bundled read-only `maus-reviewer` fresh (no fork). For round-2 re-review after fixing `BLOCK`s, you may continue the same `maus-reviewer` with incremental `git diff <prev_sha>..HEAD` and updated `artifacts/` evidence. Serialize overlapping edits or isolate with worktrees; do not reuse temporary subagents for unrelated tasks.
