#!/usr/bin/env bash
# Shared helpers for commit-gate.sh, verify.sh, reseal.sh, and uninstall.sh (sourced, never executed).

GATE_HOME=${GATE_HOME:-$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)}
GATE_VERSION=$(tr -d '[:space:]' <"$GATE_HOME/VERSION" 2>/dev/null || echo unknown)
CONFIG_DIR=".maus"
POLICY_FILE=".maus/policy.json"
MANIFEST_FILE=".maus/manifest.sha256"
GATE_VERSION_FILE=".maus/gate-version"
PROMPT_BUDGET_FILE=".maus/prompt-budget"
UI_RUNTIME_FILE=".maus/ui-runtime.sh"
GATE2_FILE=".maus/gate2.sha"
GATE2_INIT_FILE=".maus/gate2-init.sha"
# Records MAUS writes itself. They are not gate settings, and saving one does not make a finished check outdated.
# Same list in scripts/lib/handoff_core.py (RECORDS) and src/studio/maus_mcp_server.py (STUDIO_RECORDS).
RECORD_FILES=(.maus/preferences.json .maus/review-history.json .maus/requested-tier.json .maus/canvas)
# shellcheck disable=SC2034 # used by verify.sh and reseal.sh
RECORD_EXCLUDES=("${RECORD_FILES[@]/#/:(exclude)}")
POLICY_LOCAL_ONLY=0
MIGRATE_HINT="Run 'maus-gate migrate --dry-run', then 'maus-gate migrate' to convert it to $POLICY_FILE."

# old_layout: prints the pre-policy config this gate no longer reads (.maus/profile or a .guardrails/ directory).
old_layout() {
  if [ -e .maus/profile ] || [ -L .maus/profile ] || git cat-file -e ":.maus/profile" 2>/dev/null; then
    echo .maus/profile
  elif [ -d .guardrails ] || git cat-file -e ":.guardrails/profile" 2>/dev/null; then
    echo .guardrails/
  fi
}

is_record_file() {
  local r
  for r in "${RECORD_FILES[@]}"; do
    case "$1" in "$r" | "$r"/*) return 0 ;; esac
  done
  return 1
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

MODULES_KNOWN="gate delivery review structure prompt ui critique:brief critique:full security:light security:full"

trim() {
  local s=$1 ws
  ws="${s%%[![:space:]]*}"
  s="${s#"$ws"}"
  ws="${s##*[![:space:]]}"
  printf '%s' "${s%"$ws"}"
}

# parse_policy [--staged]: reads $POLICY_FILE into POLICY_LEVEL, POLICY_MODULES, POLICY_MANUAL,
# POLICY_AUTO (modules that run automatically) and POLICY_HR (comma-joined high_risk globs).
parse_policy() {
  local src old out
  POLICY_ERROR="" POLICY_LEVEL="" POLICY_MODULES="" POLICY_MANUAL="" POLICY_AUTO="" POLICY_HR="" POLICY_LOCAL_ONLY=0
  old=$(old_layout)
  if [ -n "$old" ]; then
    POLICY_ERROR="$old is the old config layout and is no longer read. $MIGRATE_HINT"
    return 1
  fi
  if [ "${1:-}" = "--staged" ] && git cat-file -e ":$POLICY_FILE" 2>/dev/null; then
    src=$(git show ":$POLICY_FILE") || { POLICY_ERROR="cannot read the staged $POLICY_FILE"; return 1; }
  elif [ -f "$POLICY_FILE" ] && [ ! -L "$POLICY_FILE" ]; then
    if [ "${1:-}" = "--staged" ] && ! is_local_only_file "$POLICY_FILE"; then
      POLICY_ERROR="no staged $POLICY_FILE"
      return 1
    fi
    if is_local_only_file "$POLICY_FILE"; then
      if [ -f "$MANIFEST_FILE" ] || [ -f "$GATE2_FILE" ] || [ -f "$GATE2_INIT_FILE" ]; then
        POLICY_ERROR="local-only $POLICY_FILE is not allowed in a sealed repo"
        return 1
      fi
      POLICY_LOCAL_ONLY=1
    fi
    src=$(cat "$POLICY_FILE") || { POLICY_ERROR="cannot read $POLICY_FILE"; return 1; }
  else
    POLICY_ERROR="$POLICY_FILE is missing"
    return 1
  fi
  out=$(python3 -I -B - "$MODULES_KNOWN" "$POLICY_LOCAL_ONLY" "$src" <<'PYEOF'
import json
import re
import sys

known = sys.argv[1].split()
local_only = sys.argv[2] == "1"


def fail(msg):
    print("ERROR " + msg)
    sys.exit(0)


try:
    doc = json.loads(sys.argv[3])
except ValueError as error:
    fail(f"not valid JSON ({error})")
if not isinstance(doc, dict):
    fail("must be a JSON object")
extra = sorted(set(doc) - {"level", "modules", "manual", "high_risk", "verify"})
if extra:
    fail(f"unknown key '{extra[0]}' (known: level, modules, manual, high_risk, verify)")
level = doc.get("level")
if level not in ("standard", "strict"):
    fail("'level' must be \"standard\" or \"strict\"")


def strings(key):
    value = doc.get(key, [])
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        fail(f"'{key}' must be a list of non-empty strings")
    return [v.strip() for v in value]


modules = strings("modules")
if not modules:
    fail("'modules' is empty; remove MAUS from the repo instead of keeping an empty policy")
ids = []
for item in modules:
    if item not in known:
        fail(f"unknown module '{item}' (known: {', '.join(known)})")
    if item.split(":")[0] in ids:
        fail(f"module '{item.split(':')[0]}' is listed twice")
    ids.append(item.split(":")[0])
manual = strings("manual")
for item in manual:
    if not re.fullmatch(r"[a-z]+", item) or item not in ids or manual.count(item) > 1:
        fail(f"invalid or duplicate manual module '{item}'")
auto = [m for m in modules if m.split(":")[0] not in manual]
if "security:full" in modules and "review" not in ids:
    fail("module 'security:full' needs 'review' (the reviewer runs it)")
if "security:full" in auto and "review" not in [m.split(":")[0] for m in auto]:
    fail("automatic security:full needs automatic review")
high_risk = strings("high_risk")
for pat in high_risk:
    if "," in pat or pat in (".", "..") or pat.startswith(("./", "/", "../")) or pat.endswith("/") \
            or pat.endswith("/..") or "/../" in pat:
        fail("'high_risk' entries must be repo-relative globs without ./, .., commas or a trailing /")
strings("verify")
if local_only and (level == "strict" or high_risk):
    fail("a local-only (git-ignored) policy only supports unsealed standard; commit it for strict or high_risk")
print(level)
print(" ".join(modules))
print(" ".join(manual))
print(" ".join(auto))
print(",".join(high_risk))
PYEOF
) || { POLICY_ERROR="cannot parse $POLICY_FILE"; return 1; }
  case "$out" in
    "ERROR "*) POLICY_ERROR="$POLICY_FILE: ${out#ERROR }"; return 1 ;;
  esac
  # POLICY_MANUAL is read by verify.sh (--include-manual) and handoff_core.py.
  # shellcheck disable=SC2034
  { IFS= read -r POLICY_LEVEL; IFS= read -r POLICY_MODULES; IFS= read -r POLICY_MANUAL
    IFS= read -r POLICY_AUTO; IFS= read -r POLICY_HR || true; } <<EOF
$out
EOF
  return 0
}

engineering_enabled() {
  has_module gate "$POLICY_AUTO"
}

# Text for people comes from messages.py, in the language set in prefs.json.
say() { python3 -I -B "$GATE_HOME/messages.py" "$@"; }

# Same names as SAFE_ENV in scripts/lib/policy.py.
is_env_file() {
  case "$(printf '%s' "${1##*/}" | tr '[:upper:]' '[:lower:]')" in
    *.example | *.sample | *.template | *.dist) return 1 ;;
    .env | .env.*) return 0 ;;
  esac
  return 1
}

# A grant is written only by `maus-gate grant`, which needs a human terminal.
granted() {
  python3 -I -B -c '
import json, sys, time
try:
    with open(sys.argv[1], encoding="utf-8") as handle:
        until = json.load(handle).get(sys.argv[2], 0)
    sys.exit(0 if float(until) > time.time() else 1)
except (OSError, ValueError, TypeError, AttributeError):
    sys.exit(1)
' "$(git rev-parse --git-common-dir)/maus-grants.json" "$1"
}

# The commit before MAUS was adopted here. Empty when it cannot be known: shallow clone, uncommitted
# config, or MAUS present since the first commit.
adoption_base() {
  local first
  [ "$(git rev-parse --is-shallow-repository)" = false ] || return 0
  first=$(git log --diff-filter=A --format=%H HEAD -- "$POLICY_FILE" .maus/profile .guardrails/profile | tail -n 1)
  [ -z "$first" ] || git rev-parse --verify -q "$first^" || true
}

scan_enabled() {
  has_module security "$POLICY_AUTO"
}

read_level() {
  parse_policy "$@" || return 1
  echo "$POLICY_LEVEL"
}

read_modules() {
  parse_policy "$@" || return 1
  printf '%s\n' "$POLICY_MODULES"
}

has_module() {
  case " $2 " in *" $1 "* | *" $1:"*) return 0 ;; esac
  return 1
}

policy_problem() {
  parse_policy "$@" && return 1
  printf '%s\n' "$POLICY_ERROR"
}

read_high_risk_paths() {
  parse_policy "$@" || { echo; return 0; }
  printf '%s\n' "$POLICY_HR"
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

manifest_missing_core() {
  local f
  local -a req=("$POLICY_FILE")
  [ -f "$GATE_VERSION_FILE" ] && req+=("$GATE_VERSION_FILE")
  [ -f "$GATE2_INIT_FILE" ] && req+=("$GATE2_INIT_FILE")
  [ -f "$PROMPT_BUDGET_FILE" ] && req+=("$PROMPT_BUDGET_FILE")
  [ -f "$UI_RUNTIME_FILE" ] && req+=("$UI_RUNTIME_FILE")
  if [ -d "$CONFIG_DIR/vendored" ]; then
    for f in "$CONFIG_DIR/vendored"/*; do
      [ -f "$f" ] && [ ! -L "$f" ] && [ "${f##*/}" != ".DS_Store" ] || continue
      req+=("$f")
    done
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

check_policy_manifest() {
  [ -f "$MANIFEST_FILE" ] || return 0
  local entry escaped="${POLICY_FILE//./\\.}"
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
