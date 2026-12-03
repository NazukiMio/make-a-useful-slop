# bootstrap
1. Read package from `onboarding.md` (run it first if unset; never ask twice). Ask optional `high_risk_paths` only when touching auth, money, or private data (repo-relative globs like `internal/auth/**,internal/billing/**`; no `./`, `..`, or trailing `/`).
2. Locate assets `$SRC`: use `resources/` inside this skill dir; under markdown-only installs, use `$MAKEAUSEFULSLOP_HOME` (ask for source repo path if unset).
3. Before copying or writing configs, run this read-only probe at repo root and save stdout as `hook_mode` (inspect existing hook via `git rev-parse --git-path hooks/pre-commit`; investigate if probe fails):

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

4. Copy missing files from `$SRC/.guardrails/` and `$SRC/templates/.gitleaks.toml`. Reuse existing configs/seals and preserve team hooks/links (verify purpose on name collisions). Initialize missing `.guardrails/profile` (`preset=medium|heavy`; full `modules=a,b,...` if customized; optional `high_risk_paths`; no inline comments; if `prompt` subscribed, write `.guardrails/prompt-budget` per `prompt-check.md` section 1). Append `artifacts/` once to `.gitignore`. Ensure copied gate scripts are executable.
5. Configure repo hooks path only when `hook_mode=default`:

```sh
if [ "${hook_mode:?}" = default ] && [ ! -L .guardrails/pre-commit ] && [ -x .guardrails/pre-commit ] && cmp -s "$SRC/.guardrails/pre-commit" .guardrails/pre-commit; then
  git config --local core.hooksPath .guardrails
fi
```

   - Otherwise keep existing hooksPath and all hooks. Reuse if already invoking commit-gate; else report "MAUS commit gate not wired" and show where to call `"$(git rev-parse --show-toplevel)/.guardrails/commit-gate.sh"` on the existing pre-commit success path preserving exit codes (wire per-repo only for shared hooks).
   - Verify gate fires on the next authorized commit and blocks a bad commit in a temp repo (report "wiring pending verification" until verified; reuse unchanged verified hooks on re-init). Run `.guardrails/commit-gate.sh --doctor`: warn if `gitleaks` missing on unsealed Standard; give 1-line install command for approval on Strict or `high_risk_paths`.
6. Only for Strict or `high_risk_paths` needing first seal: run `.guardrails/reseal.sh --dry-run` to show changed files, then run `.guardrails/reseal.sh` (human approves once; commits & seals via gate, no `--no-verify`). Ask about copying verify CI workflow and `CODEOWNERS` (defer to first delivery when `ask=brief`).
7. New project/feature -> `procedures/product-critique.md`; initialized Standard local small fix -> small-fix path in profile.
8. Upgrade: when `.guardrails/VERSION` is older than `$SRC` (or missing), overwrite gate scripts from `$SRC/.guardrails/` while preserving `profile`, `approved-suppressions.txt`, `prompt-budget`, `linter-exceptions`, and seal files (`gate2.sha`, etc.). On Strict or sealed repos, run `.guardrails/reseal.sh` (`--dry-run` first, human approves once), then re-run `.guardrails/verify.sh`.
9. Uninstall: only on explicit user request, run `.guardrails/uninstall.sh --dry-run` first, then `.guardrails/uninstall.sh` (`--force` needs user approval if uncommitted files exist); do not commit.
