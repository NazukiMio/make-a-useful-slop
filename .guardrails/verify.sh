#!/usr/bin/env bash
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
# shellcheck source=/dev/null
. "$ROOT/.guardrails/lib.sh"

REPORT="artifacts/verify-report.json"
mkdir -p artifacts

HEAD_SHA=$(git rev-parse --verify -q HEAD) || {
  echo "[verify] no commits yet; commit first so evidence can bind to HEAD." >&2
  exit 1
}
GATE2=""
[ -f .guardrails/gate2.sha ] && GATE2=$(tr -d '[:space:]' <.guardrails/gate2.sha)
INIT_SHA="$GATE2"
[ -f .guardrails/gate2-init.sha ] && INIT_SHA=$(tr -d '[:space:]' <.guardrails/gate2-init.sha)

# manifest
MANIFEST_OK=false
if [ -f .guardrails/manifest.sha256 ] && shasum -a 256 -c .guardrails/manifest.sha256 >/dev/null 2>&1; then
  MANIFEST_OK=true
fi

# tamper diff since the Gate 2 seal
TAMPER=""
if [ -z "$GATE2" ] || ! git cat-file -e "$GATE2" 2>/dev/null; then
  TAMPER=".guardrails/gate2.sha (missing or unknown commit)"
else
  if [ "$(git cat-file -t "$GATE2")" = commit ] && ! git merge-base --is-ancestor "$GATE2" HEAD; then
    TAMPER=".guardrails/gate2.sha (not an ancestor of HEAD)"$'\n'
  fi
  if [ -n "$INIT_SHA" ] && [ "$INIT_SHA" != "$GATE2" ]; then
    if ! git cat-file -e "$INIT_SHA" 2>/dev/null; then
      TAMPER="${TAMPER}.guardrails/gate2-init.sha (unknown commit)"$'\n'
    elif [ "$(git cat-file -t "$INIT_SHA")" = commit ] && ! git merge-base --is-ancestor "$INIT_SHA" HEAD; then
      TAMPER="${TAMPER}.guardrails/gate2-init.sha (not an ancestor of HEAD)"$'\n'
    fi
  fi
  TAMPER="$TAMPER$(git -c core.quotePath=false diff --name-only "$GATE2..HEAD" -- \
    .guardrails/ ':(exclude).guardrails/gate2.sha' ':(exclude).guardrails/gate2-init.sha' \
    ':(exclude).guardrails/manifest.sha256' \
    .allcodeisslop/ .harness/ \
    .gitleaks.toml '.golangci.*' 'eslint.config.*' tsconfig.json pyproject.toml ruff.toml \
    .ruff.toml mypy.ini package.json .github/workflows/)"
fi

# secrets over full history
GL_CONFIG=""
[ -f templates/.gitleaks.toml ] && GL_CONFIG="templates/.gitleaks.toml"
[ -f .gitleaks.toml ] && GL_CONFIG=".gitleaks.toml"
GITLEAKS_EXIT=0
if command -v gitleaks >/dev/null 2>&1; then
  if [ -n "$GL_CONFIG" ]; then
    gitleaks git --redact --no-banner --config="$GL_CONFIG" . || GITLEAKS_EXIT=$?
  else
    gitleaks git --redact --no-banner . || GITLEAKS_EXIT=$?
  fi
else
  echo "[verify] gitleaks missing: brew install gitleaks" >&2
  GITLEAKS_EXIT=127
fi

# partition tracked files
TS_FILES=()
PY_FILES=()
GO_FILES=()
OTHER_CODE=()
ALL_CODE=()
while IFS= read -r -d '' f; do
  kind=$(code_kind "$f")
  [ "$kind" = none ] && continue
  [ -f "$f" ] || continue
  ALL_CODE+=("$f")
  is_infra_path "$f" && continue
  case "$kind" in
    ts) TS_FILES+=("$f") ;;
    py) PY_FILES+=("$f") ;;
    go) GO_FILES+=("$f") ;;
    other) OTHER_CODE+=("$f") ;;
  esac
done < <(git -c core.quotePath=false ls-files -z)

SUPPRESS=""
for f in "${TS_FILES[@]}" "${PY_FILES[@]}" "${GO_FILES[@]}" "${OTHER_CODE[@]}"; do
  out=$(suppression_hits_file "$f")
  [ -z "$out" ] || SUPPRESS="$SUPPRESS$out"$'\n'
done

COMMENT_EXIT=0
if [ "${#ALL_CODE[@]}" -gt 0 ]; then
  python3 .guardrails/comment-guard.py "${ALL_CODE[@]}" || COMMENT_EXIT=$?
fi

LINT_EXIT=0
TEST_EXIT=0
lint() { "$@" || LINT_EXIT=1; }
unit() { "$@" || TEST_EXIT=1; }

if [ "${#GO_FILES[@]}" -gt 0 ]; then
  has_cfg=$(find . -maxdepth 1 -name '.golangci.*' -print | head -n 1)
  if [ -f go.mod ] && [ -n "$has_cfg" ] && command -v golangci-lint >/dev/null 2>&1 && command -v go >/dev/null 2>&1; then
    lint golangci-lint run ./...
    unit go test ./...
  else
    echo "[verify] Go present but go.mod, .golangci.*, go, or golangci-lint missing." >&2
    LINT_EXIT=1
  fi
fi
if [ "${#PY_FILES[@]}" -gt 0 ]; then
  if [ -f pyproject.toml ]; then
    lint run_py ruff check "${PY_FILES[@]}"
    lint run_py mypy --strict "${PY_FILES[@]}"
    if [ -d tests ] || has_files 'test_*.py' '*_test.py'; then
      run_py pytest -q
      rc=$?
      [ "$rc" -eq 0 ] || [ "$rc" -eq 5 ] || TEST_EXIT=1
    fi
  else
    echo "[verify] Python present but no pyproject.toml." >&2
    LINT_EXIT=1
  fi
fi
if [ "${#TS_FILES[@]}" -gt 0 ]; then
  has_cfg=$(find . -maxdepth 1 -name 'eslint.config.*' -print | head -n 1)
  if [ -f tsconfig.json ] && [ -n "$has_cfg" ]; then
    lint run_js tsc typescript --noEmit
    lint run_js eslint eslint --max-warnings=0 "${TS_FILES[@]}"
    if has_files '*.test.*' '*.spec.*'; then
      unit bun test
    fi
  else
    echo "[verify] TS present but tsconfig.json or eslint.config.* missing." >&2
    LINT_EXIT=1
  fi
fi
if [ "${#OTHER_CODE[@]}" -gt 0 ]; then
  if [ -f .guardrails/lang-rules.sh ]; then
    for f in "${OTHER_CODE[@]}"; do
      bash .guardrails/lang-rules.sh --covers "${f##*.}" || {
        echo "[verify] Unguarded language file: $f. Invoke .allcodeisslop/skills/lang-guardrail-forge/SKILL.md." >&2
        LINT_EXIT=1
      }
    done
    lint bash .guardrails/lang-rules.sh "${OTHER_CODE[@]}"
  else
    echo "[verify] Unguarded language files (${OTHER_CODE[*]}). Invoke .allcodeisslop/skills/lang-guardrail-forge/SKILL.md." >&2
    LINT_EXIT=1
  fi
fi

CLEAN=true
[ -z "$(git status --porcelain -- . ':(exclude)artifacts')" ] || CLEAN=false

to_array() { printf '%s' "$1" | jq -R -s 'split("\n") | map(select(length > 0))'; }
TAMPER_JSON=$(to_array "$TAMPER")
SUPPRESS_JSON=$(to_array "$SUPPRESS")

PASS=false
if [ "$MANIFEST_OK" = true ] && [ "$TAMPER_JSON" = "[]" ] && [ "$SUPPRESS_JSON" = "[]" ] &&
  [ "$CLEAN" = true ] && [ "$GITLEAKS_EXIT" -eq 0 ] && [ "$COMMENT_EXIT" -eq 0 ] &&
  [ "$LINT_EXIT" -eq 0 ] && [ "$TEST_EXIT" -eq 0 ]; then
  PASS=true
fi

jq -n \
  --arg head_sha "$HEAD_SHA" --arg gate2_sha "$GATE2" --arg init_sha "$INIT_SHA" \
  --arg timestamp_utc "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --argjson manifest_ok "$MANIFEST_OK" --argjson worktree_clean "$CLEAN" \
  --argjson tamper_files "$TAMPER_JSON" --argjson suppression_hits "$SUPPRESS_JSON" \
  --argjson gitleaks_exit "$GITLEAKS_EXIT" --argjson comment_exit "$COMMENT_EXIT" \
  --argjson lint_exit "$LINT_EXIT" --argjson test_exit "$TEST_EXIT" \
  --argjson overall_pass "$PASS" \
  '{head_sha: $head_sha, gate2_sha: $gate2_sha, init_sha: $init_sha,
    timestamp_utc: $timestamp_utc, manifest_ok: $manifest_ok, worktree_clean: $worktree_clean,
    tamper_files: $tamper_files, suppression_hits: $suppression_hits,
    gitleaks_exit: $gitleaks_exit, comment_exit: $comment_exit,
    lint_exit: $lint_exit, test_exit: $test_exit, overall_pass: $overall_pass}' >"$REPORT"

cat "$REPORT"
if [ "$PASS" = true ]; then exit 0; fi
if [ "$MANIFEST_OK" != true ] || [ "$TAMPER_JSON" != "[]" ]; then exit 2; fi
exit 1
