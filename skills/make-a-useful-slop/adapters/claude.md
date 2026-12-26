# Claude Code Adapter

Client-specific rules for Claude Code paired with `profiles/{standard,strict}.md`. Read `procedures/team.md` before delegating any reviewer or subagent.

- **Single-Session Default**: per `procedures/team.md`.
- **Model Tier**: per `procedures/team.md`.
- **Questions**: When an ambiguity-gated question or `onboarding.md` prompt is needed, use `AskUserQuestion` with the recommended option first; fall back to numbered options if unavailable.
- **Independent Review**: When `review` is subscribed and the active profile asks for a review, spawn the bundled read-only `maus-reviewer` fresh (no fork). For round-2 re-review after fixing `BLOCK` findings, continue the same `maus-reviewer` with incremental `git diff <prev_sha>..HEAD` and updated `artifacts/` evidence.
- **Isolation**: Only use parallel writers or worktrees when the user asks for parallel work or multi-candidate evaluation (`worktree_arena.py`); serialize overlapping edits.
