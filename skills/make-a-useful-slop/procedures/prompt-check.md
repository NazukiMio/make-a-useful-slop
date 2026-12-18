# prompt-check (On-Demand Prompt Auditor & Trimmer)

Load ONLY when the user asks to audit or trim AI-facing prompt, skill, or instruction files (or when `prompt` is subscribed and prompt files changed significantly).

**Core principle**: Prompt clarity and logical consistency matter far more than artificial line-count caps. Never compress readable instructions into dense pseudo-code just to hit a line budget, and never raise reasoning effort to compensate for a bloated or unclear prompt — fix the instructions first.

## 1. Four-Point Prompt Audit Checklist

When auditing prompt, skill, or instruction files, check these four real failure modes:

1. **Contradictions**: Two files or sections prescribe conflicting behavior (e.g., an entry rule says "build directly when clear" while a sub-file says "always wait for confirmation before coding").
2. **Unreachable branches & dead routing**: A procedure, module, or condition is referenced in routing tables but never triggered, or points to a deleted/renamed file.
3. **Stale rules & old-model nags**: Instructions still reference retired tools, generic formatting/lint rules (belong in CI), or old-model nags ("stop and ask after step 1", "read every doc before any edit").
4. **Attention-diluting negative bans & vague hedges**: Remove "never do X" bans for unbuilt ideas absent from the codebase, and replace criteria-free hedges ("appropriately", "as needed", "try to") with concrete trigger conditions.

## 2. Safe Trimming Workflow (When Editing Project Instruction Files)

1. **Back up first**: Create a `.bak` copy before modifying any instruction file.
2. **Trim one rule group at a time**: Remove cut candidates by category (formatting -> generic style -> old-model nags), never in one blind pass.
3. **Propose with diff first**: Write `<file>.proposed` alongside the original and show a unified diff before replacing the real file.
4. **Regression check**: Re-run 3–5 representative real tasks (or include a concrete 3–5 task retest plan) to verify quality does not drop; restore any group whose removal hurts quality.

## 3. Structural Hygiene (No Hard User-Facing Line Caps)

- Keep entry files scannable with progressive disclosure: put rare-branch details in on-demand files instead of dumping everything into an always-loaded file.
- Keep shared prompt files client-neutral; isolate host-specific tool names inside `adapters/`.
- Verify that user-facing rules never leak internal AI tags (`BLOCK`, `NEEDS_DECISION`, `PASS`) or internal filenames into replies meant for non-technical users.

## 4. Output Format

Report concrete findings (`location — failure mode -> suggested simplification`), show the unified diff if trimming, and list any ambiguous policy trade-offs as 1–3 Decisions for the user.
