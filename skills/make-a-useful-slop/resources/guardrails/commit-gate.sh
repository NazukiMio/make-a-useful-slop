#!/usr/bin/env bash
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
GATE_HOME=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=/dev/null
. "$GATE_HOME/lib.sh"
resolve_config_dir --staged
use_staged_linter_exceptions

doctor() {
  local t p first=1
  printf '{'
  for t in git python3 jq shasum gitleaks go golangci-lint ruff mypy pytest uv bun bunx npx shellcheck; do
    p=$(command -v "$t") || p=""
    [ "$first" -eq 1 ] || printf ','
    first=0
    if [ -n "$p" ]; then printf '"%s":"%s"' "$t" "$p"; else printf '"%s":null' "$t"; fi
  done
  printf '}\n'
}

die() {
  printf '[commit-gate] %s\n' "$*" >&2
  exit 1
}

need() {
  command -v "$1" >/dev/null 2>&1 || die "Missing tool '$1'. Ask the human to approve: $2"
}

if [ "${1:-}" = "--doctor" ]; then
  doctor
  exit 0
fi

emit_legacy_migration_notice

HIDDEN_INDEX=$(hidden_index_files)
[ -z "$HIDDEN_INDEX" ] || die "Index flags (--assume-unchanged / --skip-worktree) detected on: $(printf '%s' "$HIDDEN_INDEX" | tr '\n' ' '). Clear them before committing."

BAD_SYMLINKS=$(forbidden_symlinks)
[ -z "$BAD_SYMLINKS" ] || die "Symlinks are forbidden for code/guardrail/config files: $(printf '%s' "$BAD_SYMLINKS" | tr '\n' ' '). Replace with regular files."

if [ -n "$(git -c core.quotePath=false diff --name-only -- "$PROFILE_FILE" "$MANIFEST_FILE" "$LINTER_EXCEPTIONS_FILE" "$GATE_VERSION_FILE" 2>/dev/null)" ]; then
  die "Partially staged $PROFILE_FILE, $MANIFEST_FILE, $LINTER_EXCEPTIONS_FILE, or $GATE_VERSION_FILE. Stage all edits before committing."
fi

if [ -n "$(git -c core.quotePath=false diff --cached --diff-filter=D --name-only -- "$MANIFEST_FILE" 2>/dev/null)" ]; then
  die "$MANIFEST_FILE deletion blocked. To re-seal instead: Review with maus-gate reseal --dry-run, then run maus-gate reseal (a human approves it once)."
fi

PROFILE_LEVEL=$(read_profile --staged) || die "Invalid $PROFILE_FILE: $(profile_problem --staged). Expected preset=medium|heavy|custom, optional modules=..., optional high_risk_paths=... Invoke skill 'make-a-useful-slop' (procedure: bootstrap)."
parse_profile --staged || die "$PROFILE_ERROR"
HR_PATHS=$PROFILE_HR
check_gate_version --staged || exit 1
if [ -f "$MANIFEST_FILE" ]; then
  need shasum "install shasum"
  check_profile_manifest
  rc=$?
  if [ "$rc" -eq 2 ]; then
    die "$MANIFEST_FILE exists but does not track $PROFILE_FILE. Re-seal: Review with maus-gate reseal --dry-run, then run maus-gate reseal (a human approves it once)."
  elif [ "$rc" -ne 0 ]; then
    die "$PROFILE_FILE checksum mismatch against $MANIFEST_FILE (downgrade/tamper blocked). If the profile change is intended: Review with maus-gate reseal --dry-run, then run maus-gate reseal (a human approves it once)."
  fi
  MISSING_CORE=$(manifest_missing_core "$(read_modules --staged)")
  if [ -n "$MISSING_CORE" ]; then
    die "$MANIFEST_FILE is incomplete (missing: $(printf '%s' "$MISSING_CORE" | tr '\n' ' ')). Re-seal: Review with maus-gate reseal --dry-run, then run maus-gate reseal (a human approves it once)."
  fi
  manifest_ok ||
    die "$MANIFEST_FILE checksum mismatch (guardrail tamper blocked: $(printf '%s' "$MANIFEST_BAD" | tr '\n' ' ')). If the change is intended: Review with maus-gate reseal --dry-run, then run maus-gate reseal (a human approves it once)."
fi

if engineering_enabled; then
  validate_linter_exceptions || die "Invalid $LINTER_EXCEPTIONS_FILE. Fix or remove it before committing."
fi

# From here on every check runs, so one commit attempt lists all blockers; the verdict comes at the end.
BLOCKERS=0
block() {
  [ "$#" -eq 0 ] || printf '[commit-gate] %s\n' "$*" >&2
  BLOCKERS=$((BLOCKERS + 1))
}
finish() {
  if [ "$BLOCKERS" -gt 0 ]; then
    printf '[commit-gate] Commit blocked: %s check(s) failed. All of them are listed above; fix them together, then commit again.\n' "$BLOCKERS" >&2
    exit 1
  fi
  exit 0
}
have_tool() {
  command -v "$1" >/dev/null 2>&1 && return 0
  block "Missing tool '$1'. Ask the human to approve: $2"
  return 1
}
command -v python3 >/dev/null 2>&1 || die "Missing python3."

# Step 1: secret scan (mandatory in strict/high-risk/sealed; opportunistic in lightweight standard)
GL_HINT="Secret scan failed. A real secret: remove it and load it from the environment. A false positive: a human adds the Fingerprint line from the finding above to .gitleaksignore."
if scan_enabled || [ -n "$HR_PATHS" ] || [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ "$PROFILE_LEVEL" = strict ]; then
  if command -v gitleaks >/dev/null 2>&1; then
    GL_CONFIG=""
    if [ -f .gitleaks.toml ]; then
      GL_CONFIG=".gitleaks.toml"
    elif [ -f templates/.gitleaks.toml ]; then
      GL_CONFIG="templates/.gitleaks.toml"
    elif [ -f "$GATE_HOME/../templates/.gitleaks.toml" ]; then
      GL_CONFIG="$GATE_HOME/../templates/.gitleaks.toml"
    fi
    if [ -n "$GL_CONFIG" ]; then
      gitleaks git --staged --redact --no-banner --config="$GL_CONFIG" . || block "$GL_HINT"
    else
      gitleaks git --staged --redact --no-banner . || block "$GL_HINT"
    fi
  elif [ "$PROFILE_LEVEL" = "strict" ] || [ -n "$HR_PATHS" ] || [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ]; then
    have_tool gitleaks "brew install gitleaks"
  else
    echo "[commit-gate] Note: gitleaks not installed; skipping secret scan in lightweight standard mode (install: brew install gitleaks)." >&2
  fi
fi

# Step 2b: length limits and wording rules for text written for AI (module prompt)
if has_module prompt "$PROFILE_AUTO"; then
  if git cat-file -e ":$PROMPT_BUDGET_FILE" 2>/dev/null; then
    python3 -I -B "$GATE_HOME/prompt-check.py" --config "$PROMPT_BUDGET_FILE" --staged || block
  elif { [ -f "$PROMPT_BUDGET_FILE" ] && [ ! -L "$PROMPT_BUDGET_FILE" ]; } && { is_local_only_file "$PROMPT_BUDGET_FILE" || [ "$LEGACY_CONFIG" -eq 1 ]; }; then
    python3 -I -B "$GATE_HOME/prompt-check.py" --config "$PROMPT_BUDGET_FILE" --staged || block
  else
    block "Module 'prompt' is on but $PROMPT_BUDGET_FILE is missing. Invoke skill 'make-a-useful-slop' (procedure: prompt-check, section 1)."
  fi
fi

# Step 2c: static UI style & accessibility guardrails (module ui)
if has_module ui "$PROFILE_AUTO"; then
  if [ -f "$GATE_HOME/ui-check.py" ]; then
    python3 -I -B "$GATE_HOME/ui-check.py" --staged || block
  else
    block "Module 'ui' is on but $GATE_HOME/ui-check.py is missing."
  fi
fi

if ! engineering_enabled; then
  if [ "$PROFILE_PRESET" = custom ]; then
    echo "[guardrails] Note: preset=custom has no automatic 'gate' module; engineering checks are skipped." >&2
  fi
  finish
fi

# Step 3: partition staged files
TS_FILES=()
PY_FILES=()
GO_FILES=()
OTHER_CODE=()
INFRA_CODE=()
while IFS= read -r -d '' f; do
  kind=$(code_kind "$f")
  [ "$kind" = none ] && continue
  if is_infra_path "$f"; then
    INFRA_CODE+=("$f")
    continue
  fi
  case "$kind" in
    ts) TS_FILES+=("$f") ;;
    py) PY_FILES+=("$f") ;;
    go) GO_FILES+=("$f") ;;
    other) OTHER_CODE+=("$f") ;;
  esac
done < <(git -c core.quotePath=false diff --cached --name-only --diff-filter=ACMR -z)

ALL_CODE=("${TS_FILES[@]}" "${PY_FILES[@]}" "${GO_FILES[@]}" "${OTHER_CODE[@]}" "${INFRA_CODE[@]}")
if [ "${#ALL_CODE[@]}" -eq 0 ]; then
  finish
fi

for f in "${ALL_CODE[@]}"; do
  if [ -n "$(git -c core.quotePath=false diff --name-only -- "$f")" ]; then
    die "Partially staged file '$f' has unstaged working-tree edits (linters inspect working tree). Stage all edits or stash them before committing."
  fi
done

# Step 2: inline suppression ban on staged added lines
HITS=""
for f in "${TS_FILES[@]}" "${PY_FILES[@]}" "${GO_FILES[@]}" "${OTHER_CODE[@]}"; do
  out=$(suppression_hits "$f" --cached)
  [ -z "$out" ] || HITS="$HITS$out"$'\n'
done
if [ -n "$HITS" ]; then
  printf '%s\n' "$HITS" >&2
  block "Inline suppression added. Fix the underlying finding; if a suppression is unavoidable, a human lists it in $APPROVED_FILE."
fi

# Step 4: comment guard
python3 "$GATE_HOME/comment-guard.py" --staged "${ALL_CODE[@]}" || block

# Step 5: per-language gates
if [ "${#GO_FILES[@]}" -gt 0 ]; then
  if [ ! -f go.mod ]; then
    block "Go files staged but no go.mod. Invoke skill 'make-a-useful-slop' (procedure: guardrail-forger, section 1) first."
  elif have_tool go "brew install go"; then
    if linter_exception_active golangci-lint; then
      go vet ./... || block
    else
      has_cfg=$(find . -maxdepth 1 -name '.golangci.*' -print | head -n 1)
      if [ -z "$has_cfg" ]; then
        block "No .golangci config. Invoke skill 'make-a-useful-slop' (procedure: guardrail-forger, section 1)."
      elif have_tool golangci-lint "brew install golangci-lint"; then
        if git rev-parse --verify -q HEAD >/dev/null; then
          golangci-lint run --new-from-rev=HEAD ./... || { linter_fail_hint golangci-lint; block; }
        else
          golangci-lint run ./... || { linter_fail_hint golangci-lint; block; }
        fi
      fi
    fi
    go test -short ./... || block
  fi
fi

if [ "${#PY_FILES[@]}" -gt 0 ] && [ ! -f pyproject.toml ] && syntax_only_ok "$PROFILE_LEVEL" "$HR_PATHS"; then
  check_plain_py "${PY_FILES[@]}" || block
elif [ "${#PY_FILES[@]}" -gt 0 ]; then
  if [ ! -f pyproject.toml ]; then
    block "Python files staged but no pyproject.toml. Invoke skill 'make-a-useful-slop' (procedure: guardrail-forger, section 1)."
  else
    py_fallback=0
    if linter_exception_active ruff; then
      py_fallback=1
    else
      run_py ruff check "${PY_FILES[@]}" || { linter_fail_hint ruff; block; }
    fi
    if linter_exception_active mypy; then
      py_fallback=1
    else
      run_py mypy --strict "${PY_FILES[@]}" || { linter_fail_hint mypy; block; }
    fi
    if [ "$py_fallback" -eq 1 ]; then
      check_plain_py --quiet "${PY_FILES[@]}" || block
    fi
    if has_py_tests; then
      run_py pytest -q
      rc=$?
      [ "$rc" -eq 0 ] || [ "$rc" -eq 5 ] || block
    fi
  fi
fi

if [ "${#TS_FILES[@]}" -gt 0 ] && plain_js_only "${TS_FILES[@]}"; then
  check_plain_js "${TS_FILES[@]}" || block
elif [ "${#TS_FILES[@]}" -gt 0 ]; then
  ts_project_checks commit-gate "$PROFILE_LEVEL" "$HR_PATHS" "${TS_FILES[@]}"
  [ "$TS_LINT_RC" -eq 0 ] || block
  [ "$TS_TEST_RC" -eq 0 ] || block
fi

PLAIN_SH=()
GUARDED=()
for f in ${OTHER_CODE[@]+"${OTHER_CODE[@]}"}; do
  case "$f" in
    *.sh | *.bash)
      if syntax_only_ok "$PROFILE_LEVEL" "$HR_PATHS" && sh_unguarded "$f"; then
        PLAIN_SH+=("$f")
        continue
      fi
      ;;
  esac
  GUARDED+=("$f")
done
if [ "${#PLAIN_SH[@]}" -gt 0 ]; then
  check_plain_sh "${PLAIN_SH[@]}" || block
fi
OTHER_CODE=(${GUARDED[@]+"${GUARDED[@]}"})

if [ "${#OTHER_CODE[@]}" -gt 0 ]; then
  PROMPT="Unguarded language staged (${OTHER_CODE[*]}). Invoke skill 'make-a-useful-slop' (procedure: lang-forge) first."
  covered=1
  if [ -f "$LANG_RULES_FILE" ]; then
    for f in "${OTHER_CODE[@]}"; do
      bash "$LANG_RULES_FILE" --covers "${f##*.}" || covered=0
    done
  else
    covered=0
  fi
  if [ "$covered" -eq 1 ]; then
    bash "$LANG_RULES_FILE" "${OTHER_CODE[@]}" || block
  else
    block "$PROMPT"
  fi
fi

finish
