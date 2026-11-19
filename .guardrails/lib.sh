#!/usr/bin/env bash
# Shared helpers for commit-gate.sh and verify.sh (sourced, never executed).

SUPPRESS_RE='eslint-disable|noqa|type:[[:space:]]*ignore|//[[:space:]]*nolint|#[[:space:]]*nosec|@ts-ignore|@ts-expect-error|shellcheck[[:space:]]+disable'
APPROVED_FILE=".guardrails/approved-suppressions.txt"

code_kind() {
  case "$1" in
    eslint.config.*) echo none ;;
    *.ts | *.tsx | *.mts | *.cts | *.js | *.jsx | *.mjs | *.cjs) echo ts ;;
    *.py | *.pyi) echo py ;;
    *.go) echo go ;;
    *.rs | *.swift | *.c | *.cpp | *.cc | *.h | *.hpp | *.java | *.kt | *.rb | *.sh | *.bash | *.sql) echo other ;;
    *) echo none ;;
  esac
}

is_infra_path() {
  case "$1" in
    .guardrails/* | tests/guardrail-selftest/* | templates/* | .allcodeisslop/* | .harness/*) return 0 ;;
  esac
  return 1
}

# approved-suppressions.txt: one "path:fixed-substring" per line, '#' starts a note line.
approved_suppression() {
  [ -f "$APPROVED_FILE" ] || return 1
  local entry needle
  while IFS= read -r entry; do
    case "$entry" in '' | '#'*) continue ;; esac
    needle="${entry#*:}"
    [ -n "$needle" ] || continue
    if [ "${entry%%:*}" = "$1" ]; then
      case "$2" in *"$needle"*) return 0 ;; esac
    fi
  done <"$APPROVED_FILE"
  return 1
}

# usage: suppression_hits <file> <git diff range/flags...>; prints unapproved added lines.
suppression_hits() {
  local f=$1
  shift
  git -c core.quotePath=false diff "$@" -U0 --no-color -- "$f" |
    grep -E '^\+' | grep -vE '^\+\+\+' | grep -E "$SUPPRESS_RE" |
    while IFS= read -r line; do
      approved_suppression "$f" "${line#+}" || printf '%s: %s\n' "$f" "${line#+}"
    done
}

# usage: suppression_hits_file <file>; prints unapproved suppression lines in tracked file.
suppression_hits_file() {
  local f=$1 line_no rest
  while IFS=: read -r line_no rest; do
    [ -n "$line_no" ] || continue
    approved_suppression "$f" "$rest" || printf '%s:%s: %s\n' "$f" "$line_no" "$rest"
  done < <(grep -nE "$SUPPRESS_RE" -- "$f" 2>/dev/null || true)
}

# run_py <tool> <args...>: direct binary first, then uv. Returns 127 when neither exists.
run_py() {
  local tool=$1
  shift
  if command -v "$tool" >/dev/null 2>&1; then
    "$tool" "$@"
  elif command -v uv >/dev/null 2>&1; then
    uv run --quiet --with "$tool" "$tool" "$@"
  else
    printf "[guardrails] Missing Python tool '%s'. Ask the human to approve: uv tool install %s\n" "$tool" "$tool" >&2
    return 127
  fi
}

# run_js <bin> <npm-package> <args...>: local node_modules, then bunx, then npx.
run_js() {
  local bin=$1 pkg=$2
  shift 2
  if [ -x "node_modules/.bin/$bin" ] && command -v bun >/dev/null 2>&1; then
    bun --bun "node_modules/.bin/$bin" "$@"
  elif [ -x "node_modules/.bin/$bin" ] && node -v >/dev/null 2>&1; then
    "node_modules/.bin/$bin" "$@"
  elif command -v bunx >/dev/null 2>&1; then
    bunx -p "$pkg" "$bin" "$@"
  elif command -v npx >/dev/null 2>&1; then
    npx -p "$pkg" "$bin" "$@"
  else
    printf '[guardrails] Missing JS runner (bunx/npx). Ask the human to approve: brew install oven-sh/bun/bun\n' >&2
    return 127
  fi
}

# has_files <glob> <glob>: any non-vendored file matching either name pattern.
has_files() {
  [ -n "$(find . \( -path ./node_modules -o -path ./.git -o -path ./.venv -o -path ./artifacts -o -path ./templates \) -prune -o \
    \( -name "$1" -o -name "$2" \) -print | head -n 1)" ]
}
