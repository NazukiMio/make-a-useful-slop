# bootstrap
1. Read package from `onboarding.md` (run it first if unset; never ask twice). Ask optional `high_risk_paths` only when touching auth, money, or private data (repo-relative globs like `internal/auth/**,internal/billing/**`; no `./`, `..`, or trailing `/`).
2. Locate assets `$SRC`: use `resources/` inside this skill dir; under markdown-only installs, use `$MAKEAUSEFULSLOP_HOME` (`resources/guardrails` -> `src/guardrails`). Run `$SRC/guardrails/maus-gate` (or `maus-gate` once on PATH).
3. Before writing configs or hooks, run this read-only probe at repo root and save stdout as `hook_mode` (inspect existing hook via `git rev-parse --git-path hooks/pre-commit`; investigate if probe fails):

```sh
set -eu
hooks=$(git rev-parse --path-format=absolute --git-path hooks)
if git config --get core.hooksPath >/dev/null; then
  echo keep
else
  [ "$?" -eq 1 ] || exit 1
  for hook in "$hooks"/*; do
    case "$hook" in *.sample) continue ;; esac
    if [ -f "$hook" ] && [ -x "$hook" ]; then echo keep; exit 0; fi
  done
  echo default
fi
```

4. Target repo stores **configs only** (never copy judge scripts unless user asks for offline `maus-gate vendor`): write `.maus/profile` (`preset=medium|heavy|custom`; Custom requires exact `modules=a,b,...`, optional `manual=critique,structure` (base IDs); on request use `maus-gate verify --include-manual <id>` for manual gate/ui/prompt/security; skip engineering setup without `gate`; optional `high_risk_paths`; no inline comments) and, when security is enabled, missing `.gitleaks.toml` from `$SRC/templates/`. If `prompt` subscribed, write `.maus/prompt-budget` per `prompt-check.md` section 1. Run `maus-gate sync-ignore` to maintain the recommended `# MAUS-START..# MAUS-END` block in `.gitignore` (skipped under `--local-only`; supports `--share-preferences` / `--ignore-deferred`). For optional `--local-only` (unsealed Standard only), append `# MAUS-LOCAL-ONLY-START` .. `.maus/profile` (and optional `.maus/prompt-budget` / `.maus/approved-suppressions.txt` / `.maus/linter-exceptions`) .. `# MAUS-LOCAL-ONLY-END` into `.git/info/exclude` instead of committing `.maus/`.
5. Configure repo pre-commit hook only when `hook_mode=default` (reusing existing `MAUS-MANAGED-PRE-COMMIT`):

```sh
hook_dest="$(git rev-parse --path-format=absolute --git-path hooks)/pre-commit"
if [ "${hook_mode:?}" = default ] && [ ! -e "$hook_dest" ] && [ ! -L "$hook_dest" ]; then
  mkdir -p "$(dirname "$hook_dest")" && cp "$SRC/guardrails/pre-commit" "$hook_dest" && chmod +x "$hook_dest"
fi
```
   - Otherwise keep existing hooksPath and all team hooks. Reuse if already invoking `maus-gate` or `commit-gate.sh`; else report "MAUS commit gate not wired" and show where to call `maus-gate commit` on the existing pre-commit success path preserving exit codes.
   - Verify gate fires on next authorized commit and blocks a bad commit in a temp repo. Run `"$SRC/guardrails/maus-gate" doctor`: warn if `gitleaks` missing on unsealed Standard; give 1-line install command for approval on Strict or `high_risk_paths`.
6. Only for Strict or `high_risk_paths` needing first seal: run `maus-gate reseal --dry-run` to show changed files, then run `maus-gate reseal` (human approves once; writes `.maus/gate-version`, commits & seals via gate, no `--no-verify`). Ask about copying verify CI workflow (`templates/github/workflows/verify.yml`) and `CODEOWNERS` (defer to first delivery when `ask=brief`).
7. New project/feature -> `procedures/product-critique.md`; initialized Standard local small fix -> small-fix path in profile.
8. Upgrade / Migrate: upgrading the global plugin/skill updates the judge automatically. On legacy `.guardrails/` repos, run `maus-gate migrate --dry-run` then `maus-gate migrate` (moves config to `.maus/`, removes vendored scripts; run `maus-gate reseal` if sealed) and re-run `maus-gate verify`.
9. Uninstall: only on explicit user request, run `maus-gate uninstall --dry-run` first, then `maus-gate uninstall` (`--force` needs user approval if uncommitted files exist); keeps `.maus/preferences.json`, does not commit.
