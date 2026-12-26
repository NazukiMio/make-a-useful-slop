# product-score (is it worth having?)

Load for an existing-project audit, after the first working version of a new project, or on request; not on every task.

Working code is not a reason to exist. The score comes from doing the user's job three ways: with this project, with the strongest existing project, and with a small script. Reading and guessing give no score there.

## 1. Set the job

- Write one sentence: who wants what done. Leave out this project's name, features and design. Take it from what users do, not from the README's list.
- Pick one concrete **core task** with a clear result (input, and what done looks like). All three ways do this same task.
- Prefer a fresh read-only reviewer: builders score too high. Work on a copy with sample data, never the user's real data, and name the folder in every command that writes, so a failed `cd` cannot hit the real project.
- Tell the user in one line that this takes longer than reading, and what you will try.

## 2. Are the features needed?

List the main features (up to 12, as the user sees them, not by file) and put each in one group, with one line of evidence and one action:

| `kind` | Test | Action |
| :--- | :--- | :--- |
| `real` | Without it the core job cannot be finished | Keep, make it better |
| `fake` | Without it no user would notice | Remove |
| `vanity` | Much code or upkeep, and only the author is impressed | Remove or stop |
| `missing` | The core job gets stuck here and nobody built it | Build this first |
| `fantasy` | Depends on something that cannot be done or nobody will provide | Give up |

Ask each feature why it was built: a user got stuck, or it was easy to add? Checks that guard against rare but costly harm (data loss, leaks) are `real` when that harm can happen here.

## 3. Compare

**Existing project (`edge`).** Search first (`procedures/research.md`), then take the strongest one or two that do the same job. Do the core task with it. If nothing similar exists, compare with how people do the job today. Installing or running someone else's project needs the user's yes: ask once, naming the project and its source, and use a temporary folder with no account and no project data. Tools already installed can be tried at once. If the strongest one is the same project (an installed release, or the source this was copied from), say so, then compare with the next one. Not able to try any: say "docs only" and leave `edge` unscored.

**Small script (`script`).** Before opening this project's code, write the smallest script that does the core task in an empty temporary folder, from section 1 alone, one attempt. If you already know the code, give a fresh helper only section 1 instead. Run the script and this project on the same task.

For each, note the steps, result and where it got stuck, then the gap: what one does that the other does not, and whether this user would miss it. "Ours is integrated, local or simpler" is not a gap until the task shows it.

## 4. Score

Five answers, each with a `score` (0–10), a `basis` and one line of `evidence`:

| Id | Ask |
| :--- | :--- |
| `edge` | On the same task, is it better for this user than the strongest existing project? |
| `script` | On the same task, does it do something the script does not, that this user would miss? |
| `real` | Do the features serve the core job? The share of `real` rows in section 2 is the ceiling. |
| `flow` | Does the core task work from start to finish without the author's help? |
| `ease` | For the intended user and their real way in, how much effort does the core task take, first time and later? See section 5. |

- `basis`: `observed` = you ran it or the user told you how they use it; `inferred` = from code or docs; `none` = nothing found. `edge` and `script` count only when `observed`, with a matching `compare` row. Otherwise leave their `score` out: they show as "not compared" and there is no total. Never run a token comparison to get a number.
- **0–2** evidence against it, or none. **3–5** no better than what exists, or unproven. **6** pass: holds on the core task. **7–8** clearly better, more than one task tried. **9–10** several independent people over months would object to losing it.
- Most projects do not reach 6; that is normal. Never raise a score for kindness, effort, code quality or tests; never lower one to look strict.

## 5. Ease of use

| Way in | Look at |
| :--- | :--- |
| Command line | Help and examples, sensible defaults, errors that say what to do next, dry run or undo, output a script can use |
| Screen or wizard | Is the next action obvious, steps to finish, waiting and failure states, going back, keyboard and repeat use |
| API, library or agent tool | Time to a first working call, names, error messages, examples that run |

- **Complex is not the same as hard to use.** Professional software may take weeks to learn. Mark down only effort the job does not need, and judge beginners' needs only if beginners are the intended user. A good command line can score as high as a good screen.
- **UI module on**: also use the latest visual review (`procedures/frontend-visual-review.md`). **Off**: the check above is enough; do not load the UI files. If a screen is the main way in, say its looks were not reviewed.
- `ease` alone never takes the total below 6 and is never the reason to stop.

## 6. Market guess (no score)

Two to four sentences, marked as a guess in the report (Studio already labels the recorded text, so do not repeat it there): who might want it and what they use today, why someone would leave after a week, which outside signals exist. Without usage records nobody can know who uses it or stays. Stars, clones and downloads are background: they can be bought, and they do not say why.

## 7. Verdict, advice, record

Pick the verdict the evidence supports, not the kindest:

| `verdict` | When |
| :--- | :--- |
| `keep` | Total 6 or more |
| `narrow` | One part wins the comparison or carries the job; name it and drop the rest |
| `script` | The script covers what this user needs |
| `switch` | The existing project does the job better; name it and what to move over |
| `stop` | No real need left, or it rests on a `fantasy` |
| `unsure` | A comparison is missing and nothing else settles it; the first advice says how to do that comparison |

- **Advice**: one to three items, most valuable first, in the user's language. `{"kind": "fix", "text": "...", "done": "..."}` when an agent can change it: name the feature, file area or flow and what to do; `done` says how to tell it worked and what must keep working. `{"kind": "look", "text": "...", "done": "...", "links": [{"title": "...", "url": "https://..."}]}` when no code change settles it: what to try or find out; `done` says which answer changes the decision and when to stop. Link only pages you opened. "Reduce bloat" is not advice, and code is never the answer to a missing reason to exist.
- Write the full report to `artifacts/product-review.md`: job and core task, the comparisons with commands and results, the feature table, scores, market guess, what was not tried.
- Record it with `record_review_score`, `track: prod`, `report_path`, a one-sentence `summary`, and
  `product: {"answers": {"edge": {"score": 4, "basis": "observed", "evidence": "..."}, ... all five}, "compare": [{"with": "project", "name": "...", "url": "https://...", "task": "...", "ours": "...", "theirs": "...", "gap": "..."}, {"with": "script", ...}], "features": [{"name": "...", "kind": "real", "evidence": "...", "action": "..."}], "market": "...", "verdict": "narrow", "advice": [...]}`.
  The tool works out the total: the mean, at most 1 point above the lower of `edge` and `script`.
- Tell the user the verdict, what the two comparisons showed and the first item to act on. Stopping, cutting or switching is always the user's Decision; the audit itself changes no code.
