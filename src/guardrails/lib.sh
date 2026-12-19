#!/usr/bin/env bash
# Shared helpers for commit-gate.sh, verify.sh, reseal.sh, and uninstall.sh (sourced, never executed).

GATE_HOME=${GATE_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
GATE_VERSION=$(tr -d '[:space:]' <"$GATE_HOME/VERSION" 2>/dev/null || echo unknown)
CONFIG_DIR=".maus"
LEGACY_CONFIG=0
PROFILE_FILE=".maus/profile"
MANIFEST_FILE=".maus/manifest.sha256"
GATE_VERSION_FILE=".maus/gate-version"
PROMPT_BUDGET_FILE=".maus/prompt-budget"
POLICY_FILE=".maus/policy.json"
UI_RUNTIME_FILE=".maus/ui-runtime.sh"
GATE2_FILE=".maus/gate2.sha"
GATE2_INIT_FILE=".maus/gate2-init.sha"
PROFILE_LOCAL_ONLY=0
_LEGACY_NOTICED=0

set_config_dir_vars() {
  CONFIG_DIR=$1
  LEGACY_CONFIG=$2
  PROFILE_FILE="$CONFIG_DIR/profile"
  MANIFEST_FILE="$CONFIG_DIR/manifest.sha256"
  GATE_VERSION_FILE="$CONFIG_DIR/gate-version"
  PROMPT_BUDGET_FILE="$CONFIG_DIR/prompt-budget"
  POLICY_FILE="$CONFIG_DIR/policy.json"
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
        if spec["items"]["type"] == "object":
            item = spec["items"]
            for x in val:
                if not isinstance(x, dict) or not set(item["required"]) <= set(x) <= set(item["properties"]):
                    sys.exit(1)
                for k, kspec in item["properties"].items():
                    if k not in x:
                        continue
                    if kspec["type"] == "string" and not isinstance(x[k], str):
                        sys.exit(1)
                    if kspec["type"] == "integer" and (isinstance(x[k], bool) or not isinstance(x[k], int)):
                        sys.exit(1)
                    if "enum" in kspec and x[k] not in kspec["enum"]:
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
    [ -f .guardrails/prompt-budget ] && req+=(.guardrails/prompt-budget)
    if has_module ui "$mods" && [ -f .guardrails/ui-check.py ]; then
      req+=(.guardrails/ui-check.py)
    fi
  else
    req=("$PROFILE_FILE")
    [ -f "$GATE_VERSION_FILE" ] && req+=("$GATE_VERSION_FILE")
    [ -f "$GATE2_INIT_FILE" ] && req+=("$GATE2_INIT_FILE")
    [ -f "$POLICY_FILE" ] && req+=("$POLICY_FILE")
    [ -f "$PROMPT_BUDGET_FILE" ] && req+=("$PROMPT_BUDGET_FILE")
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

is_infra_path() {
  case "$1" in
    .guardrails/* | .maus/*) return 0 ;;
    src/guardrails/* | tests/guardrail-selftest/* | templates/* | skills/make-a-useful-slop/resources/* | benchmarks/*)
      [ -f skills/make-a-useful-slop/SKILL.md ] && [ -f scripts/install-skill.sh ]
      return ;;
  esac
  return 1
}

# declared_checks: prints {checks: [{source, command}], done_when, problems} from the task's
# artifacts/brief.json (proof) and the repo's $POLICY_FILE (verify). Exit 3 when either is unreadable.
declared_checks() {
  python3 -I -B - "$POLICY_FILE" <<'PYEOF'
import json
import os
import sys

checks, done_when, problems = [], [], []


def load(path, key):
    if not os.path.lexists(path):
        return
    if os.path.islink(path) or not os.path.isfile(path):
        problems.append(f"{path} is not a regular file")
        return
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        problems.append(f"{path} is not valid JSON ({error})")
        return
    if not isinstance(data, dict):
        problems.append(f"{path} must be a JSON object")
        return
    commands = data.get(key, [])
    if not isinstance(commands, list) or not all(isinstance(c, str) and c.strip() for c in commands):
        problems.append(f"{path}: '{key}' must be a list of non-empty command strings")
        return
    source = "brief" if key == "proof" else "policy"
    checks.extend({"source": source, "command": c} for c in commands)
    if key == "proof":
        items = data.get("done_when", [])
        if isinstance(items, list):
            done_when.extend(str(i) for i in items if isinstance(i, str) and i.strip())


load("artifacts/brief.json", "proof")
load(sys.argv[1], "verify")
print(json.dumps({"checks": checks, "done_when": done_when, "problems": problems}))
sys.exit(3 if problems else 0)
PYEOF
}
