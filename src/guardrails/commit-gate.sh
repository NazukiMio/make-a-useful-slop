#!/usr/bin/env bash
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
GATE_HOME=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=/dev/null
. "$GATE_HOME/lib.sh"

doctor() {
  local t p first=1
  printf '{'
  for t in git python3 jq shasum gitleaks; do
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

HIDDEN_INDEX=$(hidden_index_files)
[ -z "$HIDDEN_INDEX" ] || die "Index flags (--assume-unchanged / --skip-worktree) detected on: $(printf '%s' "$HIDDEN_INDEX" | tr '\n' ' '). Clear them before committing."

BAD_SYMLINKS=$(forbidden_symlinks)
[ -z "$BAD_SYMLINKS" ] || die "Symlinks are forbidden for code/guardrail/config files: $(printf '%s' "$BAD_SYMLINKS" | tr '\n' ' '). Replace with regular files."

if [ -n "$(git -c core.quotePath=false diff --name-only -- "$MANIFEST_FILE" "$POLICY_FILE" "$GATE_VERSION_FILE" 2>/dev/null)" ]; then
  die "Partially staged $MANIFEST_FILE, $POLICY_FILE, or $GATE_VERSION_FILE. Stage all edits before committing."
fi

if [ -n "$(git -c core.quotePath=false diff --cached --diff-filter=D --name-only -- "$MANIFEST_FILE" 2>/dev/null)" ]; then
  die "$MANIFEST_FILE deletion blocked. To re-seal instead: Review with maus-gate reseal --dry-run, then run maus-gate reseal (the human runs it in their own terminal)."
fi

parse_policy --staged || die "Invalid $POLICY_FILE: $POLICY_ERROR Invoke skill 'make-a-useful-slop' (procedure: bootstrap)."
LEVEL=$POLICY_LEVEL
HR_PATHS=$POLICY_HR
check_gate_version --staged || exit 1
if [ -f "$MANIFEST_FILE" ]; then
  need shasum "install shasum"
  check_policy_manifest
  rc=$?
  if [ "$rc" -eq 2 ]; then
    die "$MANIFEST_FILE exists but does not track $POLICY_FILE. Re-seal: Review with maus-gate reseal --dry-run, then run maus-gate reseal (the human runs it in their own terminal)."
  elif [ "$rc" -ne 0 ]; then
    die "$POLICY_FILE checksum mismatch against $MANIFEST_FILE (downgrade/tamper blocked). If the policy change is intended: Review with maus-gate reseal --dry-run, then run maus-gate reseal (the human runs it in their own terminal)."
  fi
  MISSING_CORE=$(manifest_missing_core)
  if [ -n "$MISSING_CORE" ]; then
    die "$MANIFEST_FILE is incomplete (missing: $(printf '%s' "$MISSING_CORE" | tr '\n' ' ')). Re-seal: Review with maus-gate reseal --dry-run, then run maus-gate reseal (the human runs it in their own terminal)."
  fi
  manifest_ok ||
    die "$MANIFEST_FILE checksum mismatch (guardrail tamper blocked: $(printf '%s' "$MANIFEST_BAD" | tr '\n' ' ')). If the change is intended: Review with maus-gate reseal --dry-run, then run maus-gate reseal (the human runs it in their own terminal)."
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
if scan_enabled || [ -n "$HR_PATHS" ] || [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ "$LEVEL" = strict ]; then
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
  elif [ "$LEVEL" = "strict" ] || [ -n "$HR_PATHS" ] || [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ]; then
    have_tool gitleaks "brew install gitleaks"
  else
    echo "[commit-gate] Note: gitleaks not installed; skipping secret scan in lightweight standard mode (install: brew install gitleaks)." >&2
  fi
else
  echo "[commit-gate] Note: the 'security' module is off; this commit was not scanned for keys." >&2
fi

# Step 1b: a new .env file needs a human; example files pass, files already in git only get a note
while IFS= read -r -d '' f; do
  is_env_file "$f" || continue
  if git cat-file -e "HEAD:$f" 2>/dev/null; then
    echo "[commit-gate] Note: $f is tracked by git; make sure it holds no real secret." >&2
  elif ! granted secret; then
    block "$f is a new env file and would stay in git history. Unstage it and add it to .gitignore. If it holds no secret, the human runs 'maus-gate grant secret' in their own terminal, then commit again."
  fi
done < <(git -c core.quotePath=false diff --cached --no-renames --name-only --diff-filter=ACM -z)

# Step 2b: length limits and wording rules for text written for AI (module prompt)
if has_module prompt "$POLICY_AUTO"; then
  if git cat-file -e ":$PROMPT_BUDGET_FILE" 2>/dev/null; then
    python3 -I -B "$GATE_HOME/prompt-check.py" --config "$PROMPT_BUDGET_FILE" --staged || block
  elif { [ -f "$PROMPT_BUDGET_FILE" ] && [ ! -L "$PROMPT_BUDGET_FILE" ]; } && { is_local_only_file "$PROMPT_BUDGET_FILE"; }; then
    python3 -I -B "$GATE_HOME/prompt-check.py" --config "$PROMPT_BUDGET_FILE" --staged || block
  else
    block "Module 'prompt' is on but $PROMPT_BUDGET_FILE is missing. Invoke skill 'make-a-useful-slop' (procedure: prompt-check, section 3)."
  fi
fi

# Step 2c: static UI style & accessibility guardrails (module ui)
if has_module ui "$POLICY_AUTO"; then
  if [ -f "$GATE_HOME/ui-check.py" ]; then
    python3 -I -B "$GATE_HOME/ui-check.py" --staged || block
  else
    block "Module 'ui' is on but $GATE_HOME/ui-check.py is missing."
  fi
fi

# Step 2d: verifier files frozen for an unattended run must not change.
if [ -e "$(git rev-parse --git-common-dir)/maus-frozen.json" ]; then
  python3 -I -B "$GATE_HOME/freeze.py" check || block
fi

# Step 3: comment guard on staged code files. Tests and linters run in maus-gate verify, from the declared checks.
if engineering_enabled; then
  ALL_CODE=()
  while IFS= read -r -d '' f; do
    [ "$(code_kind "$f")" = none ] || ALL_CODE+=("$f")
  done < <(git -c core.quotePath=false diff --cached --name-only --diff-filter=ACMR -z)
  if [ "${#ALL_CODE[@]}" -gt 0 ]; then
    python3 "$GATE_HOME/comment-guard.py" --staged "${ALL_CODE[@]}" || block
  fi
else
  echo "[guardrails] Note: the 'gate' module is not on; engineering checks are skipped." >&2
fi

finish
