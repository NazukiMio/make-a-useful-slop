# prompt-check (On-Demand Prompt Auditor)

Load ONLY when the user asks to audit AI-facing prompt, skill, or instruction files (or when `prompt` is subscribed and prompt files changed significantly).

**Core principle**: Prompt clarity and logical consistency matter far more than artificial line-count caps. Never compress readable instructions into dense pseudo-code just to hit a line budget.

## 1. Four-Point Prompt Audit Checklist

When auditing prompt, skill, or instruction files, check these four real failure modes:

1. **Contradictions**: Two files or sections prescribe conflicting behavior (e.g., an entry rule says "build directly when clear" while a sub-file says "always wait for confirmation before coding").
2. **Unreachable branches & dead routing**: A procedure, module, or condition is referenced in routing tables but never triggered, or points to a deleted/renamed file.
3. **Stale rules**: Instructions still reference old file paths, retired tools, deprecated modes, or workflows that no longer match the actual codebase.
4. **Attention-diluting negative bans & vague hedges**: Remove "never do X" bans for unbuilt ideas absent from the codebase, and replace criteria-free hedges ("appropriately", "as needed", "try to") with concrete trigger conditions.

## 2. Structural Hygiene (No Hard User-Facing Line Caps)

- Keep entry files scannable with progressive disclosure: put rare-branch details in on-demand files instead of dumping everything into an always-loaded file.
- Keep shared prompt files client-neutral; isolate host-specific tool names inside `adapters/`.
- Verify that user-facing rules never leak internal AI tags (`BLOCK`, `NEEDS_DECISION`, `PASS`) or internal filenames into replies meant for non-technical users.

## 3. Output Format

Report only concrete findings (`location — failure mode -> suggested simplification`) and list any ambiguous policy trade-offs as 1–3 Decisions for the user.
