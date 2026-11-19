#!/usr/bin/env bash
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT" || exit 1
# shellcheck source=/dev/null
. "$ROOT/.guardrails/lib.sh"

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

# Step 1: secret scan
need gitleaks "brew install gitleaks"
GL_CONFIG=""
if [ -f .gitleaks.toml ]; then
  GL_CONFIG=".gitleaks.toml"
elif [ -f templates/.gitleaks.toml ]; then
  GL_CONFIG="templates/.gitleaks.toml"
fi
if [ -n "$GL_CONFIG" ]; then
  gitleaks git --staged --redact --no-banner --config="$GL_CONFIG" . || die "Secret scan failed. Remove the secret and load it from the environment."
else
  gitleaks git --staged --redact --no-banner . || die "Secret scan failed. Remove the secret and load it from the environment."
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
  exit 0
fi

for f in "${ALL_CODE[@]}"; do
  if [ -n "$(git -c core.quotePath=false diff --name-only -- "$f")" ]; then
    printf '[commit-gate] WARNING: %s has unstaged working-tree modifications; linters inspect the working tree.\n' "$f" >&2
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
  die "Inline suppression added. Fix the underlying finding; if a suppression is unavoidable, a human lists it in .guardrails/approved-suppressions.txt."
fi

# Step 4: comment guard
command -v python3 >/dev/null 2>&1 || die "Missing python3."
python3 .guardrails/comment-guard.py "${ALL_CODE[@]}" || exit 1

# Step 5: per-language gates
if [ "${#GO_FILES[@]}" -gt 0 ]; then
  [ -f go.mod ] || die "Go files staged but no go.mod. Run .allcodeisslop/skills/guardrail-forger/SKILL.md (Mode A) first."
  has_cfg=$(find . -maxdepth 1 -name '.golangci.*' -print | head -n 1)
  [ -n "$has_cfg" ] || die "No .golangci config. Run .allcodeisslop/skills/guardrail-forger/SKILL.md (Mode A)."
  need golangci-lint "brew install golangci-lint"
  need go "brew install go"
  if git rev-parse --verify -q HEAD >/dev/null; then
    golangci-lint run --new-from-rev=HEAD ./... || exit 1
  else
    golangci-lint run ./... || exit 1
  fi
  go test -short ./... || exit 1
fi

if [ "${#PY_FILES[@]}" -gt 0 ]; then
  [ -f pyproject.toml ] || die "Python files staged but no pyproject.toml. Run .allcodeisslop/skills/guardrail-forger/SKILL.md (Mode A)."
  run_py ruff check "${PY_FILES[@]}" || exit 1
  run_py mypy --strict "${PY_FILES[@]}" || exit 1
  if [ -d tests ] || has_files 'test_*.py' '*_test.py'; then
    run_py pytest -q
    rc=$?
    [ "$rc" -eq 0 ] || [ "$rc" -eq 5 ] || exit 1
  fi
fi

if [ "${#TS_FILES[@]}" -gt 0 ]; then
  [ -f tsconfig.json ] || die "TS files staged but no tsconfig.json. Run .allcodeisslop/skills/guardrail-forger/SKILL.md (Mode A)."
  has_cfg=$(find . -maxdepth 1 -name 'eslint.config.*' -print | head -n 1)
  [ -n "$has_cfg" ] || die "No eslint.config.*. Run .allcodeisslop/skills/guardrail-forger/SKILL.md (Mode A)."
  run_js tsc typescript --noEmit || exit 1
  run_js eslint eslint --max-warnings=0 "${TS_FILES[@]}" || exit 1
  if has_files '*.test.*' '*.spec.*'; then
    need bun "brew install oven-sh/bun/bun"
    bun test || exit 1
  fi
fi

if [ "${#OTHER_CODE[@]}" -gt 0 ]; then
  PROMPT="Unguarded language staged (${OTHER_CODE[*]}). Invoke .allcodeisslop/skills/lang-guardrail-forge/SKILL.md first."
  [ -f .guardrails/lang-rules.sh ] || die "$PROMPT"
  for f in "${OTHER_CODE[@]}"; do
    bash .guardrails/lang-rules.sh --covers "${f##*.}" || die "$PROMPT"
  done
  bash .guardrails/lang-rules.sh "${OTHER_CODE[@]}" || exit 1
fi

exit 0
