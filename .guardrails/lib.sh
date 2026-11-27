#!/usr/bin/env bash
# Shared helpers for commit-gate.sh and verify.sh (sourced, never executed).

SUPPRESS_RE='eslint-disable|noqa|type:[[:space:]]*ignore|mypy:[[:space:]]*ignore-errors|pyright:[[:space:]]*ignore|pylint:[[:space:]]*disable|//[[:space:]]*nolint|/\*[[:space:]]*nolint|//[[:space:]]*lint:ignore|#[[:space:]]*nosec|@ts-ignore|@ts-expect-error|@ts-nocheck|#!?\[allow\(|shellcheck[[:space:]]+disable'
APPROVED_FILE=".guardrails/approved-suppressions.txt"
PROFILE_FILE=".guardrails/profile"
MANIFEST_FILE=".guardrails/manifest.sha256"

validate_high_risk_paths() {
  local raw=$1 item ws
  [ -n "$raw" ] || return 0
  local -a items=()
  IFS=',' read -r -a items <<<"$raw" || true
  for item in "${items[@]}"; do
    ws="${item%%[![:space:]]*}"
    item="${item#"$ws"}"
    ws="${item##*[![:space:]]}"
    item="${item%"$ws"}"
    [ -n "$item" ] || continue
    case "$item" in
      . | ./* | /* | */ | .. | ../* | */.. | */../*) return 1 ;;
    esac
  done
  return 0
}

read_profile() {
  local src
  if [ "${1:-}" = "--staged" ]; then
    git cat-file -e ":$PROFILE_FILE" 2>/dev/null || return 1
    src=$(git show ":$PROFILE_FILE") || return 1
  elif [ -f "$PROFILE_FILE" ]; then
    src=$(cat "$PROFILE_FILE") || return 1
  else
    return 1
  fi
  local line found="" seen_hr=0
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    if [[ "$line" =~ ^[[:space:]]*(#.*)?$ ]]; then
      continue
    elif [[ "$line" =~ ^[[:space:]]*level=(standard|strict)[[:space:]]*$ ]]; then
      [ -z "$found" ] || return 1
      found="${BASH_REMATCH[1]}"
    elif [[ "$line" =~ ^[[:space:]]*high_risk_paths=(.*)$ ]]; then
      [ "$seen_hr" -eq 0 ] || return 1
      validate_high_risk_paths "${BASH_REMATCH[1]}" || return 1
      seen_hr=1
    else
      return 1
    fi
  done <<EOF
$src
EOF
  [ -n "$found" ] || return 1
  printf '%s\n' "$found"
}

read_high_risk_paths() {
  local src
  if [ "${1:-}" = "--staged" ] && git cat-file -e ":$PROFILE_FILE" 2>/dev/null; then
    src=$(git show ":$PROFILE_FILE") || return 0
  elif [ -f "$PROFILE_FILE" ]; then
    src=$(cat "$PROFILE_FILE") || return 0
  else
    return 0
  fi
  local line val=""
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    if [[ "$line" =~ ^[[:space:]]*high_risk_paths=(.*)$ ]]; then
      val=$(printf '%s' "${BASH_REMATCH[1]}" | sed 's/^[[:space:]]*//;s/[[:space:]]*$//')
    fi
  done <<EOF
$src
EOF
  printf '%s\n' "$val"
}

match_high_risk_files() {
  python3 -B -c '
import re, sys

def glob_to_re(pat):
    i, n, out = 0, len(pat), ["^"]
    while i < n:
        if pat[i:i + 3] == "**/":
            out.append("(?:.*/)?"); i += 3
        elif pat[i:i + 2] == "**":
            out.append(".*"); i += 2
        elif pat[i] == "*":
            out.append("[^/]*"); i += 1
        elif pat[i] == "?":
            out.append("[^/]"); i += 1
        else:
            out.append(re.escape(pat[i])); i += 1
    out.append("$")
    return re.compile("".join(out))

pats = [glob_to_re(p.strip()) for p in sys.argv[1].split(",") if p.strip()]
if not pats:
    sys.exit(0)
for raw in sys.stdin:
    path = raw.rstrip("\r\n")
    if path and any(rx.fullmatch(path) for rx in pats):
        print(path)
' "$1"
}

validate_report_schema() {
  python3 -B - "$1" "$2" <<'PYEOF'
import json
import re
import sys

with open(sys.argv[1], encoding="utf-8") as f:
    schema = json.load(f)
with open(sys.argv[2], encoding="utf-8") as f:
    doc = json.load(f)

if not isinstance(doc, dict):
    sys.exit(1)
req = set(schema["required"])
props = schema["properties"]
if set(doc.keys()) != req:
    sys.exit(1)
for key, spec in props.items():
    val = doc[key]
    t = spec["type"]
    if t == "string" and not isinstance(val, str):
        sys.exit(1)
    if t == "boolean" and not isinstance(val, bool):
        sys.exit(1)
    if t == "integer" and (isinstance(val, bool) or not isinstance(val, int)):
        sys.exit(1)
    if t == "array":
        if not isinstance(val, list):
            sys.exit(1)
        if spec["items"]["type"] == "string" and not all(isinstance(x, str) for x in val):
            sys.exit(1)
    if "const" in spec and val != spec["const"]:
        sys.exit(1)
    if "enum" in spec and val not in spec["enum"]:
        sys.exit(1)
    if "pattern" in spec and not re.fullmatch(spec["pattern"], val):
        sys.exit(1)
    if "minimum" in spec and val < spec["minimum"]:
        sys.exit(1)
PYEOF
}

manifest_tracks_file() {
  local escaped="${1//./\\.}"
  [ -f "$MANIFEST_FILE" ] && grep -Eq "^[0-9a-fA-F]{64}[[:space:]]+\*?${escaped}$" "$MANIFEST_FILE"
}

manifest_tracks_profile() {
  manifest_tracks_file ".guardrails/profile"
}

manifest_missing_core() {
  local f
  local -a req=(
    .guardrails/profile
    .guardrails/commit-gate.sh
    .guardrails/verify.sh
    .guardrails/comment-guard.py
    .guardrails/lib.sh
    .guardrails/pre-commit
    .guardrails/verify-report.schema.json
  )
  [ -f .guardrails/gate2-init.sha ] && req+=(.guardrails/gate2-init.sha)
  [ -f .guardrails/lang-rules.sh ] && req+=(.guardrails/lang-rules.sh)
  for f in "${req[@]}"; do
    manifest_tracks_file "$f" || printf '%s\n' "$f"
  done
}

hidden_index_files() {
  git -c core.quotePath=false ls-files -v | sed -n 's/^[a-zS] //p'
}

forbidden_symlinks() {
  local meta path mode
  while IFS=$'\t' read -r meta path; do
    [ -n "$path" ] || continue
    mode="${meta%% *}"
    [ "$mode" = "120000" ] || continue
    if [ "$(code_kind "$path")" != "none" ] || is_infra_path "$path"; then
      printf '%s\n' "$path"
    else
      case "$path" in
        .gitleaks.toml | .golangci.* | eslint.config.* | tsconfig.json | pyproject.toml | ruff.toml | .ruff.toml | mypy.ini | package.json | .github/workflows/*)
          printf '%s\n' "$path"
          ;;
      esac
    fi
  done < <(git -c core.quotePath=false ls-files -s)
}

check_profile_manifest() {
  [ -f "$MANIFEST_FILE" ] || return 0
  local entry
  entry=$(grep -E '^[0-9a-fA-F]{64}[[:space:]]+\*?\.guardrails/profile$' "$MANIFEST_FILE" || true)
  [ -n "$entry" ] || return 2
  command -v shasum >/dev/null 2>&1 || return 1
  printf '%s\n' "$entry" | shasum -a 256 -c >/dev/null 2>&1 || return 1
  return 0
}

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

plain_js_only() {
  local f
  [ -f tsconfig.json ] && return 1
  for f in "$@"; do
    case "$f" in *.ts | *.tsx | *.mts | *.cts) return 1 ;; esac
  done
  return 0
}

check_plain_js() {
  local f rc=0 has_cfg jsx=0
  if command -v node >/dev/null 2>&1; then
    for f in "$@"; do
      case "$f" in *.jsx) jsx=1; continue ;; esac
      node --check "$f" || rc=1
    done
  else
    echo "[guardrails] node not found; skipped the JavaScript syntax check." >&2
  fi
  has_cfg=$(find . -maxdepth 1 -name 'eslint.config.*' -print | head -n 1)
  if [ -n "$has_cfg" ]; then
    run_js eslint eslint --max-warnings=0 "$@" || rc=1
  elif [ "$jsx" -eq 1 ]; then
    echo "[guardrails] Note: .jsx files are not syntax-checked without eslint.config.*; run lang-forge to add one." >&2
  fi
  return "$rc"
}

syntax_only_ok() {
  [ "$1" = standard ] && [ -z "$2" ]
}

check_plain_py() {
  python3 - "$@" <<'PYEOF' || return 1
import sys
bad = 0
for name in sys.argv[1:]:
    try:
        with open(name, 'rb') as handle:
            compile(handle.read(), name, 'exec')
    except (OSError, SyntaxError, ValueError) as err:
        print(f'{name}: {err}', file=sys.stderr)
        bad = 1
sys.exit(bad)
PYEOF
  echo "[guardrails] Note: Python checked for syntax only (no pyproject.toml); run guardrail-forger to add ruff/mypy when the project grows." >&2
}

sh_unguarded() {
  ! { [ -f .guardrails/lang-rules.sh ] && bash .guardrails/lang-rules.sh --covers "${1##*.}"; }
}

check_plain_sh() {
  local f rc=0
  for f in "$@"; do bash -n "$f" || rc=1; done
  if command -v shellcheck >/dev/null 2>&1; then shellcheck -S error "$@" || rc=1; fi
  echo "[guardrails] Note: shell scripts checked for syntax only (no lang-forge rule for sh)." >&2
  return "$rc"
}

is_infra_path() {
  case "$1" in
    .guardrails/*) return 0 ;;
    tests/guardrail-selftest/* | templates/* | skills/make-a-useful-slop/resources/*)
      [ -f skills/make-a-useful-slop/SKILL.md ] && [ -f scripts/install-skill.sh ]
      return ;;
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

# run_py <tool> <args...>: direct binary first, then offline uv cache. Returns 127 when unavailable.
run_py() {
  local tool=$1
  shift
  if command -v "$tool" >/dev/null 2>&1; then
    "$tool" "$@"
  elif command -v uv >/dev/null 2>&1; then
    if uv run --offline --quiet --with "$tool" "$tool" --version >/dev/null 2>&1; then
      uv run --offline --quiet --with "$tool" "$tool" "$@"
    else
      printf "[guardrails] Missing Python tool '%s' (not in PATH or local uv cache). Ask the human to approve: uv tool install %s\n" "$tool" "$tool" >&2
      return 127
    fi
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
