# Claude Code Adapter

Client-specific rules for Claude Code paired with `profiles/{standard,strict}.md`. Read `procedures/team.md` before delegating any reviewer or subagent.

- **Single-Session Default**: per `procedures/team.md`.
- **Model Tier**: per `procedures/team.md`.
- **Questions**: When an ambiguity-gated question or `onboarding.md` prompt is needed, use `AskUserQuestion` with the recommended option first; fall back to numbered options if unavailable.
- **Independent Review**: When `review` is subscribed and the active profile asks for a review, spawn the bundled read-only `maus-reviewer` fresh (no fork). For round-2 re-review after fixing `BLOCK` findings, continue the same `maus-reviewer` with incremental `git diff <prev_sha>..HEAD` and updated `artifacts/` evidence.
- **Isolation**: Only use parallel writers or worktrees when the user asks for parallel work or multi-candidate evaluation (`worktree_arena.py`); serialize overlapping edits.
- **Prompt audit runs** (`procedures/prompt-check.md` section 3): for a plugin use `claude plugin eval <folder> --runs 3 --max-cost-usd <n> --no-publish --json <file>`. It runs every case with and without the plugin; keep `--no-publish`, or the report may go to claude.ai. A case is `evals/<case>/prompt.md` plus `graders/*.md` with `type: regex`, `tool_used` or `file_exists` (free) or `llm` (paid). Starts when it should: `type: tool_used`, `tool: Skill`. Stays quiet: add `min: 0`, `max: 0`, `arm: both`. Counts are in `cases[].arms.with[]` and `without[]`: `passed`, `costUsd`, `durationSeconds`. For one rule group, run a copy of the plugin without that group with `--ablation none`. For tasks that need a prepared project, or a lone instruction file (the command takes plugins only), start fresh `claude -p` sessions in project copies instead, with and without `--plugin-dir` or the file.
