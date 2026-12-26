#!/usr/bin/env bash
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
GATE_HOME=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=/dev/null
. "$GATE_HOME/lib.sh"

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
      echo "Uncommitted work is checked too. Exit 0: passed and committed. 3: passed, not committed yet. 1 or 2: did not pass."
      exit 0
      ;;
    *)
      echo "[verify] Unknown argument: $1" >&2
      exit 2
      ;;
  esac
done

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
  echo "[verify] no commits yet; the checks compare with the first commit." >&2
  exit 1
}

# The result belongs to the files as they are now; committing them unchanged keeps it.
SNAPSHOT="$GATE_HOME/snapshot.py"
CONTENT_BEFORE=$(python3 -I -B "$SNAPSHOT" id) || CONTENT_BEFORE=""
UNCOMMITTED=$(python3 -I -B "$SNAPSHOT" uncommitted) || {
  echo "[verify] could not list the uncommitted files." >&2
  exit 2
}

LEVEL=$(read_level) || LEVEL="invalid"
HR_PATTERNS=""
if [ "$LEVEL" != "invalid" ]; then
  parse_policy || exit 2
  HR_PATTERNS=$POLICY_HR
  if [ -n "$INCLUDE_MANUAL" ]; then
    case "$INCLUDE_MANUAL" in
      gate|ui|prompt|security) ;;
      *) echo "Use the corresponding MAUS procedure for this module." >&2; exit 2 ;;
    esac
    has_module "$INCLUDE_MANUAL" "$POLICY_MANUAL" || { echo "Unknown manual module" >&2; exit 2; }
    for item in $POLICY_MODULES; do
      if [ "${item%%:*}" = "$INCLUDE_MANUAL" ]; then POLICY_AUTO="$POLICY_AUTO $item"; fi
    done
  fi
fi

SEAL_REQUIRED=false
if [ "$LEVEL" = "strict" ] \
  || [ -n "$HR_PATTERNS" ] \
  || [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ -f "$GATE2_INIT_FILE" ] \
  || [ -n "$(git log -n 1 --format=%H -- "$MANIFEST_FILE" "$GATE2_FILE" "$GATE2_INIT_FILE" 2>/dev/null)" ]; then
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
if [ -f "$MANIFEST_FILE" ] && [ -z "$(manifest_missing_core)" ] && manifest_ok; then
  MANIFEST_OK=true
fi

TAMPER=""
if [ "$LEVEL" = "invalid" ]; then
  append_tamper "$POLICY_FILE (invalid: $(policy_problem))"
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
    GATE2_DIFF=$(git -c core.quotePath=false diff --no-renames --name-only "$GATE2_NORM" HEAD -- \
      .maus/ ':(exclude).maus/gate2.sha' ':(exclude).maus/gate2-init.sha' \
      ':(exclude).maus/manifest.sha256' "${RECORD_EXCLUDES[@]}" \
      .gitleaks.toml .gitleaksignore .gitattributes '.golangci.*' 'eslint.config.*' tsconfig.json \
      ':(glob)**/tsconfig.json' ':(glob)**/eslint.config.*' ruff.toml .ruff.toml mypy.ini .github/workflows/)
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

GITLEAKS_HINT="[verify] Secret scan failed (it scans the whole git history and the uncommitted changes). A real secret: remove it, rotate it, and load it from the environment. A false positive, or one already removed but still in an old commit: a human adds the Fingerprint line from the finding above to .gitleaksignore."

# secrets over full history
GL_CONFIG=""
[ -f "$GATE_HOME/../templates/.gitleaks.toml" ] && GL_CONFIG="$GATE_HOME/../templates/.gitleaks.toml"
[ -f templates/.gitleaks.toml ] && GL_CONFIG="templates/.gitleaks.toml"
[ -f .gitleaks.toml ] && GL_CONFIG=".gitleaks.toml"
GITLEAKS_EXIT=0
if [ "$SEAL_REQUIRED" = false ] && ! scan_enabled; then
  GITLEAKS_EXIT=127
elif command -v gitleaks >/dev/null 2>&1; then
  GL_ARGS=(--redact --no-banner)
  [ -z "$GL_CONFIG" ] || GL_ARGS+=("--config=$GL_CONFIG")
  gitleaks git "${GL_ARGS[@]}" . || GITLEAKS_EXIT=$?
  if [ "$GITLEAKS_EXIT" -eq 0 ] && [ -n "$UNCOMMITTED" ]; then
    python3 -I -B "$SNAPSHOT" run gitleaks git --staged "${GL_ARGS[@]}" . || GITLEAKS_EXIT=$?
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

# code files feed the language-agnostic comment check only; MAUS never guesses how a repo runs its tests
ALL_CODE=()
if engineering_enabled; then
  while IFS= read -r -d '' f; do
    [ "$(code_kind "$f")" = none ] && continue
    [ -f "$f" ] || continue
    is_infra_path "$f" && continue
    ALL_CODE+=("$f")
  done < <(git -c core.quotePath=false ls-files -z --cached --others --exclude-standard)
elif [ "$LEVEL" != "invalid" ]; then
  echo "[verify] Note: the 'gate' module is not on; the comment check and the declared-checks requirement are skipped. Add \"gate\" to modules in $POLICY_FILE to enable them." >&2
fi

# the checks themselves are declared: this task's proof in artifacts/brief.json, the repo default in the policy file
CHECKS_JSON="[]"
DONE_WHEN_JSON="[]"
CHECKS_PROBLEM=""
DECLARED_OUT=$(declared_checks) || CHECKS_PROBLEM=$(printf '%s' "$DECLARED_OUT" | jq -r '.problems | join("; ")' 2>/dev/null || echo "cannot read declared checks")
DECLARED=$(printf '%s' "$DECLARED_OUT" | jq -c '.checks' 2>/dev/null || echo "[]")
DONE_WHEN_JSON=$(printf '%s' "$DECLARED_OUT" | jq -c '.done_when' 2>/dev/null || echo "[]")
CHECKS_DECLARED=false
[ "$DECLARED" != "[]" ] && CHECKS_DECLARED=true
CHECKS_FAILED=0
record_check() {
  CHECKS_JSON=$(jq -c --arg source "$1" --arg command "$2" --argjson exit "$3" '. + [{source: $source, command: $command, exit: $exit}]' <<<"$CHECKS_JSON")
  [ "$3" -eq 0 ] || CHECKS_FAILED=1
}
run_check() {
  local source=$1 command=$2 rc=0
  printf '[verify] %s: %s\n' "$source" "$command" >&2
  bash -c "$command" </dev/null >&2 || rc=$?
  if [ "$rc" -eq 0 ]; then
    printf '[verify] passed (exit 0).\n' >&2
  else
    printf '[verify] failed (exit %s).\n' "$rc" >&2
  fi
  record_check "$source" "$command" "$rc"
}
if [ -n "$CHECKS_PROBLEM" ]; then
  echo "[verify] Declared checks unreadable: $CHECKS_PROBLEM" >&2
  CHECKS_FAILED=1
fi
while IFS= read -r item; do
  [ -n "$item" ] || continue
  run_check "$(jq -r .source <<<"$item")" "$(jq -r .command <<<"$item")"
done < <(jq -c '.[]' <<<"$DECLARED")
if [ "$CHECKS_DECLARED" = false ] && engineering_enabled; then
  echo "[verify] No checks declared. Before coding, write the task's Done when and proof commands to artifacts/brief.json ({\"done_when\": [...], \"proof\": [\"<command>\"]}), or ask the human to add repo defaults under \"verify\" in $POLICY_FILE." >&2
fi

module_check() {
  local name=$1 rc=0
  shift
  "$@" || rc=$?
  record_check module "$name" "$rc"
}

if [ -e "$(git rev-parse --git-common-dir)/maus-frozen.json" ]; then
  FROZEN_RC=0
  python3 -I -B "$GATE_HOME/freeze.py" check || FROZEN_RC=$?
  record_check frozen "maus-gate freeze --check" "$FROZEN_RC"
fi

if has_module prompt "$POLICY_AUTO"; then
  if [ -f "$PROMPT_BUDGET_FILE" ]; then
    module_check prompt-check python3 -I -B "$GATE_HOME/prompt-check.py" --config "$PROMPT_BUDGET_FILE"
  else
    echo "[verify] Module 'prompt' is on but $PROMPT_BUDGET_FILE is missing (procedure: prompt-check, section 3)." >&2
    record_check module prompt-check 1
  fi
fi

if has_module ui "$POLICY_AUTO"; then
  UI_RT_STATUS="not_configured"
  UI_RT_EXIT=0
  UI_RT_NOTES=""
  if [ -x "$UI_RUNTIME_FILE" ]; then
    rm -f artifacts/ui-verify.json
    if bash "$UI_RUNTIME_FILE" >&2; then
      UI_RT_STATUS="passed"
    else
      UI_RT_STATUS="failed"
      UI_RT_EXIT=1
    fi
    record_check module ui-runtime "$UI_RT_EXIT"
  elif ! command -v playwright >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1 && ! command -v google-chrome >/dev/null 2>&1 \
    && [ ! -x "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome" ] && [ ! -x "/Applications/Chromium.app/Contents/MacOS/Chromium" ]; then
    UI_RT_STATUS="skipped_missing_browser"
    UI_RT_NOTES="Playwright/Chromium not installed; static UI checks ran only."
    echo "[verify] ui runtime: skipped (Playwright/Chromium missing); static UI checks ran." >&2
  fi
  if [ -f "$GATE_HOME/ui-check.py" ]; then
    if [ -x "$UI_RUNTIME_FILE" ] && [ -f artifacts/ui-verify.json ]; then
      module_check ui-check python3 -I -B "$GATE_HOME/ui-check.py" --json artifacts/ui-verify.json \
        --runtime-status "$UI_RT_STATUS" --runtime-exit "$UI_RT_EXIT" --runtime-notes "$UI_RT_NOTES" --preserve-runtime
    else
      module_check ui-check python3 -I -B "$GATE_HOME/ui-check.py" --json artifacts/ui-verify.json \
        --runtime-status "$UI_RT_STATUS" --runtime-exit "$UI_RT_EXIT" --runtime-notes "$UI_RT_NOTES"
    fi
  else
    echo "[verify] Module 'ui' is on but $GATE_HOME/ui-check.py is missing." >&2
    record_check module ui-check 1
  fi
fi

CLEAN=true
[ -z "$(git status --porcelain -- . ':(exclude)artifacts' "${RECORD_EXCLUDES[@]}")" ] || CLEAN=false

CONTENT_ID=$(python3 -I -B "$SNAPSHOT" id) || CONTENT_ID=""
STEADY=true
if [ "$CLEAN" = false ] && { [ -z "$CONTENT_ID" ] || [ "$CONTENT_ID" != "$CONTENT_BEFORE" ]; }; then
  STEADY=false
  echo "[verify] Files changed while the checks were running, so the results do not count:" >&2
  [ -z "$CONTENT_BEFORE" ] || python3 -I -B "$SNAPSHOT" changed "$CONTENT_BEFORE" | head -n 20 >&2
fi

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
[ -z "$UNCOMMITTED" ] || CHANGED_FILES="$CHANGED_FILES"$'\n'"$UNCOMMITTED"

COMMENT_EXIT=0
COMMENT_BASE=${DIFF_BASE:-$(adoption_base)}
if [ "${#ALL_CODE[@]}" -gt 0 ]; then
  if [ -n "$COMMENT_BASE" ]; then
    python3 "$GATE_HOME/comment-guard.py" --since "$COMMENT_BASE" "${ALL_CODE[@]}" || COMMENT_EXIT=$?
    if [ -n "$UNCOMMITTED" ]; then
      python3 -I -B "$SNAPSHOT" run python3 "$GATE_HOME/comment-guard.py" --staged "${ALL_CODE[@]}" || COMMENT_EXIT=$?
    fi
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
if has_module security:full "$POLICY_AUTO" || [ "$HR_JSON" != "[]" ]; then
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

CHECKS_PASSED=false
if [ "$LEVEL" != "invalid" ] && { [ "$SEAL_REQUIRED" = false ] || [ "$MANIFEST_OK" = true ]; } &&
  [ "$TAMPER_JSON" = "[]" ] && [ "$STEADY" = true ] &&
  [ "$GITLEAKS_OK" = true ] && [ "$COMMENT_EXIT" -eq 0 ] && [ "$CHECKS_FAILED" -eq 0 ] &&
  { [ "$CHECKS_DECLARED" = true ] || ! engineering_enabled; }; then
  CHECKS_PASSED=true
fi
PASS=false
[ "$CHECKS_PASSED" = false ] || PASS=$CLEAN

SCHEMA_FILE="$GATE_HOME/verify-report.schema.json"
jq -n \
  --arg schema_version "$(jq -r .properties.schema_version.const "$SCHEMA_FILE")" --arg profile_level "$LEVEL" \
  --arg head_sha "$HEAD_SHA" --arg gate2_sha "$GATE2_NORM" --arg init_sha "$INIT_NORM" \
  --arg diff_base "$DIFF_BASE" --arg timestamp_utc "$(date -u +%Y-%m-%dT%H:%M:%SZ)" \
  --argjson manifest_ok "$MANIFEST_OK" --argjson worktree_clean "$CLEAN" \
  --argjson tamper_files "$TAMPER_JSON" \
  --argjson high_risk_files "$HR_JSON" --argjson audit_required "$AUDIT_REQUIRED" \
  --argjson gitleaks_exit "$GITLEAKS_EXIT" --argjson comment_exit "$COMMENT_EXIT" \
  --argjson checks_declared "$CHECKS_DECLARED" --argjson checks "$CHECKS_JSON" --argjson done_when "$DONE_WHEN_JSON" \
  --argjson overall_pass "$PASS" --argjson checks_passed "$CHECKS_PASSED" \
  --arg content_id "$CONTENT_ID" --argjson uncommitted "$(to_array "$(head -n 500 <<<"$UNCOMMITTED")")" \
  '{schema_version: $schema_version, profile_level: $profile_level,
    head_sha: $head_sha, gate2_sha: $gate2_sha, init_sha: $init_sha, diff_base: $diff_base,
    timestamp_utc: $timestamp_utc, manifest_ok: $manifest_ok, worktree_clean: $worktree_clean,
    tamper_files: $tamper_files,
    high_risk_files: $high_risk_files, audit_required: $audit_required,
    gitleaks_exit: $gitleaks_exit, comment_exit: $comment_exit,
    checks_declared: $checks_declared, checks: $checks, done_when: $done_when, content_id: $content_id, uncommitted: $uncommitted,
    checks_passed: $checks_passed, overall_pass: $overall_pass}' >"$REPORT"

if [ ! -f "$SCHEMA_FILE" ] || ! validate_report_schema "$SCHEMA_FILE" "$REPORT"; then
  echo "[verify] Schema validation failed against $SCHEMA_FILE" >&2
  exit 2
fi

cat "$REPORT"
if [ "$PASS" = true ]; then exit 0; fi
if [ "$CHECKS_PASSED" = true ]; then
  echo "[verify] Everything passed on the files as they are now. They are not committed yet; committing them unchanged keeps this result$([ "$SEAL_REQUIRED" = false ] || echo ', but a sealed repository needs one more run after the commit')." >&2
  exit 3
fi
if [ "$LEVEL" = "invalid" ] || [ "$TAMPER_JSON" != "[]" ] || { [ "$SEAL_REQUIRED" = true ] && [ "$MANIFEST_OK" != true ]; }; then exit 2; fi
exit 1
