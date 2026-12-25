# product-score (is it worth having?)

Load for an existing-project audit, after the first working version of a new project, or on request; not on every task.

## 1. Questions (each answer needs evidence)

Working code is not a reason to exist. Judge the product first, in plain words:

| Id | Ask | Weak answer |
| :--- | :--- | :--- |
| `used` | Who uses it now, for what, and how often? | Names no real user |
| `demand` | Would people who have never heard of it want it? Who are they, what do they do today, and would the first sentence or screenshot make them try it, or pay? | "Developers", "everyone"; describes features, not a wish |
| `stay` | Why does a user stay? Why do they leave? Would they miss it? | Tried once after installing, never opened again |
| `edge` | How much does it repeat existing open-source projects, and is it better to use than the best of them? Link them. | "Ours is integrated / local / simpler", never compared |
| `script` | Would it be simpler to ask an agent for a small dedicated script and a schedule? What would be lost? | Nothing the user would notice |
| `focus` | Which features carry the core workflow, and which exist because they were easy to add? Compare size with real use. | Most of the code serves the second kind |
| `flow` | Does the core workflow work from start to finish? | Stops half way, or needs the author's help |
| `ease` | For the people it is meant for, through the way they really use it, how much effort does the main job take, the first time and every time after? See section 2. | Effort the job does not need: hidden steps, unclear errors, no undo |

- `used` and `demand` are separate. A new product may have no users and still be wanted; a tool used daily by its author may appeal to nobody else. Rate both honestly.
- For `used`, the author's own repeated use counts; "I might use it" does not. For `demand`, look for people asking for this, paying for it or using a rival. Interest in a rival or in the category shows demand for the need, not for this product, so it is `inferred`.
- `flow` asks whether it works, `ease` whether it is pleasant to get there. Planned or half-done improvements do not count yet.

## 2. Ease of use

Name the intended user and their main way in, then do the main job through it and compare with how they do it today.

| Way in | Look at |
| :--- | :--- |
| Command line | Help and examples, sensible defaults, errors that say what to do next, dry run or undo, output a script can use |
| Screen or wizard | Is the next action obvious, steps to finish, waiting and failure states, going back, keyboard and repeat use |
| API, library or agent tool | Time to a first working call, names, error messages, examples that run |

- **Complex is not the same as hard to use.** Professional software may take weeks to learn. Judge whether trained users get faster and whether the difficulty comes from the job; mark down only avoidable effort. Judge beginners' needs only if beginners are the intended user.
- A good command line can score as high as a good screen. Do not mark a project down for having no screen, unless its intended users cannot work without one.
- Doing the job through the real way in is `observed`; reading code, docs or an earlier audit is `inferred`. Say in the evidence which user and way in you judged.
- **UI module on**: also use the latest visual review (`procedures/frontend-visual-review.md`) as evidence. Looks alone neither pass nor fail `ease`.
- **UI module off**: the check above is enough. Do not load the UI files or turn the module on. If a screen is the main way in, say its looks were not reviewed, and offer the module once as `look` advice when the screen is what holds people back.
- `ease` counts as one of the eight answers and is never the reason to stop: the tool keeps the result at "narrow" or better if only `ease` would push it to "stop".

## 3. Score

Prefer a fresh read-only reviewer: builders score too high.

- Give each question a `score` (0–10), a `basis` and one line of `evidence`:
  - `observed`: you ran it, compared it side by side, saw usage records, or the user told you how they use it. `inferred`: from code or docs only. `none`: nothing found.
- **0–2** evidence against it, or none. **3–5** plausible but unproven, or no better than what exists. **6** pass: observed to hold. **7–8** observed repeatedly, and better than the strongest alternative side by side. **9–10** several independent users over months would object to losing it.
- Most projects do not reach 6; that is normal. Never raise a score for kindness, effort, code quality or tests; never lower one to look strict.
- Record it with `record_review_score` (`track: prod`, `product: {"used": {"score": 4, "basis": "inferred", "evidence": "..."}, ...}` with all eight ids). The tool works out the total: no evidence counts for at most 2, inferred for at most 5, and the total stays within 1 point of the weakest of `stay`, `edge`, `script` and the better of `used` and `demand`.

## 4. Advice and result

- Every answer below 6 needs `advice`, up to four items, in the user's language and specific to this project:
  - `{"kind": "fix", "text": "..."}` when an agent can change it: name the feature, file area or flow, what to do with it, and how to tell it worked. "Reduce bloat" is not advice; "remove the clone wizard, unused since November; backup and restore must still pass" is.
  - `{"kind": "look", "text": "...", "links": [{"title": "...", "url": "https://..."}]}` when no code change can settle it: which existing project to try and which task to do side by side, or a short research plan (question, where to look, what answer would change the decision, when to stop). Link only pages you opened.
  - Never offer code as the answer to missing users or a missing reason to exist.
- Result: 6 or more keep going, 3 to 6 narrow it, below 3 stop. Tell the user the result, the weakest answer and the first item to act on. Stopping or cutting is always the user's Decision.
