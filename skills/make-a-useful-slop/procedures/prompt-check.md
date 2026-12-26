# prompt-check (does the text written for AI earn its place?)

Load ONLY when the user asks to audit or trim AI-facing prompt, skill or instruction files, or when `prompt` is on and those files changed a lot.

Reading finds problems; only real runs show whether the rules help. So a read-only audit ends with a list and no score, and a score needs the same tasks done with and without the rules. Length is a soft aim, quality is the hard bar: never squeeze clear text to hit a number, and never raise reasoning effort to make up for unclear text.

## 1. Machine check (free)

Run `python3 <skill-dir>/tools/prompt_structure_check.py --repo <project> --markdown`. It lists what is loaded first and its size, named files that do not exist, files nothing leads to, circular jumps, the same rule in two places, and "do" next to "do not" on the same subject. The last two are pairs to read, not findings: drop those that turn out fine.

## 2. Read for what the machine cannot see

Read the entry file, then every file it routes to. Prefer a fresh read-only reviewer: whoever wrote the text reads what they meant.

| `kind` | Look for |
| :--- | :--- |
| `clash` | **Contradictions**: two places tell the reader to do different things in the same situation |
| `dead` | A pointer to something gone, a condition that never happens, a tool that no longer exists |
| `unread` | A rule that sits where nobody looks when it is needed |
| `repeat` | The same rule twice, so one copy will go stale |
| `vague` | "Appropriately", "try to" or a ban with no alternative: two careful readers would act differently |
| `stale` | Nagging written for weaker models, or what a lint or test already enforces |
| `long` | Rare cases that are always loaded |

Each finding quotes its place as `file:line "words"` (two places for `clash` and `repeat`), says what goes wrong and gives the new wording. `basis`: `observed` = you read both places and can name a situation where the reader goes wrong; `inferred` = suspected. Leave out matters of taste. When it matters, have a second model read the same files without your list; what only one of you found is `inferred` until checked.

## 3. Real runs (cost money, so ask first)

Tell the user the price before starting: tasks x sides x repeats x the cost of one run (measure one run first). A useful start is 4 tasks, both sides, 3 repeats. Fewer than 3 runs a side show nothing. Fix the number of repeats before the first run: repeats added later to a task that looked interesting count for that task's ledger row, never for the total. Set a spending limit. If the user says no, stop here: the findings still stand and the round is recorded as not tried.

- **Tasks**: take real requests, worded as the user would. Half are where the rules should step in, half where they should stay out of the way (a small fix, a question). Pick tasks the model could get wrong; if both sides always pass, the task shows nothing about the rules.
- **Judge**: a command or script that checks the result, written before the first run and kept where the model cannot see it. Prove it accepts a right answer and rejects an untouched project.
- **Sides**: with the rules, and without them. Same task, same model, a fresh session and a fresh copy of the project each time, sides taking turns. Use sample data only, and name the folder in every command that writes.
- **Rule groups**: to see which rules carry the weight, take out one group at a time (all formatting rules, all review rules), not single lines. Runs without any rules can be kept and used again; runs with rules go out of date when the text changes.
- **Followed**: pick one to three rules a script can check in the results and count how often they were kept.
- Use the client's own evaluation command where the adapter page names one. Otherwise start fresh sessions from the command line; a short loop is enough, do not build a test system.

## 4. Rule ledger

One row per rule group, including the ones nobody tried. The tool sets the verdict from the counts:

| Verdict | Means | Do |
| :--- | :--- | :--- |
| useful | Results get worse without it | Keep |
| same | No difference on these tasks | Suggest removing it. Keep it only if it guards against rare, costly harm (data loss, leaks), and say so in `note` |
| harmful | Results get better without it | Remove |
| unsure | Too few runs or too small a gap | More runs, or leave it |
| untested | No task, or the group never came into play | Add a task, or admit it is unknown |

## 5. Record and report

Write the report and record the round before you answer the user, also when the runs finish later or the project does not use MAUS yet. Neither changes the audited text.

- Write the full report to `artifacts/prompt-review.md`: findings, tasks and judges, commands, counts, ledger, what was not tried. Report counts as they came out, failed runs included.
- Record it with `record_review_score`, `track: prompt`, `report_path`, a one-sentence `summary`, and
  `prompt: {"findings": [{"kind": "clash", "basis": "observed", "at": ["a.md:3 \"...\"", "b.md:9 \"...\""], "problem": "...", "fix": "..."}], "ledger": [{"group": "Review", "with": [6, 6], "without": [6, 6], "fired": true, "note": "..."}, {"group": "Wording"}], "runs": {"model": "...", "tasks": "...", "with": {"passed": [11, 12], "usd": 4.1, "seconds": 900}, "without": {"passed": [8, 12], "usd": 2.0, "seconds": 500}}, "fires": {"should": [6, 6], "quiet": [5, 6]}, "followed": [5, 6], "advice": [...]}`.
  Leave out `runs`, `fires` and `followed` when there were none. `usd` and `seconds` are sums over the runs. `advice` has the same form as in `procedures/product-score.md` section 7.
- Send counts, never scores. The tool scores four things: `useful` (5 = no proven difference), `fires` (starts when it should, stays quiet when it should not), `followed`, and `cost`. The total stays below 6 while any of the first three is below 6 or was not tried; cost alone never fails it. A clash or dead pointer you confirmed means "needs work" whatever the score.
- Tell the user what to fix first, which groups to keep or remove, and what nobody has tried. Removing rules is the user's call: list it under Decisions. The audit itself changes no text.

## 6. Safe Trimming Workflow (When Editing Project Instruction Files)

1. **Back up first**: Create a `.bak` copy before modifying any instruction file.
2. **Trim one rule group at a time**: Remove cut candidates by category (formatting -> generic style -> old-model nags), never in one blind pass.
3. **Propose with diff first**: Write `<file>.proposed` alongside the original and show a unified diff before replacing the real file.
4. **Regression check**: run the tasks from section 3 again without the group; put back any group whose removal makes results worse.

## 7. Structural Hygiene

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
