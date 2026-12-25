# prompt-check (On-Demand Prompt Auditor & Trimmer)

Load ONLY when the user asks to audit or trim AI-facing prompt, skill, or instruction files (or when `prompt` is subscribed and prompt files changed significantly).

**Core principle**: Length is a soft aim, quality is the hard bar. Contradictions, dead pointers and rules nobody can follow must be fixed; being over the length aim alone is only a note. Never compress readable instructions into dense pseudo-code just to hit a line budget, and never raise reasoning effort to compensate for a bloated or unclear prompt — fix the instructions first.

## 1. Six Questions (each answer needs evidence)

Read the entry file, then every file it routes to. Quote `file:line` for each finding.

| Id | Ask | Weak answer |
| :--- | :--- | :--- |
| `agree` | **Contradictions**: do two files or sections tell the reader to do different things in the same situation? | "Build directly when clear" in one file, "always wait for confirmation" in another |
| `reach` | Is every rule loaded when it is needed? Look for dead pointers, files no route leads to, conditions that never happen, and key rules buried in a file read too late. | A routed file was renamed; a module is named but nothing loads it |
| `clear` | Would a capable model new to the project do the same thing each time? Look for "appropriately", "as needed" or "try to" without a condition, and bans with no alternative. | Two careful readers would act differently |
| `current` | Does it fit today's tools, files and models? Look for retired tools, lint rules CI already covers, and nagging written for weaker models. | "Read every doc before any edit" |
| `tested` | Was it tried on 3–5 real tasks in a fresh session, and did the reader do what the text says? | Never run since it was last changed |
| `lean` | Does everything that is always loaded earn its place? Say how long it is and what could move to a file read on demand. | Rare cases sit in the entry file |

### Score

- Give each a `score` (0–10), a `basis`, one line of `evidence`, and `advice` when below 6 (same form as `procedures/product-score.md`: `fix` names the file, the line and the new wording; `look` names the task to try).
- `basis`: `observed` = you read the lines and can quote them, or for `tested`, you ran the tasks. `inferred` = guessed from part of the files, or for `tested`, walked through by hand. `none` = not checked.
- **0–2** it breaks real work or was not checked. **3–5** readers will sometimes go wrong. **6** pass: no known contradiction or dead route. **7–8** held up on several real tasks. **9–10** held up over months and across different models.
- A contradiction or dead route you can quote keeps `agree` or `reach` at 5 or below until it is fixed.
- Record it with `record_review_score` (`track: prompt`, `prompt: {"agree": {...}, ...}` with all six ids). The tool works out the total: at most 1 above the weakest of `agree`, `reach`, `clear`, `tested`. `lean` alone never fails a prompt. 6 or more holds up; below 6 needs work.
- Prefer a fresh read-only reviewer: whoever wrote the text reads what they meant, not what it says.

## 2. Safe Trimming Workflow (When Editing Project Instruction Files)

1. **Back up first**: Create a `.bak` copy before modifying any instruction file.
2. **Trim one rule group at a time**: Remove cut candidates by category (formatting -> generic style -> old-model nags), never in one blind pass.
3. **Propose with diff first**: Write `<file>.proposed` alongside the original and show a unified diff before replacing the real file.
4. **Regression check**: Re-run 3–5 representative real tasks (or include a concrete 3–5 task retest plan) to verify quality does not drop; restore any group whose removal hurts quality.

## 3. Structural Hygiene

- Module `prompt` needs `.maus/prompt-budget`, one rule per line. Length is an `aim` (prints a note); `deny`, `need` and `refs` block. Use a hard `limit` (same form as `aim`) only when something really cuts the text off or the user asks for it. Start small and add a rule when a real problem shows up:

```
# aim <files> <lines|-> <characters|-> [<tokens|->]
aim skills/**/*.md 150 - 2500
# deny / need <files> <Python regex>
deny skills/**/*.md (?i)\b(as needed|as appropriate)\b
need skills/my-skill/SKILL.md (?m)^description:
# refs <files> <folder>: files and "x.md section N" named in the text must exist there
refs skills/my-skill/**/*.md skills/my-skill
```

- Keep entry files scannable with progressive disclosure: put rare-branch details in on-demand files instead of dumping everything into an always-loaded file.
- Keep shared prompt files client-neutral; isolate host-specific tool names inside `adapters/`.
- Verify that user-facing rules never leak internal AI tags (`BLOCK`, `NEEDS_DECISION`, `PASS`) or internal filenames into replies meant for non-technical users.

## 4. Output Format

Report concrete findings (`location — failure mode -> suggested simplification`), show the unified diff if trimming, and list any ambiguous policy trade-offs as 1–3 Decisions for the user.
