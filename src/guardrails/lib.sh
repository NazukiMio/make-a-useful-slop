#!/usr/bin/env bash
# Shared helpers for commit-gate.sh, verify.sh, reseal.sh, and uninstall.sh (sourced, never executed).

GATE_HOME=${GATE_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
GATE_VERSION=$(tr -d '[:space:]' <"$GATE_HOME/VERSION" 2>/dev/null || echo unknown)
SUPPRESS_RE='eslint-disable|noqa|type:[[:space:]]*ignore|mypy:[[:space:]]*ignore-errors|pyright:[[:space:]]*ignore|pylint:[[:space:]]*disable|//[[:space:]]*nolint|/\*[[:space:]]*nolint|//[[:space:]]*lint:ignore|#[[:space:]]*nosec|@ts-ignore|@ts-expect-error|@ts-nocheck|#!?\[allow\(|shellcheck[[:space:]]+disable'
CONFIG_DIR=".maus"
LEGACY_CONFIG=0
APPROVED_FILE=".maus/approved-suppressions.txt"
PROFILE_FILE=".maus/profile"
MANIFEST_FILE=".maus/manifest.sha256"
LINTER_EXCEPTIONS_FILE=".maus/linter-exceptions"
GATE_VERSION_FILE=".maus/gate-version"
PROMPT_BUDGET_FILE=".maus/prompt-budget"
LANG_RULES_FILE=".maus/lang-rules.sh"
UI_RUNTIME_FILE=".maus/ui-runtime.sh"
GATE2_FILE=".maus/gate2.sha"
GATE2_INIT_FILE=".maus/gate2-init.sha"
LINTER_EXC_STAGED=0
PROFILE_LOCAL_ONLY=0
_LEGACY_NOTICED=0

set_config_dir_vars() {
  CONFIG_DIR=$1
  LEGACY_CONFIG=$2
  APPROVED_FILE="$CONFIG_DIR/approved-suppressions.txt"
  PROFILE_FILE="$CONFIG_DIR/profile"
  MANIFEST_FILE="$CONFIG_DIR/manifest.sha256"
  LINTER_EXCEPTIONS_FILE="$CONFIG_DIR/linter-exceptions"
  GATE_VERSION_FILE="$CONFIG_DIR/gate-version"
  PROMPT_BUDGET_FILE="$CONFIG_DIR/prompt-budget"
  LANG_RULES_FILE="$CONFIG_DIR/lang-rules.sh"
  UI_RUNTIME_FILE="$CONFIG_DIR/ui-runtime.sh"
  GATE2_FILE="$CONFIG_DIR/gate2.sha"
  GATE2_INIT_FILE="$CONFIG_DIR/gate2-init.sha"
}

resolve_config_dir() {
  local staged=0
  [ "${1:-}" = "--staged" ] && staged=1
  if [ "$staged" -eq 1 ]; then
    if git cat-file -e ":.maus/profile" 2>/dev/null || [ -f ".maus/profile" ] || [ -L ".maus/profile" ] || [ -f ".maus/manifest.sha256" ]; then
      set_config_dir_vars ".maus" 0
      return 0
    fi
    if git cat-file -e ":.guardrails/profile" 2>/dev/null || [ -f ".guardrails/profile" ] || [ -L ".guardrails/profile" ] || [ -f ".guardrails/manifest.sha256" ] || [ -d ".guardrails" ]; then
      set_config_dir_vars ".guardrails" 1
      return 0
    fi
  else
    if [ -f ".maus/profile" ] || [ -L ".maus/profile" ] || [ -f ".maus/manifest.sha256" ] || [ -f ".maus/gate2.sha" ]; then
      set_config_dir_vars ".maus" 0
      return 0
    fi
    if [ -f ".guardrails/profile" ] || [ -L ".guardrails/profile" ] || [ -f ".guardrails/manifest.sha256" ] || [ -d ".guardrails" ]; then
      set_config_dir_vars ".guardrails" 1
      return 0
    fi
  fi
  set_config_dir_vars ".maus" 0
}

emit_legacy_migration_notice() {
  if [ "${LEGACY_CONFIG:-0}" -eq 1 ] && [ "${_LEGACY_NOTICED:-0}" -eq 0 ]; then
    _LEGACY_NOTICED=1
    echo "[maus] Legacy .guardrails/ layout detected. Run 'maus-gate migrate --dry-run' then 'maus-gate migrate' to move config to .maus/ and remove vendored gate scripts." >&2
  fi
}

is_local_only_file() {
  local f=$1
  [ -f "$f" ] && [ ! -L "$f" ] || return 1
  git cat-file -e ":$f" 2>/dev/null && return 1
  git cat-file -e "HEAD:$f" 2>/dev/null && return 1
  git check-ignore -q -- "$f" 2>/dev/null
}

version_ge() {
  python3 -I -B - "$1" "$2" <<'PYEOF'
import re, sys

def parse(raw):
    m = re.fullmatch(r'v?([0-9]+(?:\.[0-9]+)*)(?:-([0-9A-Za-z.-]+))?', raw.strip())
    if not m:
        return None
    nums = tuple(int(x) for x in m.group(1).split('.'))
    pre_raw = m.group(2)
    if not pre_raw:
        return nums, (1,)
    pre = tuple((0, int(p)) if p.isdigit() else (1, p) for p in pre_raw.split('.'))
    return nums, (0, pre)

a = parse(sys.argv[1])
b = parse(sys.argv[2])
if a is None or b is None:
    sys.exit(0 if sys.argv[1].strip() == sys.argv[2].strip() else 1)
n = max(len(a[0]), len(b[0]))
na = a[0] + (0,) * (n - len(a[0]))
nb = b[0] + (0,) * (n - len(b[0]))
if na != nb:
    sys.exit(0 if na > nb else 1)
sys.exit(0 if a[1] >= b[1] else 1)
PYEOF
}

check_gate_version() {
  local req=""
  if [ "${1:-}" = "--staged" ]; then
    if git cat-file -e ":$GATE_VERSION_FILE" 2>/dev/null; then
      req=$(git show ":$GATE_VERSION_FILE" | tr -d '[:space:]')
    elif [ -f "$GATE_VERSION_FILE" ] && [ ! -L "$GATE_VERSION_FILE" ]; then
      req=$(tr -d '[:space:]' <"$GATE_VERSION_FILE")
    fi
  elif [ -f "$GATE_VERSION_FILE" ] && [ ! -L "$GATE_VERSION_FILE" ]; then
    req=$(tr -d '[:space:]' <"$GATE_VERSION_FILE")
  fi
  [ -n "$req" ] || return 0
  if ! version_ge "$GATE_VERSION" "$req"; then
    printf '[guardrails] Installed MAUS gate version (%s) is older than %s requires (%s). Upgrade the MAUS plugin/gate first.\n' \
      "$GATE_VERSION" "$GATE_VERSION_FILE" "$req" >&2
    return 1
  fi
  return 0
}

resolve_config_dir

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

MODULES_KNOWN="gate delivery review structure prompt ui critique:brief critique:full security:light security:full"

preset_modules() {
  case "$1" in
    medium) echo "delivery critique:brief review security:light" ;;
    heavy) echo "delivery critique:full review structure security:full" ;;
  esac
}

trim() {
  local s=$1 ws
  ws="${s%%[![:space:]]*}"
  s="${s#"$ws"}"
  ws="${s##*[![:space:]]}"
  printf '%s' "${s%"$ws"}"
}

normalize_modules() {
  local raw=$1 item id ids=" " out=""
  local -a items=()
  IFS=',' read -r -a items <<<"$raw" || true
  for item in ${items[@]+"${items[@]}"}; do
    item=$(trim "$item")
    [ -n "$item" ] || continue
    case "$item" in *[[:space:]]*) PROFILE_ERROR="modules must be separated by commas, not spaces ('$item')"; return 1 ;; esac
    case " $MODULES_KNOWN " in
      *" $item "*) ;;
      *) PROFILE_ERROR="unknown module '$item' (known: ${MODULES_KNOWN// /, })"; return 1 ;;
    esac
    id=${item%%:*}
    case "$ids" in *" $id "*) PROFILE_ERROR="module '$id' is listed twice"; return 1 ;; esac
    ids="$ids$id "
    out="$out $item"
  done
  case "$out " in *" security:full "*)
    case "$ids" in *" review "*) ;; *) PROFILE_ERROR="module 'security:full' needs 'review' (the reviewer runs it)"; return 1 ;; esac ;;
  esac
  NORMALIZED_MODULES="${out# }"
}

parse_profile() {
  local src staged=0 manual_raw="" seen_manual=0 item id
  local -a manual_ids=()
  PROFILE_AUTO="" PROFILE_MANUAL=""
  PROFILE_ERROR="" PROFILE_PRESET="" PROFILE_MODULES="" PROFILE_HR="" PROFILE_LOCAL_ONLY=0
  if [ "${1:-}" = "--staged" ]; then
    staged=1
    resolve_config_dir --staged
    if git cat-file -e ":$PROFILE_FILE" 2>/dev/null; then
      src=$(git show ":$PROFILE_FILE") || { PROFILE_ERROR="cannot read the staged profile"; return 1; }
    elif is_local_only_file "$PROFILE_FILE"; then
      if [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ -f "$GATE2_INIT_FILE" ]; then
        PROFILE_ERROR="local-only $PROFILE_FILE is not allowed in a sealed repo"
        return 1
      fi
      PROFILE_LOCAL_ONLY=1
      src=$(cat "$PROFILE_FILE") || { PROFILE_ERROR="cannot read local-only $PROFILE_FILE"; return 1; }
    else
      PROFILE_ERROR="no staged $PROFILE_FILE"
      return 1
    fi
  elif [ -f "$PROFILE_FILE" ] && [ ! -L "$PROFILE_FILE" ]; then
    if is_local_only_file "$PROFILE_FILE"; then
      if [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ -f "$GATE2_INIT_FILE" ]; then
        PROFILE_ERROR="local-only $PROFILE_FILE is not allowed in a sealed repo"
        return 1
      fi
      PROFILE_LOCAL_ONLY=1
    fi
    src=$(cat "$PROFILE_FILE") || { PROFILE_ERROR="cannot read $PROFILE_FILE"; return 1; }
  else
    PROFILE_ERROR="$PROFILE_FILE is missing"
    return 1
  fi
  local line seen_hr=0 seen_mod=0 mods=""
  while IFS= read -r line || [ -n "$line" ]; do
    line="${line%$'\r'}"
    if [[ "$line" =~ ^[[:space:]]*(#.*)?$ ]]; then
      continue
    elif [[ "$line" =~ ^[[:space:]]*preset=(medium|heavy|standard|strict|custom)[[:space:]]*$ ]]; then
      [ -z "$PROFILE_PRESET" ] || { PROFILE_ERROR="preset= is set twice"; return 1; }
      PROFILE_PRESET="${BASH_REMATCH[1]}"
      [ "$PROFILE_PRESET" = standard ] && PROFILE_PRESET=medium
      [ "$PROFILE_PRESET" = strict ] && PROFILE_PRESET=heavy
    elif [[ "$line" =~ ^[[:space:]]*modules=(.*)$ ]]; then
      [ "$seen_mod" -eq 0 ] || { PROFILE_ERROR="modules= is set twice"; return 1; }
      normalize_modules "${BASH_REMATCH[1]}" || return 1
      mods=$NORMALIZED_MODULES
      seen_mod=1
    elif [[ "$line" =~ ^[[:space:]]*manual=(.*)$ ]]; then
      [ "$seen_manual" -eq 0 ] || { PROFILE_ERROR="manual= is set twice"; return 1; }
      manual_raw=${BASH_REMATCH[1]}
      seen_manual=1
    elif [[ "$line" =~ ^[[:space:]]*high_risk_paths=(.*)$ ]]; then
      [ "$seen_hr" -eq 0 ] || { PROFILE_ERROR="high_risk_paths= is set twice"; return 1; }
      validate_high_risk_paths "${BASH_REMATCH[1]}" ||
        { PROFILE_ERROR="high_risk_paths must be repo-relative globs without ./, .., or a trailing /"; return 1; }
      PROFILE_HR=$(trim "${BASH_REMATCH[1]}")
      seen_hr=1
    elif [[ "$line" =~ ^[[:space:]]*preset= ]]; then
      PROFILE_ERROR="preset must be medium (standard), heavy (strict) or custom; the light preset installs no gate"
      return 1
    elif [[ "$line" =~ ^[[:space:]]*level= ]]; then
      PROFILE_ERROR="level= was replaced by preset=medium|heavy|custom"
      return 1
    else
      PROFILE_ERROR="unrecognized line '$(trim "$line")'"
      return 1
    fi
  done <<EOF
$src
EOF
  [ -n "$PROFILE_PRESET" ] || { PROFILE_ERROR="preset=medium|heavy|custom is missing"; return 1; }
  if [ "$PROFILE_LOCAL_ONLY" -eq 1 ]; then
    if [ "$PROFILE_PRESET" = heavy ] || [ -n "$PROFILE_HR" ]; then
      PROFILE_ERROR="local-only (.git/info/exclude) $PROFILE_FILE is only supported for unsealed Standard mode; commit $PROFILE_FILE for Strict or high_risk_paths"
      return 1
    fi
  fi
  if [ "$seen_mod" -eq 1 ]; then PROFILE_MODULES=$mods; else PROFILE_MODULES=$(preset_modules "$PROFILE_PRESET"); fi
  if [ "$PROFILE_PRESET" = custom ] && [ -z "$PROFILE_MODULES" ]; then
    PROFILE_ERROR="custom needs explicit modules=; use Light for no modules"; return 1
  fi
  IFS=',' read -r -a manual_ids <<<"$manual_raw" || true
  for item in ${manual_ids[@]+"${manual_ids[@]}"}; do
    id=$(trim "$item")
    if ! [[ "$id" =~ ^[a-z]+$ ]] || ! has_module "$id" "$PROFILE_MODULES" || has_module "$id" "$PROFILE_MANUAL"; then
      PROFILE_ERROR="invalid or duplicate manual module '$id'"; return 1
    fi
    PROFILE_MANUAL="${PROFILE_MANUAL:+$PROFILE_MANUAL }$id"
  done
  for item in $PROFILE_MODULES; do
    has_module "${item%%:*}" "$PROFILE_MANUAL" || PROFILE_AUTO="${PROFILE_AUTO:+$PROFILE_AUTO }$item"
  done
  if has_module security:full "$PROFILE_AUTO" && ! has_module review "$PROFILE_AUTO"; then
    PROFILE_ERROR="automatic security:full needs automatic review"; return 1
  fi
}

# Pre-custom profiles always ran engineering checks and opportunistic secret scans.
engineering_enabled() {
  [ "$PROFILE_PRESET" != custom ] || has_module gate "$PROFILE_AUTO"
}

scan_enabled() {
  has_module security "$PROFILE_AUTO" || { [ "$PROFILE_PRESET" != custom ] && ! has_module security "$PROFILE_MANUAL"; }
}

read_profile() {
  parse_profile "$@" || return 1
  if [ "$PROFILE_PRESET" = heavy ]; then echo strict; else echo standard; fi
}

read_modules() {
  parse_profile "$@" || return 1
  printf '%s\n' "$PROFILE_MODULES"
}

has_module() {
  case " $2 " in *" $1 "* | *" $1:"*) return 0 ;; esac
  return 1
}

profile_problem() {
  parse_profile "$@" && return 1
  printf '%s\n' "$PROFILE_ERROR"
}

read_high_risk_paths() {
  parse_profile "$@" || { echo; return 0; }
  printf '%s\n' "$PROFILE_HR"
}

match_high_risk_files() {
  python3 -I -B -c '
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
  python3 -I -B - "$1" "$2" <<'PYEOF'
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
if not req <= set(doc.keys()) <= set(props):
    sys.exit(1)
for key, spec in props.items():
    if key not in doc:
        continue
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
  manifest_tracks_file "$PROFILE_FILE"
}

manifest_missing_core() {
  local f mods="${1:-${PROFILE_MODULES:-}}"
  local -a req=()
  if [ "${LEGACY_CONFIG:-0}" -eq 1 ]; then
    req=(
      .guardrails/profile
      .guardrails/commit-gate.sh
      .guardrails/verify.sh
      .guardrails/comment-guard.py
      .guardrails/prompt-check.py
      .guardrails/lib.sh
      .guardrails/pre-commit
      .guardrails/verify-report.schema.json
    )
    [ -f .guardrails/gate2-init.sha ] && req+=(.guardrails/gate2-init.sha)
    [ -f .guardrails/lang-rules.sh ] && req+=(.guardrails/lang-rules.sh)
    [ -f .guardrails/prompt-budget ] && req+=(.guardrails/prompt-budget)
    [ -f .guardrails/linter-exceptions ] && req+=(.guardrails/linter-exceptions)
    [ -f .guardrails/approved-suppressions.txt ] && req+=(.guardrails/approved-suppressions.txt)
    if has_module ui "$mods" && [ -f .guardrails/ui-check.py ]; then
      req+=(.guardrails/ui-check.py)
    fi
  else
    req=("$PROFILE_FILE")
    [ -f "$GATE_VERSION_FILE" ] && req+=("$GATE_VERSION_FILE")
    [ -f "$GATE2_INIT_FILE" ] && req+=("$GATE2_INIT_FILE")
    [ -f "$LANG_RULES_FILE" ] && req+=("$LANG_RULES_FILE")
    [ -f "$PROMPT_BUDGET_FILE" ] && req+=("$PROMPT_BUDGET_FILE")
    [ -f "$LINTER_EXCEPTIONS_FILE" ] && req+=("$LINTER_EXCEPTIONS_FILE")
    [ -f "$APPROVED_FILE" ] && req+=("$APPROVED_FILE")
    [ -f "$UI_RUNTIME_FILE" ] && req+=("$UI_RUNTIME_FILE")
    if [ -d "$CONFIG_DIR/vendored" ]; then
      for f in "$CONFIG_DIR/vendored"/*; do
        [ -f "$f" ] && [ ! -L "$f" ] && [ "${f##*/}" != ".DS_Store" ] || continue
        req+=("$f")
      done
    fi
  fi
  for f in "${req[@]}"; do
    manifest_tracks_file "$f" || printf '%s\n' "$f"
  done
}

FIELD_FILES=(package.json pyproject.toml)

# field_digest <name> [config-text]: stdin is the file; hashes only what can weaken checks. Exit 3: needs Python 3.11+.
field_digest() {
  python3 -I -B -c '
import hashlib, json, re, sys
name = sys.argv[1].rsplit("/", 1)[-1]
config = sys.argv[2] if len(sys.argv) > 2 else ""
raw = sys.stdin.buffer.read()
tool = re.compile(r"^(?:typescript|@typescript/.+|globals|.*eslint.*|.*tsconfig.*)$")
hook = re.compile(r"^(?:pre|post)?(?:install|prepare|dependencies)$")
def package(spec):
    spec = re.sub(r"^(?:\./)*node_modules/", "", spec)
    if spec.startswith((".", "/", "node:")):
        return None
    parts = spec.split("/")
    return "/".join(parts[:2]) if spec.startswith("@") else parts[0]
specs = [s for m in re.finditer(r"\"extends\"\s*:\s*(\[[^\]]*\]|\"[^\"]*\")", config) for s in re.findall(r"\"([^\"]+)\"", m.group(1))]
specs += re.findall(r"(?:\bfrom|\brequire\s*\(|\bimport\s*\(|\bimport)\s*[\"\x27]([^\"\x27]+)[\"\x27]", config)
refs = {p for p in map(package, specs) if p}
def keep(dep, version):
    return bool(tool.match(dep)) or dep in refs or not isinstance(version, str) or re.search(r"[:/]", version) is not None
def pick():
    if not raw.strip():
        return {}
    if name == "package.json":
        data = json.loads(raw)
        out = {k: data[k] for k in ("overrides", "resolutions", "patchedDependencies", "type", "eslintConfig",
                                    "trustedDependencies", "workspaces", "catalog", "catalogs") if k in data}
        if isinstance(data.get("pnpm"), dict):
            out["pnpm"] = {k: v for k, v in data["pnpm"].items() if k in ("overrides", "patchedDependencies", "packageExtensions")}
        scripts = data.get("scripts")
        out["scripts"] = {k: v for k, v in scripts.items() if hook.match(k)} if isinstance(scripts, dict) else scripts
        for section in ("dependencies", "devDependencies", "peerDependencies", "optionalDependencies"):
            deps = data.get(section)
            out[section] = {k: v for k, v in deps.items() if keep(k, v)} if isinstance(deps, dict) else deps
        return {k: v for k, v in out.items() if v}
    try:
        import tomllib
    except ImportError:
        sys.exit(3)
    data = tomllib.loads(raw.decode("utf-8"))
    found = data.get("tool", {})
    out = {k: found[k] for k in ("ruff", "mypy", "pytest", "coverage", "uv") if k in found}
    if "requires-python" in data.get("project", {}):
        out["requires-python"] = data["project"]["requires-python"]
    return out
try:
    text = json.dumps(pick(), sort_keys=True, ensure_ascii=False)
except (ValueError, TypeError, AttributeError, UnicodeDecodeError):
    text = "raw:" + hashlib.sha256(raw).hexdigest()
print(hashlib.sha256(text.encode("utf-8")).hexdigest())
' "$@"
}

# config_refs [commit]: tsconfig.json and eslint.config.* text (worktree, or as of <commit>).
config_refs() {
  local f
  if [ -z "${1:-}" ]; then
    for f in tsconfig.json eslint.config.*; do
      if [ -f "$f" ] && [ ! -L "$f" ]; then cat -- "$f"; fi
    done
  else
    while IFS= read -r f; do
      case "$f" in tsconfig.json | eslint.config.*) git show "$1:$f" 2>/dev/null || true ;; esac
    done < <(git ls-tree --name-only "$1" 2>/dev/null || true)
  fi
}

worktree_file() {
  if [ -f "$1" ] && [ ! -L "$1" ]; then cat -- "$1"; fi
}

CHECKS_ENTRY="package.json#checks"
CHECKS_LABEL="package.json check scripts (typecheck/lint/test) or a tsconfig.json/eslint.config.* in a subfolder"

# checks_digest [commit]: hash of the typecheck/lint/test scripts in every tracked package.json and every
# tsconfig.json/eslint.config.* (worktree, or as of <commit>). Prints nothing when there are none.
checks_digest() {
  {
    if [ -z "${1:-}" ]; then
      git -c core.quotePath=false ls-files -z
    else
      git -c core.quotePath=false ls-tree -r -z --name-only "$1" 2>/dev/null
    fi
  } | python3 -I -B -c '
import hashlib, json, os, subprocess, sys
commit = sys.argv[1]
names = sorted({n for n in sys.stdin.buffer.read().decode("utf-8", "replace").split("\0") if n})
def wanted(name):
    if "node_modules/" in name or name.startswith("node_modules"):
        return False
    base = name.rsplit("/", 1)[-1]
    return base in ("package.json", "tsconfig.json") or base.startswith("eslint.config.")
def read(name):
    if commit:
        res = subprocess.run(["git", "show", f"{commit}:{name}"], capture_output=True, check=False)
        return res.stdout if res.returncode == 0 else None
    if os.path.islink(name) or not os.path.isfile(name):
        return None
    with open(name, "rb") as handle:
        return handle.read()
out = {}
for name in filter(wanted, names):
    raw = read(name)
    if raw is None:
        out[name] = "missing"
    elif name.rsplit("/", 1)[-1] == "package.json":
        try:
            scripts = json.loads(raw).get("scripts")
        except (ValueError, AttributeError):
            out[name] = "raw:" + hashlib.sha256(raw).hexdigest()
            continue
        if isinstance(scripts, dict):
            picked = {k: scripts[k] for k in ("typecheck", "lint", "test") if k in scripts}
            if picked:
                out[name] = picked
    else:
        out[name] = hashlib.sha256(raw).hexdigest()
if out:
    print(hashlib.sha256(json.dumps(out, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest())
' "${1:-}"
}

manifest_entry() {
  awk -v want="$1" '{ path = $2; sub(/^\*/, "", path); if (path == want) print $1 }' "$MANIFEST_FILE"
}

manifest_field_lines() {
  local f digest
  for f in "${FIELD_FILES[@]}"; do
    [ -f "$f" ] && [ ! -L "$f" ] || continue
    git check-ignore -q -- "$f" && continue
    if digest=$(worktree_file "$f" | field_digest "${f##*/}" "$(config_refs)"); then
      printf '%s  %s#fields\n' "$digest" "$f"
    fi
    [ "$f" = package.json ] && continue
    digest=$(worktree_file "$f" | shasum -a 256)
    printf '%s  %s#raw\n' "${digest%% *}" "$f"
  done
  digest=$(checks_digest)
  [ -z "$digest" ] || printf '%s  %s\n' "$digest" "$CHECKS_ENTRY"
}

manifest_fields_missing() {
  local f
  for f in "${FIELD_FILES[@]}"; do
    [ -f "$f" ] && [ ! -L "$f" ] || continue
    git check-ignore -q -- "$f" && continue
    [ -z "$(manifest_entry "$f#fields")" ] || continue
    if worktree_file "$f" | field_digest "${f##*/}" >/dev/null 2>&1; then printf '%s\n' "$f"; fi
  done
  if [ -z "$(manifest_entry "$CHECKS_ENTRY")" ] && [ -n "$(checks_digest)" ]; then
    printf '%s\n' "$CHECKS_ENTRY"
  fi
}

# manifest_ok: sets MANIFEST_BAD to the files that no longer match the seal.
manifest_ok() {
  MANIFEST_BAD=""
  [ -f "$MANIFEST_FILE" ] || { MANIFEST_BAD=$MANIFEST_FILE; return 1; }
  local plain rc f want raw got
  plain=$(grep -Ev '#(fields|raw|checks)$' "$MANIFEST_FILE" | shasum -a 256 -c - 2>/dev/null)
  rc=$?
  MANIFEST_BAD=$(printf '%s\n' "$plain" | sed -n 's/: FAILED.*$//p')
  [ "$rc" -eq 0 ] || [ -n "$MANIFEST_BAD" ] || MANIFEST_BAD=$MANIFEST_FILE
  for f in "${FIELD_FILES[@]}"; do
    want=$(manifest_entry "$f#fields")
    raw=$(manifest_entry "$f#raw")
    [ -n "$want$raw" ] || continue
    if [ -n "$want" ] && got=$(worktree_file "$f" | field_digest "${f##*/}" "$(config_refs)"); then
      [ "$got" = "$want" ] && continue
    elif [ -n "$raw" ]; then
      got=$(worktree_file "$f" | shasum -a 256)
      [ "${got%% *}" = "$raw" ] && continue
    fi
    MANIFEST_BAD="${MANIFEST_BAD:+$MANIFEST_BAD$'\n'}$f"
  done
  want=$(manifest_entry "$CHECKS_ENTRY")
  if [ -n "$want" ] && [ "$(checks_digest)" != "$want" ]; then
    MANIFEST_BAD="${MANIFEST_BAD:+$MANIFEST_BAD$'\n'}$CHECKS_LABEL"
  fi
  [ -z "$MANIFEST_BAD" ]
}

# field_tamper <old-commit>: FIELD_FILES whose guarded fields differ between <old-commit> and HEAD.
field_tamper() {
  local f old new
  for f in "${FIELD_FILES[@]}"; do
    if old=$({ git show "$1:$f" 2>/dev/null || true; } | field_digest "$f" "$(config_refs "$1")") &&
      new=$({ git show "HEAD:$f" 2>/dev/null || true; } | field_digest "$f" "$(config_refs HEAD)"); then
      [ "$old" = "$new" ] || printf '%s\n' "$f"
    elif [ "$(git rev-parse -q --verify "$1:$f" 2>/dev/null)" != "$(git rev-parse -q --verify "HEAD:$f" 2>/dev/null)" ]; then
      printf '%s\n' "$f"
    fi
  done
  [ "$(checks_digest "$1")" = "$(checks_digest HEAD)" ] || printf '%s\n' "$CHECKS_LABEL"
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
        .gitleaks.toml | .golangci.* | eslint.config.* | tsconfig.json | pyproject.toml | ruff.toml | .ruff.toml | mypy.ini | package.json | .github/workflows/* | */tsconfig.json | */eslint.config.* | */package.json)
          printf '%s\n' "$path"
          ;;
      esac
    fi
  done < <(git -c core.quotePath=false ls-files -s)
}

check_profile_manifest() {
  [ -f "$MANIFEST_FILE" ] || return 0
  local entry escaped="${PROFILE_FILE//./\\.}"
  entry=$(grep -E "^[0-9a-fA-F]{64}[[:space:]]+\\*?${escaped}$" "$MANIFEST_FILE" || true)
  [ -n "$entry" ] || return 2
  command -v shasum >/dev/null 2>&1 || return 1
  printf '%s\n' "$entry" | shasum -a 256 -c >/dev/null 2>&1 || return 1
  return 0
}

code_kind() {
  case "$1" in
    eslint.config.* | */eslint.config.*) echo none ;;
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
    is_typed_ts "$f" && return 1
  done
  return 0
}

check_plain_js() {
  local f rc=0 has_cfg jsx=0
  if command -v node >/dev/null 2>&1; then
    for f in "$@"; do
      case "$f" in
        *.jsx) jsx=1; continue ;;
        *.ts | *.mts | *.cts) continue ;;
      esac
      node --check "$f" || rc=1
    done
  else
    echo "[guardrails] node not found; skipped the JavaScript syntax check." >&2
  fi
  has_cfg=$(find . -maxdepth 1 -name 'eslint.config.*' -print | head -n 1)
  if [ -n "$has_cfg" ] && ! linter_exception_active eslint; then
    run_js eslint eslint --max-warnings=0 "$@" || { linter_fail_hint eslint; rc=1; }
  else
    swallow_hits "$@" || rc=1
  fi
  if [ -z "$has_cfg" ] && [ "$jsx" -eq 1 ]; then
    echo "[guardrails] Note: .jsx files are not syntax-checked without eslint.config.*; run lang-forge to add one." >&2
  fi
  return "$rc"
}

syntax_only_ok() {
  [ "$1" = standard ] && [ -z "$2" ]
}

check_plain_py() {
  local quiet=0
  if [ "${1:-}" = "--quiet" ]; then
    quiet=1
    shift
  fi
  python3 -I -B - "$@" <<'PYEOF' || return 1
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
  swallow_hits "$@" || return 1
  if [ "$quiet" -eq 0 ]; then
    echo "[guardrails] Note: Python checked for syntax and swallowed errors only (no pyproject.toml); run guardrail-forger to add ruff/mypy when the project grows." >&2
  fi
}

# Zero-dependency catch for the most common silent error swallowing when no linter config exists yet.
swallow_hits() {
  python3 -I -B - "$APPROVED_FILE" "$@" <<'PYEOF'
import ast, re, sys

approved_file, names = sys.argv[1], sys.argv[2:]
approved = []
try:
    with open(approved_file, encoding='utf-8') as handle:
        approved = [line.rstrip('\n').split(':', 1) for line in handle if ':' in line and not line.startswith('#')]
except OSError:
    pass
JS_EMPTY = re.compile(r'catch\s*(?:\(\s*[\w$]*\s*\))?\s*\{\s*\}'
                      r'|\.catch\(\s*(?:\(\s*[\w$]*\s*\)|[\w$]+)\s*=>\s*(?:\{\s*\}|null|undefined|void 0)\s*\)')


def broad(node):
    if node is None:
        return True
    if isinstance(node, ast.Tuple):
        return any(broad(item) for item in node.elts)
    return isinstance(node, ast.Name) and node.id in ('Exception', 'BaseException')


def python_hits(text):
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.ExceptHandler) and broad(node.type) and not any(
                isinstance(inner, (ast.Raise, ast.Call)) for stmt in node.body for inner in ast.walk(stmt)):
            yield node.lineno


def js_hits(text):
    for match in JS_EMPTY.finditer(text):
        yield text.count('\n', 0, match.start()) + 1


VENDORED = re.compile(r'(?:^|/)(?:vendor|vendors|third_party|node_modules)/|\.min\.[cm]?js$')

bad = 0
for name in names:
    try:
        with open(name, encoding='utf-8-sig', errors='replace') as handle:
            text = handle.read()
        lines = text.splitlines()
        if not name.endswith('.py') and VENDORED.search(name):
            continue
        hits = sorted(set(python_hits(text) if name.endswith('.py') else js_hits(text)))
        for number in hits:
            line = lines[number - 1] if number <= len(lines) else ''
            if not name.endswith('.py') and len(line) > 500:
                continue
            if any(path == name and needle and needle in line for path, needle in approved):
                continue
            print(f'{name}:{number}: error is swallowed (a catch-all except/catch that neither handles, logs nor re-raises). '
                  'Catch the specific error you expect (e.g. ValueError), or handle, log or re-raise it; '
                  'if ignoring is truly intended, a human adds '
                  f'"{name}:<text on that line>" to {approved_file}.', file=sys.stderr)
            bad = 1
    except (OSError, SyntaxError, ValueError, RecursionError):
        continue
sys.exit(bad)
PYEOF
}

sh_unguarded() {
  ! { [ -f "$LANG_RULES_FILE" ] && bash "$LANG_RULES_FILE" --covers "${1##*.}"; }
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
    .guardrails/* | .maus/*) return 0 ;;
    src/guardrails/* | tests/guardrail-selftest/* | templates/* | skills/make-a-useful-slop/resources/* | benchmarks/*)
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
  [ -n "$(find . \( -name node_modules -o -path ./.git -o -name .venv -o -path ./artifacts -o -path ./templates \) -prune -o \
    -type f \( -name "$1" -o -name "$2" \) -print | head -n 1)" ]
}

has_py_tests() {
  has_files 'test_*.py' '*_test.py'
}

py_unittest_probe() {
  python3 -I -B - <<'PYEOF'
import ast
from pathlib import Path

SKIP = {'node_modules', '.git', '.venv', 'venv', 'artifacts', 'templates', '__pycache__', 'dist', 'build'}
files = []
for p in sorted(Path('.').rglob('*.py')):
    if any(part in SKIP for part in p.parts):
        continue
    if p.name.startswith('test_') or p.name.endswith('_test.py'):
        files.append(p)

if not files:
    print('none')
    raise SystemExit(0)

def base_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ''

def classify(path):
    try:
        tree = ast.parse(path.read_text(encoding='utf-8', errors='replace'))
    except (OSError, SyntaxError, ValueError):
        return 'non_unittest'
    has_tc = False
    has_pytest_only = False
    for node in tree.body:
        if isinstance(node, ast.ClassDef):
            if any(base_name(b) in ('TestCase', 'IsolatedAsyncioTestCase') for b in node.bases):
                has_tc = True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_'):
            has_pytest_only = True
        elif isinstance(node, ast.Import):
            if any(alias.name == 'pytest' or alias.name.startswith('pytest.') for alias in node.names):
                has_pytest_only = True
        elif isinstance(node, ast.ImportFrom):
            if node.module and (node.module == 'pytest' or node.module.startswith('pytest.')):
                has_pytest_only = True
    if has_tc and not has_pytest_only:
        return 'unittest'
    return 'non_unittest'

kinds = {classify(f) for f in files}
if kinds == {'unittest'}:
    print('unittest_only')
elif 'unittest' in kinds:
    print('mixed')
else:
    print('pytest_only')
PYEOF
}

run_py_unittest() {
  python3 -B - <<'PYEOF'
import ast, os, sys, unittest
from pathlib import Path

cwd = os.getcwd()
if cwd not in sys.path:
    sys.path.insert(0, cwd)

SKIP = {'node_modules', '.git', '.venv', 'venv', 'artifacts', 'templates', '__pycache__', 'dist', 'build'}
files = []
for p in sorted(Path('.').rglob('*.py')):
    if any(part in SKIP for part in p.parts):
        continue
    if p.name.startswith('test_') or p.name.endswith('_test.py'):
        files.append(p)

def base_name(node):
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ''

def is_unittest_file(path):
    try:
        tree = ast.parse(path.read_text(encoding='utf-8', errors='replace'))
    except (OSError, SyntaxError, ValueError):
        return False
    has_tc = False
    has_pytest_only = False
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and any(base_name(b) in ('TestCase', 'IsolatedAsyncioTestCase') for b in node.bases):
            has_tc = True
        elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith('test_'):
            has_pytest_only = True
        elif isinstance(node, ast.Import) and any(a.name == 'pytest' or a.name.startswith('pytest.') for a in node.names):
            has_pytest_only = True
        elif isinstance(node, ast.ImportFrom) and node.module and (node.module == 'pytest' or node.module.startswith('pytest.')):
            has_pytest_only = True
    return has_tc and not has_pytest_only

def is_pkg_dir(path):
    cur = path
    while cur != Path('.') and str(cur) not in ('', '.'):
        if not (cur / '__init__.py').is_file():
            return False
        cur = cur.parent
    return True

loader = unittest.TestLoader()
suite = unittest.TestSuite()
for f in files:
    if is_unittest_file(f):
        parent = str(f.parent) if str(f.parent) else '.'
        top = '.' if (parent == '.' or is_pkg_dir(f.parent)) else parent
        suite.addTests(loader.discover(start_dir=parent, pattern=f.name, top_level_dir=top))

if suite.countTestCases() == 0:
    print('[verify] unittest: 0 test cases loaded.', file=sys.stderr)
    sys.exit(1)

result = unittest.TextTestRunner(verbosity=1).run(suite)
sys.exit(0 if result.testsRun > 0 and result.wasSuccessful() else 1)
PYEOF
}

# js_pm: the package manager the lockfile names (npm when there is none).
js_pm() {
  if [ -f bun.lock ] || [ -f bun.lockb ]; then
    echo bun
  elif [ -f pnpm-lock.yaml ]; then
    echo pnpm
  elif [ -f yarn.lock ]; then
    echo yarn
  else
    echo npm
  fi
}

# js_check_scripts: which of typecheck, lint, test the root package.json declares (npm's placeholder test does not count).
js_check_scripts() {
  worktree_file package.json | python3 -I -B -c '
import json, sys
try:
    scripts = json.load(sys.stdin).get("scripts")
except (ValueError, AttributeError):
    sys.exit(0)
if isinstance(scripts, dict):
    for name in ("typecheck", "lint", "test"):
        body = scripts.get(name)
        if isinstance(body, str) and body.strip() and "no test specified" not in body:
            print(name)
'
}

# subpkg_test_dirs: subfolder package.json dirs declaring a real (non-placeholder) scripts.test.
subpkg_test_dirs() {
  git -c core.quotePath=false ls-files -z -- ':(glob)**/package.json' | python3 -I -B -c '
import json, re, sys
from pathlib import Path

def is_real_test(body):
    if not isinstance(body, str):
        return False
    s = body.strip()
    if not s or "no test specified" in s:
        return False
    low = re.sub(r"\s+", " ", s.lower())
    if low in ("true", ":", "exit 0", "return 0"):
        return False
    if re.fullmatch(r"(?:printf|echo)\s+[^|&;`<>()]+", low):
        return False
    return True

skip = {"node_modules", "dist", "build", "templates", "lab"}
seen = set()
for raw in sys.stdin.read().split("\0"):
    if not raw or raw == "package.json":
        continue
    p = Path(raw)
    if any(part in skip for part in p.parts):
        continue
    if p.is_symlink() or not p.is_file():
        continue
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        continue
    scripts = data.get("scripts") if isinstance(data, dict) else None
    if isinstance(scripts, dict) and is_real_test(scripts.get("test")):
        d = p.parent.as_posix()
        if d not in seen:
            seen.add(d)
            print(d)
'
}

run_subpkg_js_tests() {
  local tag=$1 root_pm d sub_pm rc=0 any=0
  root_pm=$(js_pm)
  while IFS= read -r d; do
    [ -n "$d" ] || continue
    any=1
    sub_pm=$(cd "$d" && js_pm)
    [ "$sub_pm" = npm ] && sub_pm=$root_pm
    if ! (cd "$d" && run_pkg_script "$sub_pm" test); then
      printf "[%s] Subpackage '%s' test script failed.\n" "$tag" "$d" >&2
      rc=1
    fi
  done < <(subpkg_test_dirs)
  [ "$any" -eq 1 ] || return 2
  return "$rc"
}

run_pkg_script() {
  local pm=$1 name=$2
  if ! command -v "$pm" >/dev/null 2>&1; then
    printf "[guardrails] package.json declares '%s' but %s is not installed. Ask the human to approve installing %s.\n" "$name" "$pm" "$pm" >&2
    return 127
  fi
  printf '[guardrails] Running the project check: %s run %s\n' "$pm" "$name" >&2
  "$pm" run "$name" >&2
}

# is_typed_ts <file>: TypeScript with runtime code (declaration-only .d.ts files are not).
is_typed_ts() {
  case "$1" in
    *.d.ts | *.d.mts | *.d.cts) return 1 ;;
    *.ts | *.tsx | *.mts | *.cts) return 0 ;;
  esac
  return 1
}

nearest_tsconfig() {
  local d
  d=$(dirname -- "$1")
  while :; do
    if [ -f "$d/tsconfig.json" ]; then
      printf '%s\n' "$d"
      return 0
    fi
    if [ "$d" = . ] || [ "$d" = / ]; then
      return 1
    fi
    d=$(dirname -- "$d")
  done
}

# ts_project_checks <tag> <level> <high-risk> <files...>: sets TS_LINT_RC and TS_TEST_RC (0/1),
# and TS_TESTS_NOT_RUN (why test files were not run; empty when tests ran or there are none).
# Lint: typecheck/lint scripts in package.json, else root tsconfig.json + eslint, else the nearest tsconfig.json per file.
# Tests: the test script in package.json, else bun test when the root has tsconfig.json.
ts_project_checks() {
  local tag=$1 level=$2 hr=$3 scripts pm s f dir has_cfg rc
  shift 3
  TS_LINT_RC=0
  TS_TEST_RC=0
  TS_TESTS_NOT_RUN=""
  scripts=$(js_check_scripts)
  pm=$(js_pm)
  has_cfg=$(find . -maxdepth 1 -name 'eslint.config.*' -print | head -n 1)
  if printf '%s\n' "$scripts" | grep -Eqx 'typecheck|lint'; then
    for s in typecheck lint; do
      printf '%s\n' "$scripts" | grep -qx "$s" || continue
      run_pkg_script "$pm" "$s" || {
        printf "[%s] The project's '%s' script failed.\n" "$tag" "$s" >&2
        TS_LINT_RC=1
      }
    done
    swallow_hits "$@" || TS_LINT_RC=1
  elif [ -f tsconfig.json ]; then
    run_js tsc typescript --noEmit || TS_LINT_RC=1
    if linter_exception_active eslint; then
      swallow_hits "$@" || TS_LINT_RC=1
    elif [ -n "$has_cfg" ]; then
      run_js eslint eslint --max-warnings=0 "$@" || {
        linter_fail_hint eslint
        TS_LINT_RC=1
      }
    else
      printf "[%s] TS present with tsconfig.json but no eslint.config.* (and no lint script in package.json). Invoke skill 'make-a-useful-slop' (procedure: guardrail-forger, section 1).\n" "$tag" >&2
      TS_LINT_RC=1
    fi
  else
    local -a dirs=() untyped=()
    for f in "$@"; do
      is_typed_ts "$f" || continue
      if dir=$(nearest_tsconfig "$f"); then
        case " ${dirs[*]-} " in *" $dir "*) ;; *) dirs+=("$dir") ;; esac
      else
        untyped+=("$f")
      fi
    done
    for dir in ${dirs[@]+"${dirs[@]}"}; do
      run_js tsc typescript --noEmit -p "$dir" || TS_LINT_RC=1
    done
    if [ -n "$has_cfg" ] && ! linter_exception_active eslint; then
      run_js eslint eslint --max-warnings=0 "$@" || {
        linter_fail_hint eslint
        TS_LINT_RC=1
      }
    else
      swallow_hits "$@" || TS_LINT_RC=1
    fi
    if [ "${#untyped[@]}" -gt 0 ]; then
      if syntax_only_ok "$level" "$hr"; then
        printf '[%s] Note: not type-checked (no tsconfig.json in their folders and no typecheck script in package.json); checked for swallowed errors only: %s\n' "$tag" "${untyped[*]}" >&2
      else
        printf "[%s] TS files with no tsconfig.json in their folders and no typecheck script in package.json: %s. Invoke skill 'make-a-useful-slop' (procedure: guardrail-forger, section 1).\n" "$tag" "${untyped[*]}" >&2
        TS_LINT_RC=1
      fi
    fi
  fi
  if printf '%s\n' "$scripts" | grep -qx test; then
    rc=0
    run_pkg_script "$pm" test || rc=$?
    if [ "$rc" -ne 0 ]; then
      printf "[%s] The project's 'test' script failed (exit %s).\n" "$tag" "$rc" >&2
      TS_TEST_RC=1
    fi
  elif [ -n "$(subpkg_test_dirs)" ]; then
    run_subpkg_js_tests "$tag" || TS_TEST_RC=1
  elif has_files '*.test.*' '*.spec.*'; then
    if [ -f tsconfig.json ]; then
      if command -v bun >/dev/null 2>&1; then
        bun test || TS_TEST_RC=1
      else
        printf "[%s] Missing tool 'bun' for the test files. Ask the human to approve: brew install oven-sh/bun/bun (or declare a test script in package.json).\n" "$tag" >&2
        TS_TEST_RC=1
      fi
    else
      TS_TESTS_NOT_RUN="JS/TS test files found but package.json declares no test script"
    fi
  fi
  [ -z "$TS_TESTS_NOT_RUN" ] || printf '[%s] Note: tests not run (%s).\n' "$tag" "$TS_TESTS_NOT_RUN" >&2
  [ "$TS_LINT_RC" -eq 0 ] && [ "$TS_TEST_RC" -eq 0 ]
}

linter_exceptions_present() {
  if [ "$LINTER_EXC_STAGED" -eq 1 ]; then
    git cat-file -e ":$LINTER_EXCEPTIONS_FILE" 2>/dev/null && return 0
    ! git cat-file -e ":$PROFILE_FILE" 2>/dev/null && is_local_only_file "$PROFILE_FILE" && is_local_only_file "$LINTER_EXCEPTIONS_FILE"
  else
    [ -f "$LINTER_EXCEPTIONS_FILE" ] && [ ! -L "$LINTER_EXCEPTIONS_FILE" ]
  fi
}

use_staged_linter_exceptions() {
  LINTER_EXC_STAGED=1
}

linter_exceptions_src() {
  if [ "$LINTER_EXC_STAGED" -eq 1 ]; then
    if git cat-file -e ":$LINTER_EXCEPTIONS_FILE" 2>/dev/null; then
      git show ":$LINTER_EXCEPTIONS_FILE"
    else
      cat -- "$LINTER_EXCEPTIONS_FILE"
    fi
  else
    cat -- "$LINTER_EXCEPTIONS_FILE"
  fi
}

validate_linter_exceptions() {
  linter_exceptions_present || return 0
  local src
  src=$(linter_exceptions_src) || { echo "[guardrails] Cannot read $LINTER_EXCEPTIONS_FILE." >&2; return 1; }
  python3 -I -B -c '
import re, sys

ALLOWED = {"golangci-lint", "mypy", "ruff", "eslint"}
WILDCARD = re.compile(r"[*?\[\]]")
VER_RE = re.compile(r"^v?[0-9]+(?:\.[0-9]+)*$")
TAIL_UNTIL = re.compile(r"\s+until_tool=(\S+)$")

seen = set()
errors = []
for lineno, raw in enumerate(sys.stdin.read().splitlines(), 1):
    line = raw.rstrip("\r").strip()
    if not line or line.startswith("#"):
        continue
    parts = line.split(None, 1)
    tool = parts[0]
    if WILDCARD.search(tool):
        errors.append(f"line {lineno}: wildcards are not allowed (\x27{tool}\x27)")
        continue
    if tool not in ALLOWED:
        allowed_str = ", ".join(sorted(ALLOWED))
        errors.append(f"line {lineno}: tool \x27{tool}\x27 is not whitelisted (allowed: {allowed_str})")
        continue
    if tool in seen:
        errors.append(f"line {lineno}: duplicate entry for \x27{tool}\x27")
        continue
    seen.add(tool)
    if len(parts) < 2:
        errors.append(f"line {lineno}: missing reason= for \x27{tool}\x27")
        continue
    rest = parts[1].strip()
    until = ""
    if rest.startswith("until_tool="):
        sub = rest.split(None, 1)
        until = sub[0][len("until_tool="):]
        rest = sub[1].strip() if len(sub) > 1 else ""
        if not rest.startswith("reason="):
            errors.append(f"line {lineno}: expected \x27reason=<text>\x27 after until_tool=")
            continue
        reason = rest[len("reason="):].strip()
    elif rest.startswith("reason="):
        body = rest[len("reason="):].strip()
        m = TAIL_UNTIL.search(body)
        if m:
            until = m.group(1)
            reason = body[:m.start()].strip()
        else:
            reason = body
    else:
        errors.append(f"line {lineno}: expected \x27<tool> [until_tool=<ver>] reason=<text>\x27")
        continue
    if until:
        if WILDCARD.search(until) or not VER_RE.fullmatch(until):
            errors.append(f"line {lineno}: invalid until_tool version \x27{until}\x27")
            continue
    if not reason:
        errors.append(f"line {lineno}: empty reason for \x27{tool}\x27")
        continue
    if "until_tool=" in reason:
        errors.append(f"line {lineno}: duplicate until_tool= for \x27{tool}\x27")

if errors:
    for err in errors:
        print(f"[guardrails] Invalid {sys.argv[1]} {err}", file=sys.stderr)
    sys.exit(1)
' "$LINTER_EXCEPTIONS_FILE" <<<"$src"
}

installed_linter_version() {
  local tool=$1 raw=""
  case "$tool" in
    golangci-lint)
      command -v golangci-lint >/dev/null 2>&1 && raw=$(golangci-lint --version 2>&1 || true)
      ;;
    mypy | ruff)
      if command -v "$tool" >/dev/null 2>&1; then
        raw=$("$tool" --version 2>&1 || true)
      elif command -v uv >/dev/null 2>&1; then
        raw=$(uv run --offline --quiet --with "$tool" "$tool" --version 2>/dev/null || true)
      fi
      ;;
    eslint)
      if [ -x "node_modules/.bin/eslint" ] && command -v bun >/dev/null 2>&1; then
        raw=$(bun --bun node_modules/.bin/eslint --version 2>&1 || true)
      elif [ -x "node_modules/.bin/eslint" ] && command -v node >/dev/null 2>&1; then
        raw=$(node_modules/.bin/eslint --version 2>&1 || true)
      elif command -v eslint >/dev/null 2>&1; then
        raw=$(eslint --version 2>&1 || true)
      fi
      ;;
  esac
  [ -n "$raw" ] || return 1
  python3 -I -B -c '
import re, sys
text = sys.stdin.read()
m = re.search(r"\bv?([0-9]+(?:\.[0-9]+)+)\b", text) or re.search(r"\bv?([0-9]+)\b", text)
if not m:
    sys.exit(1)
print(m.group(1))
' <<<"$raw"
}

# linter_exception_active <tool>: returns 0 when exempted and not expired, 1 otherwise.
linter_exception_active() {
  local tool=$1 src parsed until reason got cmp
  linter_exceptions_present || return 1
  src=$(linter_exceptions_src) || return 1
  parsed=$(python3 -I -B -c '
import re, sys

want = sys.argv[1]
TAIL_UNTIL = re.compile(r"\s+until_tool=(\S+)$")
for raw in sys.stdin.read().splitlines():
    line = raw.rstrip("\r").strip()
    if not line or line.startswith("#"):
        continue
    parts = line.split(None, 1)
    if parts[0] != want or len(parts) < 2:
        continue
    rest = parts[1].strip()
    until = ""
    if rest.startswith("until_tool="):
        sub = rest.split(None, 1)
        until = sub[0][len("until_tool="):]
        reason = sub[1].strip()[len("reason="):].strip() if len(sub) > 1 else ""
    elif rest.startswith("reason="):
        body = rest[len("reason="):].strip()
        m = TAIL_UNTIL.search(body)
        if m:
            until = m.group(1)
            reason = body[:m.start()].strip()
        else:
            reason = body
    else:
        continue
    print(f"{until}\t{reason}")
    sys.exit(0)
sys.exit(1)
' "$tool" <<<"$src") || return 1
  until=${parsed%%$'\t'*}
  reason=${parsed#*$'\t'}
  got=$(installed_linter_version "$tool" 2>/dev/null || true)
  if [ -n "$until" ] && [ -n "$got" ]; then
    cmp=$(python3 -I -B - "$got" "$until" <<'PYEOF'
import sys
def norm(v):
    return [int(x) for x in v.lstrip("v").split(".")]
a, b = norm(sys.argv[1]), norm(sys.argv[2])
n = max(len(a), len(b))
a += [0] * (n - len(a))
b += [0] * (n - len(b))
print("expired" if a >= b else "active")
PYEOF
    )
    if [ "$cmp" = "expired" ]; then
      printf "[guardrails] Linter exception for '%s' expired (installed %s >= until_tool %s); running %s normally. Remove '%s' from %s.\n" \
        "$tool" "$got" "$until" "$tool" "$tool" "$LINTER_EXCEPTIONS_FILE" >&2
      return 1
    fi
  fi
  printf "[guardrails] ACTIVE LINTER EXCEPTION: %s (reason: %s%s%s). Running fallback checks instead.\n" \
    "$tool" "$reason" "${until:+; until_tool=$until}" "${got:+; installed=$got}" >&2
  return 0
}

linter_fail_hint() {
  printf "[guardrails] '%s' failed. Fix the finding; if %s lags behind a newer language version, do NOT use --no-verify or inline suppressions — ask a human to add a scoped entry to %s.\n" \
    "$1" "$1" "$LINTER_EXCEPTIONS_FILE" >&2
}
