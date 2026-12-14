#!/usr/bin/env bash
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
GATE_HOME=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=/dev/null
. "$GATE_HOME/lib.sh"
resolve_config_dir

SINCE_REF=""
INCLUDE_MANUAL=""
while [ "$#" -gt 0 ]; do
  case "$1" in
    --include-manual)
      [ "$#" -ge 2 ] || exit 2
      INCLUDE_MANUAL=$2
      shift 2
      ;;
    --since)
      [ "$#" -ge 2 ] || {
        echo "[verify] --since requires a commit ref." >&2
        exit 2
      }
      SINCE_REF="$2"
      shift 2
      ;;
    -h | --help)
      echo "Usage: maus-gate verify [--since <ancestor-ref>] [--include-manual <module>]"
      exit 0
      ;;
    *)
      echo "[verify] Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

emit_legacy_migration_notice

normalize_sha() {
  local raw=$1
  [[ "$raw" =~ ^[0-9a-fA-F]{4,64}$ ]] || return 1
  git cat-file -e "$raw" 2>/dev/null || return 1
  git rev-parse --verify -q "$raw" 2>/dev/null
}

append_tamper() {
  local msg=$1
  [ -n "$msg" ] || return 0
  TAMPER="${TAMPER%$'\n'}"
  if [ -n "$TAMPER" ]; then
    TAMPER="$TAMPER"$'\n'"$msg"
  else
    TAMPER="$msg"
  fi
}

REPORT="artifacts/verify-report.json"
mkdir -p artifacts

HEAD_SHA=$(git rev-parse --verify -q HEAD) || {
  echo "[verify] no commits yet; commit first so evidence can bind to HEAD." >&2
  exit 1
}

PROFILE_LEVEL=$(read_profile) || PROFILE_LEVEL="invalid"
HR_PATTERNS=""
PROFILE_MODULES=""
if [ "$PROFILE_LEVEL" != "invalid" ]; then
  parse_profile || exit 2
  HR_PATTERNS=$PROFILE_HR
  if [ -n "$INCLUDE_MANUAL" ]; then
    case "$INCLUDE_MANUAL" in
      gate|ui|prompt|security) ;;
      *) echo "Use the corresponding MAUS procedure for this module." >&2; exit 2 ;;
    esac
    has_module "$INCLUDE_MANUAL" "$PROFILE_MANUAL" || { echo "Unknown manual module" >&2; exit 2; }
    for item in $PROFILE_MODULES; do
      if [ "${item%%:*}" = "$INCLUDE_MANUAL" ]; then PROFILE_AUTO="$PROFILE_AUTO $item"; fi
    done
  fi
fi

SEAL_REQUIRED=false
if [ "$PROFILE_LEVEL" = "strict" ] \
  || [ -n "$HR_PATTERNS" ] \
  || [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ -f "$GATE2_INIT_FILE" ] \
  || [ -n "$(git log -n 1 --format=%H -- "$MANIFEST_FILE" "$GATE2_FILE" "$GATE2_INIT_FILE" .guardrails/manifest.sha256 .guardrails/gate2.sha .guardrails/gate2-init.sha 2>/dev/null)" ]; then
  SEAL_REQUIRED=true
fi

GATE2_RAW=""
GATE2_NORM=""
[ -f "$GATE2_FILE" ] && GATE2_RAW=$(tr -d '[:space:]' <"$GATE2_FILE")
INIT_RAW="$GATE2_RAW"
INIT_NORM=""
HAS_INIT_FILE=false
if [ -f "$GATE2_INIT_FILE" ]; then
  INIT_RAW=$(tr -d '[:space:]' <"$GATE2_INIT_FILE")
  HAS_INIT_FILE=true
fi

MANIFEST_OK=false
if [ -f "$MANIFEST_FILE" ] && [ -z "$(manifest_missing_core "$(read_modules 2>/dev/null || true)")" ] && manifest_ok; then
  MANIFEST_OK=true
fi

TAMPER=""
if [ "$PROFILE_LEVEL" = "invalid" ]; then
  append_tamper "$PROFILE_FILE (invalid: $(profile_problem))"
fi
if [ -f "$GATE_VERSION_FILE" ] && [ ! -L "$GATE_VERSION_FILE" ] && ! check_gate_version; then
  append_tamper "$GATE_VERSION_FILE (installed gate $GATE_VERSION < required $(tr -d '[:space:]' <"$GATE_VERSION_FILE"))"
fi
if [ "$SEAL_REQUIRED" = true ]; then
  if [ -z "$GATE2_RAW" ] || ! GATE2_NORM=$(normalize_sha "$GATE2_RAW"); then
    GATE2_NORM=""
    append_tamper "$GATE2_FILE (missing or unknown commit)"
  else
    if [ "$(git cat-file -t "$GATE2_NORM")" = commit ] && ! git merge-base --is-ancestor "$GATE2_NORM" HEAD; then
      append_tamper "$GATE2_FILE (not an ancestor of HEAD)"
    fi
    if [ "$LEGACY_CONFIG" -eq 1 ]; then
      GATE2_DIFF=$(git -c core.quotePath=false diff --no-renames --name-only "$GATE2_NORM" HEAD -- \
        .guardrails/ ':(exclude).guardrails/gate2.sha' ':(exclude).guardrails/gate2-init.sha' \
        ':(exclude).guardrails/manifest.sha256' \
        .gitleaks.toml .gitleaksignore .gitattributes '.golangci.*' 'eslint.config.*' tsconfig.json \
        ':(glob)**/tsconfig.json' ':(glob)**/eslint.config.*' ruff.toml .ruff.toml mypy.ini .github/workflows/)
    else
      GATE2_DIFF=$(git -c core.quotePath=false diff --no-renames --name-only "$GATE2_NORM" HEAD -- \
        .maus/ ':(exclude).maus/gate2.sha' ':(exclude).maus/gate2-init.sha' \
        ':(exclude).maus/manifest.sha256' ':(exclude).maus/preferences.json' \
        .gitleaks.toml .gitleaksignore .gitattributes '.golangci.*' 'eslint.config.*' tsconfig.json \
        ':(glob)**/tsconfig.json' ':(glob)**/eslint.config.*' ruff.toml .ruff.toml mypy.ini .github/workflows/)
    fi
    append_tamper "$GATE2_DIFF"
    append_tamper "$(field_tamper "$GATE2_NORM")"
  fi
  if $HAS_INIT_FILE; then
    if [ -z "$INIT_RAW" ] || ! INIT_NORM=$(normalize_sha "$INIT_RAW"); then
      INIT_NORM=""
      append_tamper "$GATE2_INIT_FILE (unknown commit)"
    elif [ "$(git cat-file -t "$INIT_NORM")" = commit ] && ! git merge-base --is-ancestor "$INIT_NORM" HEAD; then
      append_tamper "$GATE2_INIT_FILE (not an ancestor of HEAD)"
    fi
  else
    INIT_NORM="$GATE2_NORM"
  fi
fi

GITLEAKS_HINT="[verify] Secret scan failed (it scans the whole git history). A real secret: remove it, rotate it, and load it from the environment. A false positive, or one already removed but still in an old commit: a human adds the Fingerprint line from the finding above to .gitleaksignore."

# secrets over full history
GL_CONFIG=""
[ -f "$GATE_HOME/../templates/.gitleaks.toml" ] && GL_CONFIG="$GATE_HOME/../templates/.gitleaks.toml"
[ -f templates/.gitleaks.toml ] && GL_CONFIG="templates/.gitleaks.toml"
[ -f .gitleaks.toml ] && GL_CONFIG=".gitleaks.toml"
GITLEAKS_EXIT=0
if [ "$SEAL_REQUIRED" = false ] && ! scan_enabled; then
  GITLEAKS_EXIT=127
elif command -v gitleaks >/dev/null 2>&1; then
  if [ -n "$GL_CONFIG" ]; then
    gitleaks git --redact --no-banner --config="$GL_CONFIG" . || GITLEAKS_EXIT=$?
  else
    gitleaks git --redact --no-banner . || GITLEAKS_EXIT=$?
  fi
  [ "$GITLEAKS_EXIT" -eq 0 ] || echo "$GITLEAKS_HINT" >&2
else
  GITLEAKS_EXIT=127
  if [ "$SEAL_REQUIRED" = true ]; then
    echo "[verify] gitleaks missing: brew install gitleaks" >&2
  else
    echo "[verify] Note: gitleaks not installed; skipped secret scan in lightweight standard mode (install: brew install gitleaks)." >&2
  fi
fi

# partition tracked files
TS_FILES=()
PY_FILES=()
GO_FILES=()
OTHER_CODE=()
ALL_CODE=()
if engineering_enabled; then
  while IFS= read -r -d '' f; do
    kind=$(code_kind "$f")
    [ "$kind" = none ] && continue
    [ -f "$f" ] || continue
    is_infra_path "$f" && continue
    ALL_CODE+=("$f")
    case "$kind" in
      ts) TS_FILES+=("$f") ;;
      py) PY_FILES+=("$f") ;;
      go) GO_FILES+=("$f") ;;
      other) OTHER_CODE+=("$f") ;;
    esac
  done < <(git -c core.quotePath=false ls-files -z)
elif [ "$PROFILE_PRESET" = custom ]; then
  echo "[verify] Note: preset=custom has no automatic 'gate' module; engineering lint/test checks are skipped. Add 'gate' to modules= in .maus/profile to enable them." >&2
fi

SUPPRESS=""
for f in "${TS_FILES[@]}" "${PY_FILES[@]}" "${GO_FILES[@]}" "${OTHER_CODE[@]}"; do
  out=$(suppression_hits_file "$f")
  [ -z "$out" ] || SUPPRESS="$SUPPRESS$out"$'\n'
done

LINT_EXIT=0
TEST_EXIT=0
TESTS_NOT_RUN=""
not_run() {
  printf '[verify] Tests NOT run: %s.\n' "$1" >&2
  TESTS_NOT_RUN="${TESTS_NOT_RUN:+$TESTS_NOT_RUN$'\n'}$1"
}
lint() { "$@" || LINT_EXIT=1; }
lint_tool() {
  local tool=$1
  shift
  "$@" || {
    linter_fail_hint "$tool"
    LINT_EXIT=1
  }
}
if engineering_enabled; then validate_linter_exceptions || LINT_EXIT=1; fi
unit() {
  local runner=$1 rc=0
  shift
  "$@" || rc=$?
  if [ "$runner" = pytest ] && [ "$rc" -eq 5 ]; then
    printf '[verify] %s: no tests collected (exit 5).\n' "$runner" >&2
  elif [ "$rc" -eq 0 ]; then
    printf '[verify] %s: command succeeded (exit 0). See runner output for test counts.\n' "$runner" >&2
  else
    if [ "$rc" -eq 126 ] || [ "$rc" -eq 127 ]; then
      printf '[verify] %s: command could not start (exit %s).\n' "$runner" "$rc" >&2
    else
      printf '[verify] %s: command failed (exit %s).\n' "$runner" "$rc" >&2
    fi
    TEST_EXIT=1
  fi
}

if [ "${#GO_FILES[@]}" -gt 0 ]; then
  if linter_exception_active golangci-lint; then
    if [ -f go.mod ] && command -v go >/dev/null 2>&1; then
      lint go vet ./...
      unit 'go test' go test ./...
    else
      echo "[verify] Go present (golangci-lint exempted) but go.mod or go missing." >&2
      echo '[verify] go test: command not run.' >&2
      LINT_EXIT=1
    fi
  else
    has_cfg=$(find . -maxdepth 1 -name '.golangci.*' -print | head -n 1)
    if [ -f go.mod ] && [ -n "$has_cfg" ] && command -v golangci-lint >/dev/null 2>&1 && command -v go >/dev/null 2>&1; then
      lint_tool golangci-lint golangci-lint run ./...
      unit 'go test' go test ./...
    else
      echo "[verify] Go present but go.mod, .golangci.*, go, or golangci-lint missing." >&2
      echo '[verify] go test: command not run.' >&2
      LINT_EXIT=1
    fi
  fi
fi
if [ "${#PY_FILES[@]}" -gt 0 ] && [ ! -f pyproject.toml ] && syntax_only_ok "$PROFILE_LEVEL" "$HR_PATTERNS"; then
  check_plain_py "${PY_FILES[@]}" || LINT_EXIT=1
  if has_py_tests; then
    py_kind=$(py_unittest_probe)
    case "$py_kind" in
      unittest_only)
        unit 'python3 -m unittest' run_py_unittest
        ;;
      mixed)
        unit 'python3 -m unittest' run_py_unittest
        not_run "Python pytest test files found but pytest was not run (no pyproject.toml; add one so verify can run them)"
        ;;
      *)
        not_run "Python test files found but pytest was not run (no pyproject.toml; add one so verify can run them)"
        ;;
    esac
  else
    echo '[verify] pytest: command not run (no pyproject.toml, no test files found).' >&2
  fi
elif [ "${#PY_FILES[@]}" -gt 0 ]; then
  if [ -f pyproject.toml ]; then
    py_fallback=0
    if linter_exception_active ruff; then
      py_fallback=1
    else
      lint_tool ruff run_py ruff check "${PY_FILES[@]}"
    fi
    if linter_exception_active mypy; then
      py_fallback=1
    else
      lint_tool mypy run_py mypy --strict "${PY_FILES[@]}"
    fi
    if [ "$py_fallback" -eq 1 ]; then
      lint check_plain_py --quiet "${PY_FILES[@]}"
    fi
    if has_py_tests; then
      unit pytest run_py pytest -q
    else
      echo '[verify] pytest: command not run (no test files found).' >&2
    fi
  else
    echo "[verify] Python present but no pyproject.toml." >&2
    echo '[verify] pytest: command not run.' >&2
    LINT_EXIT=1
  fi
fi
if [ "${#TS_FILES[@]}" -gt 0 ] && plain_js_only "${TS_FILES[@]}"; then
  check_plain_js "${TS_FILES[@]}" || LINT_EXIT=1
  if js_check_scripts | grep -qx test; then
    unit "$(js_pm) run test" run_pkg_script "$(js_pm)" test
  elif [ -n "$(subpkg_test_dirs)" ]; then
    run_subpkg_js_tests verify || TEST_EXIT=1
  elif has_files '*.test.*' '*.spec.*'; then
    not_run "JS test files found but package.json declares no test script"
  fi
elif [ "${#TS_FILES[@]}" -gt 0 ]; then
  ts_project_checks verify "$PROFILE_LEVEL" "$HR_PATTERNS" "${TS_FILES[@]}"
  [ "$TS_LINT_RC" -eq 0 ] || LINT_EXIT=1
  [ "$TS_TEST_RC" -eq 0 ] || TEST_EXIT=1
  [ -z "$TS_TESTS_NOT_RUN" ] || not_run "$TS_TESTS_NOT_RUN"
fi
if [ "$(( ${#GO_FILES[@]} + ${#PY_FILES[@]} + ${#TS_FILES[@]} ))" -eq 0 ]; then
  echo '[verify] No built-in test command run (no Go, Python, or JS/TS code).' >&2
fi
PLAIN_SH=()
GUARDED=()
for f in ${OTHER_CODE[@]+"${OTHER_CODE[@]}"}; do
  case "$f" in
    *.sh | *.bash)
      if syntax_only_ok "$PROFILE_LEVEL" "$HR_PATTERNS" && sh_unguarded "$f"; then
        PLAIN_SH+=("$f")
        continue
      fi
      ;;
  esac
  GUARDED+=("$f")
done
if [ "${#PLAIN_SH[@]}" -gt 0 ]; then
  check_plain_sh "${PLAIN_SH[@]}" || LINT_EXIT=1
fi
OTHER_CODE=(${GUARDED[@]+"${GUARDED[@]}"})
if [ "${#OTHER_CODE[@]}" -gt 0 ]; then
  if [ -f "$LANG_RULES_FILE" ]; then
    for f in "${OTHER_CODE[@]}"; do
      bash "$LANG_RULES_FILE" --covers "${f##*.}" || {
        echo "[verify] Unguarded language file: $f. Invoke skill 'make-a-useful-slop' (procedure: lang-forge)." >&2
        LINT_EXIT=1
      }
    done
    lint bash "$LANG_RULES_FILE" "${OTHER_CODE[@]}"
  else
    echo "[verify] Unguarded language files (${OTHER_CODE[*]}). Invoke skill 'make-a-useful-slop' (procedure: lang-forge)." >&2
    LINT_EXIT=1
  fi
fi

if has_module prompt "$PROFILE_AUTO"; then
  if [ -f "$PROMPT_BUDGET_FILE" ]; then
    lint python3 -I -B "$GATE_HOME/prompt-check.py" --config "$PROMPT_BUDGET_FILE"
  else
    echo "[verify] Module 'prompt' is on but $PROMPT_BUDGET_FILE is missing (procedure: prompt-check, section 1)." >&2
    LINT_EXIT=1
  fi
fi

if has_module ui "$PROFILE_AUTO"; then
  UI_RT_STATUS="not_configured"
  UI_RT_EXIT=0
  UI_RT_NOTES=""
  if [ -x "$UI_RUNTIME_FILE" ]; then
    rm -f artifacts/ui-verify.json
    if unit 'ui-runtime' bash "$UI_RUNTIME_FILE"; then
      UI_RT_STATUS="passed"
    else
      UI_RT_STATUS="failed"
      UI_RT_EXIT=1
    fi
  elif ! command -v playwright >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1 && ! command -v google-chrome >/dev/null 2>&1 \
    && [ ! -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ] && [ ! -x "/Applications/Chromium.app/Contents/MacOS/Chromium" ]; then
    UI_RT_STATUS="skipped_missing_browser"
    UI_RT_NOTES="Playwright/Chromium not installed; static UI checks ran only."
    echo "[verify] ui runtime: skipped (Playwright/Chromium missing); static UI checks ran." >&2
  fi
  if [ -f "$GATE_HOME/ui-check.py" ]; then
    if [ -x "$UI_RUNTIME_FILE" ] && [ -f artifacts/ui-verify.json ]; then
      lint python3 -I -B "$GATE_HOME/ui-check.py" --json artifacts/ui-verify.json \
        --runtime-status "$UI_RT_STATUS" --runtime-exit "$UI_RT_EXIT" --runtime-notes "$UI_RT_NOTES" --preserve-runtime
    else
      lint python3 -I -B "$GATE_HOME/ui-check.py" --json artifacts/ui-verify.json \
        --runtime-status "$UI_RT_STATUS" --runtime-exit "$UI_RT_EXIT" --runtime-notes "$UI_RT_NOTES"
    fi
  else
    echo "[verify] Module 'ui' is on but $GATE_HOME/ui-check.py is missing." >&2
    LINT_EXIT=1
  fi
fi

CLEAN=true
[ -z "$(git status --porcelain -- . ':(exclude)artifacts')" ] || CLEAN=false

HIDDEN_INDEX=$(hidden_index_files)
if [ -n "$HIDDEN_INDEX" ]; then
  CLEAN=false
  while IFS= read -r hf; do
    [ -n "$hf" ] || continue
    append_tamper "$hf (assume-unchanged/skip-worktree)"
  done <<<"$HIDDEN_INDEX"
fi

BAD_SYMLINKS=$(forbidden_symlinks)
if [ -n "$BAD_SYMLINKS" ]; then
  while IFS= read -r sf; do
    [ -n "$sf" ] || continue
    append_tamper "$sf (forbidden symlink)"
  done <<<"$BAD_SYMLINKS"
fi

to_array() { printf '%s' "$1" | jq -R -s 'split("\n") | map(select(length > 0))'; }
TAMPER_JSON=$(to_array "$TAMPER")
SUPPRESS_JSON=$(to_array "$SUPPRESS")
NOT_RUN_JSON=$(to_array "$TESTS_NOT_RUN")

DIFF_BASE=""
CHANGED_FILES=""
if [ -n "$SINCE_REF" ]; then
  DIFF_BASE=$(git rev-parse --verify -q "${SINCE_REF}^{commit}") || {
    echo "[verify] Invalid --since commit: $SINCE_REF" >&2
    exit 2
  }
  git merge-base --is-ancestor "$DIFF_BASE" HEAD || {
    echo "[verify] --since commit is not an ancestor of HEAD: $SINCE_REF" >&2
    exit 2
  }
  if [ "$DIFF_BASE" = "$HEAD_SHA" ]; then
    echo "[verify] --since commit equals HEAD ($HEAD_SHA); nothing in diff range." >&2
    exit 2
  fi
  CHANGED_FILES=$(git -c core.quotePath=false diff --no-renames --name-only "$DIFF_BASE..HEAD")
elif [ -n "$INIT_NORM" ] && [ "$(git cat-file -t "$INIT_NORM" 2>/dev/null)" = commit ] && git merge-base --is-ancestor "$INIT_NORM" HEAD; then
  DIFF_BASE="$INIT_NORM"
  CHANGED_FILES=$(git -c core.quotePath=false diff --no-renames --name-only "$DIFF_BASE..HEAD")
else
  CHANGED_FILES=$(git -c core.quotePath=false diff-tree --root --no-commit-id --name-only -r HEAD)
fi

COMMENT_EXIT=0
if [ "${#ALL_CODE[@]}" -gt 0 ]; then
  if [ -n "$DIFF_BASE" ]; then
    python3 "$GATE_HOME/comment-guard.py" --since "$DIFF_BASE" "${ALL_CODE[@]}" || COMMENT_EXIT=$?
  else
    python3 "$GATE_HOME/comment-guard.py" "${ALL_CODE[@]}" || COMMENT_EXIT=$?
  fi
fi
HR_MATCHES=""
if [ -n "$HR_PATTERNS" ] && [ -n "$CHANGED_FILES" ]; then
  HR_MATCHES=$(printf '%s\n' "$CHANGED_FILES" | match_high_risk_files "$HR_PATTERNS") || {
    echo "[verify] Failed to match high_risk_paths patterns." >&2
    exit 2
  }
fi
HR_JSON=$(to_array "$HR_MATCHES")
AUDIT_REQUIRED=false
if has_module security:full "$PROFILE_AUTO" || [ "$HR_JSON" != "[]" ]; then
  AUDIT_REQUIRED=true
fi

# Non-blocking repo hygiene notice: keep root clean and docs/INDEX.md in sync with plans.
STRAY_ROOT=()
UNINDEXED_PLANS=()
while IFS= read -r -d '' tf; do
  case "$tf" in
    */*)
      if [ -f docs/INDEX.md ] && [[ "$tf" == docs/spec/plans/*.md ]]; then
        plan_base=${tf##*/}
        grep -Fq "$plan_base" docs/INDEX.md || UNINDEXED_PLANS+=("$tf")
      fi
      ;;
    *.tmp|*.bak)
      STRAY_ROOT+=("$tf")
      ;;
    *.md)
      case "$tf" in
        README*.md|START*.md|INSTALL*.md|CHANGELOG*.md|CONTRIBUTING*.md|LICENSE*.md|SECURITY*.md|CODE_OF_CONDUCT*.md|DESIGN.md|SITE.md) ;;
        *)
          [ "${tf%.md}" = "AGENTS" ] || STRAY_ROOT+=("$tf")
          ;;
      esac
      ;;
  esac
done < <(git -c core.quotePath=false ls-files -z)
if [ "${#STRAY_ROOT[@]}" -gt 0 ]; then
  echo "[verify] Notice (repo-hygiene): unexpected root files: ${STRAY_ROOT[*]} (move docs under docs/ or scratch to artifacts/)." >&2
fi
if [ "${#UNINDEXED_PLANS[@]}" -gt 0 ]; then
  echo "[verify] Notice (repo-hygiene): plans missing from docs/INDEX.md: ${UNINDEXED_PLANS[*]}" >&2
fi

GITLEAKS_OK=false
if [ "$GITLEAKS_EXIT" -eq 0 ] || { [ "$SEAL_REQUIRED" = false ] && [ "$GITLEAKS_EXIT" -eq 127 ]; }; then
  GITLEAKS_OK=true
fi

PASS=false
if [ "$PROFILE_LEVEL" != "invalid" ] && { [ "$SEAL_REQUIRED" = false ] || [ "$MANIFEST_OK" = true ]; } &&
  [ "$TAMPER_JSON" = "[]" ] && [ "$SUPPRESS_JSON" = "[]" ] && [ "$CLEAN" = true ] &&
  [ "$GITLEAKS_OK" = true ] && [ "$COMMENT_EXIT" -eq 0 ] && [ "$LINT_EXIT" -eq 0 ] && [ "$TEST_EXIT" -eq 0 ] &&
  [ "$NOT_RUN_JSON" = "[]" ]; then
  PASS=true
fi

SCHEMA_FILE="$GATE_HOME/verify-report.schema.json"
jq -n \
  --arg schema_version "$(jq -r .properties.schema_version.const "$SCHEMA_FILE")" --arg profile_level "$PROFILE_LEVEL" \
  --arg head_sha "$HEAD_SHA" --arg gate2_sha "$GATE2_NORM" --arg init_sha "$INIT_NORM" \
  --arg diff_base "$DIFF_BASE" --arg timestamp_utc "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --argjson manifest_ok "$MANIFEST_OK" --argjson worktree_clean "$CLEAN" \
  --argjson tamper_files "$TAMPER_JSON" --argjson suppression_hits "$SUPPRESS_JSON" \
  --argjson high_risk_files "$HR_JSON" --argjson audit_required "$AUDIT_REQUIRED" \
  --argjson gitleaks_exit "$GITLEAKS_EXIT" --argjson comment_exit "$COMMENT_EXIT" \
  --argjson lint_exit "$LINT_EXIT" --argjson test_exit "$TEST_EXIT" --argjson tests_not_run "$NOT_RUN_JSON" \
  --argjson overall_pass "$PASS" \
  '{schema_version: $schema_version, profile_level: $profile_level,
    head_sha: $head_sha, gate2_sha: $gate2_sha, init_sha: $init_sha, diff_base: $diff_base,
    timestamp_utc: $timestamp_utc, manifest_ok: $manifest_ok, worktree_clean: $worktree_clean,
    tamper_files: $tamper_files, suppression_hits: $suppression_hits,
    high_risk_files: $high_risk_files, audit_required: $audit_required,
    gitleaks_exit: $gitleaks_exit, comment_exit: $comment_exit,
    lint_exit: $lint_exit, test_exit: $test_exit, tests_not_run: $tests_not_run, overall_pass: $overall_pass}' >"$REPORT"

if [ ! -f "$SCHEMA_FILE" ] || ! validate_report_schema "$SCHEMA_FILE" "$REPORT"; then
  echo "[verify] Schema validation failed against $SCHEMA_FILE" >&2
  exit 2
fi

cat "$REPORT"
if [ "$PASS" = true ]; then exit 0; fi
if [ "$PROFILE_LEVEL" = "invalid" ] || [ "$TAMPER_JSON" != "[]" ] || { [ "$SEAL_REQUIRED" = true ] && [ "$MANIFEST_OK" != true ]; }; then exit 2; fi
exit 1
