# guardrail-forger

Resolve base templates from this skill's `resources/templates/` (markdown-only: `$MAKEAUSEFULSLOP_HOME/templates/`). Never reference undeclared paths.

## 1. Initial Setup (Standard stops at step 3)
1. Read `docs/spec/02-arch.md` and the repo's own build/test setup. Decide the commands that prove this repo works (its test runner, type checker, linter), the way a new teammate would.
2. Propose them as repo defaults in `.maus/policy.json`: `{"verify": ["<command>", ...]}`. This file is gate config: the human approves the edit (and reseals if the repo is sealed). Per-task proof goes in `artifacts/brief.json` (the inline task brief), not here. Optional starter linter configs live in `resources/templates/` (`go-golangci-base.yml`, `py-ruff-base.toml`, `ts-eslint-base.mjs`); use them only when the repo has no linter yet.
3. **`standard` stops here and commits configs**: Skip `/tmp` drills and sealing during normal `standard` setup; if `high_risk` is set, ask the user to do the first seal with `maus-gate reseal` in their own terminal.
4. **`strict` (or user-requested seal) only**: Run 1 negative + 1 positive boundary drill in `mktemp -d`; then run `maus-gate reseal --dry-run` (show changed files to user) and ask them to run `maus-gate reseal` in their own terminal (commits via gate, never `--no-verify`).

## 2. Same Issue Reworked >=2 Times (Turn Lessons into Rules)
When corrected or the same structural/syntax/UX issue recurs >=2 times, propose fixes top-down (never stop at a doc note):
**1. Physical arch/directory isolation -> 2. Strong types / UI structural constraints -> 3. Lint rule with fix guidance -> 4. Automated regression test -> 5. Docs last.**
Verify each new rule fails on a bad case and passes on a clean case, and make sure a command in `.maus/policy.json` or the task's proof runs it (if sealed, the user then runs `maus-gate reseal`).
