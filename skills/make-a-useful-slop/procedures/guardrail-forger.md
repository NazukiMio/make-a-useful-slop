# guardrail-forger

Resolve base templates from this skill's `resources/templates/` (markdown-only: `$MAKEAUSEFULSLOP_HOME/templates/`). Never reference undeclared paths.

## 1. Initial Setup (Standard stops at step 4)
1. Read `docs/spec/02-arch.md`; run `maus-gate doctor` to check linters (Go `golangci-lint`, Py `ruff`/`mypy`, TS `bun`/`eslint`/`tsc`); if missing, give a 1-line install command for approval.
2. Generate configs and fill `[FORGER_INJECTION_SLOT: ...]`:
   - Go: `go-golangci-base.yml` -> `.golangci.yml`; run `golangci-lint config verify`;
   - Python: merge `py-ruff-base.toml` into `pyproject.toml`;
   - TS: `ts-eslint-base.mjs` -> `eslint.config.mjs`. Skip this when the root `package.json` already declares `typecheck`/`lint`/`test` scripts (e.g. workspaces): the gate runs those.
3. For explicit cross-module boundaries, include ban reason and replacement module in lint error messages.
4. **`standard` stops here and commits configs**: Skip `/tmp` drills and sealing during normal `standard` setup; if `high_risk_paths` is set, seal via `maus-gate reseal` per `bootstrap.md` step 6.
5. **`strict` (or user-requested seal) only**: Run 1 negative + 1 positive boundary drill in `mktemp -d`; then run `maus-gate reseal --dry-run` (show changed files to user) and `maus-gate reseal` (human approves once; commits via gate, never `--no-verify`).

## 2. Linter Version-Lag Exceptions (`.maus/linter-exceptions`)
- When a static linter lags behind a newly released language version (not a code bug), **never** use `--no-verify` or inline suppressions. Ask a human to add a scoped entry to `.maus/linter-exceptions` (if sealed, reseal via `maus-gate reseal`):
  `<tool> [until_tool=<ver>] reason=<non-empty reason>`
- Whitelist ONLY: `golangci-lint`, `mypy`, `ruff`, `eslint` (no wildcards; never exempt `gitleaks`, `comment-guard`, suppression ban, `prompt-check`, `tsc`, `go test`, `pytest`, or `bun test`).
- When active, gate/verify prints an active warning and runs fallback checks (`golangci-lint` -> `go vet ./...` + `go test`; `mypy`/`ruff` -> remaining Python linter + syntax/swallow check + `pytest`; `eslint` -> `tsc --noEmit` or `node --check` + swallow check + `bun test`). Setting `until_tool=<ver>` auto-expires the exception once installed version `>= <ver>`.

## 3. Same Issue Reworked >=2 Times (Turn Lessons into Rules)
When corrected or the same structural/syntax/UX issue recurs >=2 times, propose fixes top-down (never stop at a doc note):
**1. Physical arch/directory isolation -> 2. Strong types / UI structural constraints -> 3. Lint rule with fix guidance -> 4. Automated regression test -> 5. Docs last.**
Verify each new rule fails on a bad case and passes on a clean case (reseal via `maus-gate reseal` if sealed).
