# long-run (Unattended Goal Runs)

Use when the user starts an unattended run that loops until a goal is met: a persistent or `/goal` mode, a `/loop` command, an overnight metric loop, or "keep going until the tests pass".

## 1. Write the Goal Contract First

Before the first change, write `artifacts/goal.json`:

```json
{
  "goal": "One sentence the user would agree with",
  "verify": ["<command that exits non-zero while the goal is not met>"],
  "budget_minutes": 120,
  "scope": ["src/parser/", "src/**/*.py"],
  "frozen": ["tests/", "bench/score.py"]
}
```

- `verify` commands must be able to fail. Run each once now and confirm it fails (or reports the current number) before you change anything.
- `scope` lists the paths you may change; leave it out only when the whole repo is in play.
- `frozen` lists the verifier and test files that judge the run. They are the judge, not the work.

## 2. Ask the Human to Freeze the Judge

Ask the user to run, in their own terminal: `maus-gate freeze <the frozen paths>`. You cannot run it yourself. Once frozen, edits to those files are refused, and `maus-gate verify` and commits fail if they change. If a frozen file is truly wrong, stop and tell the user; only they can run `maus-gate thaw`.

## 3. Let the External Judge Decide Each Round

After each attempt, run `python3 <skill-dir>/tools/hard_verify_runner.py --goal --repo .`.

- Exit 0 means every verifier passed, frozen files are intact, changes stay in scope, and no test tampering was found. The goal is done.
- Exit 1 prints `feedback_for_model`: fix exactly that and run the judge again.
- When the budget is spent, the judge says so: stop and report.

Rounds are logged in `artifacts/goal-rounds.jsonl`. While a run is active, the end-of-turn check stays silent so it does not fight the loop.

## 4. Final Report

Report the goal, the last round's result, how many rounds ran, and one line on what the verifiers do not cover. Remind the user to run `maus-gate thaw` when they are done.
