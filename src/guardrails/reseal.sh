#!/usr/bin/env bash
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT"
GATE_HOME=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=/dev/null
. "$GATE_HOME/lib.sh"
DRY_RUN=false
if [ "$#" -eq 1 ] && [ "$1" = --dry-run ]; then
  DRY_RUN=true
elif [ "$#" -ne 0 ]; then
  echo "Usage: maus-gate reseal [--dry-run]" >&2
  exit 2
fi

OLD=$(old_layout)
if [ -n "$OLD" ]; then
  echo "[reseal] $OLD is the old config layout. $MIGRATE_HINT Then reseal." >&2
  exit 1
fi

if is_local_only_file "$POLICY_FILE"; then
  echo "[reseal] $POLICY_FILE is local-only (.git/info/exclude). Remove it from .git/info/exclude and commit it before sealing." >&2
  exit 1
fi

git rev-parse --verify -q HEAD >/dev/null || {
  echo "[reseal] There is no commit yet. Commit the project once, then seal." >&2
  exit 1
}
HEAD_SHA=$(git rev-parse HEAD)

WATCHED=("$CONFIG_DIR/" .gitleaks.toml .gitleaksignore .gitattributes '.golangci.*' 'eslint.config.*' tsconfig.json pyproject.toml
  ruff.toml .ruff.toml mypy.ini package.json .github/workflows/
  ':(glob)**/package.json' ':(glob)**/tsconfig.json' ':(glob)**/eslint.config.*')
if { [ -n "$(git ls-files .guardrails 2>/dev/null)" ] || [ -n "$(git ls-tree -r --name-only HEAD -- .guardrails 2>/dev/null)" ]; }; then
  WATCHED+=(.guardrails/)
fi
NOT_WATCHED=(":(exclude)$GATE2_FILE" ":(exclude)$GATE2_INIT_FILE" ":(exclude)$MANIFEST_FILE")
NOT_WATCHED+=(":(exclude).maus/preferences.json")
SEAL_FILES=("$GATE2_FILE" "$GATE2_INIT_FILE" "$MANIFEST_FILE")

watched() {
  case "$1" in
    .maus/preferences.json) return 1 ;;
    "$CONFIG_DIR"/* | .guardrails/* | .gitleaks.toml | .gitleaksignore | .gitattributes | .golangci.* | eslint.config.* | \
      tsconfig.json | pyproject.toml | ruff.toml | .ruff.toml | mypy.ini | package.json | .github/workflows/* | \
      */package.json | */tsconfig.json | */eslint.config.*) return 0 ;;
  esac
  return 1
}

ancestor() {
  [ -n "$1" ] && git cat-file -e "$1^{commit}" 2>/dev/null && git merge-base --is-ancestor "$1" HEAD
}

indent() { sed 's/^/  /'; }

write_manifest() {
  local f sub_cfg
  local -a sealed=()
  for f in "$CONFIG_DIR"/* .gitleaks.toml .gitleaksignore .gitattributes .golangci.* eslint.config.* tsconfig.json ruff.toml .ruff.toml mypy.ini; do
    [ -f "$f" ] && [ ! -L "$f" ] || continue
    case "$f" in
      "$GATE2_FILE" | "$MANIFEST_FILE" | "$GATE2_INIT_FILE") continue ;;
      .maus/preferences.json) continue ;;
    esac
    git check-ignore -q -- "$f" && continue
    sealed+=("$f")
  done
  while IFS= read -r -d '' sub_cfg; do
    case "$sub_cfg" in
      node_modules/* | */node_modules/* | dist/* | */dist/* | build/* | */build/* | tsconfig.json | eslint.config.*) continue ;;
    esac
    [ -f "$sub_cfg" ] && [ ! -L "$sub_cfg" ] || continue
    git check-ignore -q -- "$sub_cfg" && continue
    sealed+=("$sub_cfg")
  done < <(git -c core.quotePath=false ls-files -z -- ':(glob)**/tsconfig.json' ':(glob)**/eslint.config.*')
  if [ -d "$CONFIG_DIR/vendored" ]; then
    for f in "$CONFIG_DIR/vendored"/*; do
      [ -f "$f" ] && [ ! -L "$f" ] && [ "${f##*/}" != ".DS_Store" ] || continue
      git check-ignore -q -- "$f" && continue
      sealed+=("$f")
    done
  fi
  {
    shasum -a 256 "${sealed[@]}" "$GATE2_INIT_FILE"
    manifest_field_lines
  } >"$MANIFEST_FILE"
}

others=()
while IFS= read -r -d '' f; do
  watched "$f" || others+=("$f")
done < <(git -c core.quotePath=false diff --cached --name-only -z)
if [ "${#others[@]}" -gt 0 ]; then
  echo "[reseal] Other files are staged. Commit or unstage them first, so the reseal commit holds only guardrail changes:" >&2
  printf '  %s\n' "${others[@]}" >&2
  exit 1
fi

OLD_GATE2=""
[ -f "$GATE2_FILE" ] && OLD_GATE2=$(tr -d '[:space:]' <"$GATE2_FILE")
CUR_INIT=""
[ -f "$GATE2_INIT_FILE" ] && CUR_INIT=$(tr -d '[:space:]' <"$GATE2_INIT_FILE")
LAST_SEAL=$(git log -n 1 --format=%H -- "$MANIFEST_FILE")
SEALED_INIT=""
[ -n "$LAST_SEAL" ] && SEALED_INIT=$(git show "$LAST_SEAL:$GATE2_INIT_FILE" 2>/dev/null | tr -d '[:space:]' || true)

notes=()
NEW_INIT="$CUR_INIT"
if [ -z "$CUR_INIT" ]; then
  NEW_INIT="$HEAD_SHA"
elif ! ancestor "$CUR_INIT"; then
  NEW_INIT=$(git merge-base "$CUR_INIT" HEAD 2>/dev/null || echo "$HEAD_SHA")
  notes+=("Audit baseline $CUR_INIT is no longer in this branch's history (rebase or squash?); it moves to $NEW_INIT.")
fi
if [ -n "$SEALED_INIT" ] && [ "$SEALED_INIT" != "$CUR_INIT" ]; then
  notes+=("WARNING: the audit baseline $GATE2_INIT_FILE was edited since the last seal ($SEALED_INIT -> ${CUR_INIT:-deleted}). Approving moves where delivery checks start looking.")
fi

need_gate_version=false
cur_gv=""
[ -f "$GATE_VERSION_FILE" ] && cur_gv=$(tr -d '[:space:]' <"$GATE_VERSION_FILE")
[ "$cur_gv" = "$GATE_VERSION" ] || need_gate_version=true

pending=$(git -c core.quotePath=false status --porcelain --untracked-files=all -- "${WATCHED[@]}" "${NOT_WATCHED[@]}")
committed=""
if ancestor "$OLD_GATE2"; then
  committed=$(
    git -c core.quotePath=false diff --no-renames --name-only "$OLD_GATE2" HEAD -- "${WATCHED[@]}" "${NOT_WATCHED[@]}" \
      ':(exclude,glob)**/package.json' ':(exclude)pyproject.toml'
    field_tamper "$OLD_GATE2"
  )
  if [ -z "$committed" ] && [ -z "$pending" ] && [ "${#notes[@]}" -eq 0 ] && [ "$NEW_INIT" = "$CUR_INIT" ] &&
    [ "$need_gate_version" = false ] && manifest_ok && [ -z "$(manifest_fields_missing)" ]; then
    echo "[reseal] Already sealed; nothing changed since the last seal."
    exit 0
  fi
elif [ -n "$OLD_GATE2" ]; then
  notes+=("The last seal $OLD_GATE2 is no longer in this branch's history; every guardrail file is re-baselined.")
else
  echo "[reseal] First seal: the current guardrail and linter config become the trusted baseline."
fi
[ "${#notes[@]}" -eq 0 ] || printf '[reseal] %s\n' "${notes[@]}"
[ -z "$committed" ] || printf '[reseal] Committed since the last seal:\n%s\n' "$(printf '%s\n' "$committed" | indent)"
[ -z "$pending" ] || printf '[reseal] Not yet committed (will be committed with the seal):\n%s\n' "$(printf '%s\n' "$pending" | indent)"
[ "$need_gate_version" = false ] || echo "[reseal] Gate version constraint: $GATE_VERSION_FILE -> $GATE_VERSION"
[ "$NEW_INIT" = "$CUR_INIT" ] || [ -z "$CUR_INIT" ] || echo "[reseal] Audit baseline: $CUR_INIT -> $NEW_INIT"
git symbolic-ref -q HEAD >/dev/null || echo "[reseal] Note: HEAD is detached; the seal commits will not be on any branch."

if [ "$DRY_RUN" = true ]; then
  echo "[dry-run] Nothing written. Running without --dry-run commits the changes above and seals them (2 commits at most)."
  exit 0
fi

{ [ -t 0 ] && [ -t 1 ]; } || {
  echo "[reseal] Nothing written. Resealing accepts the settings above as trusted, so run 'maus-gate reseal' yourself in your own terminal; an agent cannot do it for you." >&2
  exit 1
}

BACKUP=$(mktemp -d)
trap 'rm -rf "$BACKUP"' EXIT
for f in "${SEAL_FILES[@]}"; do [ -f "$f" ] && cp -p "$f" "$BACKUP/${f##*/}"; done
GV_BACKUP=""
if [ -f "$GATE_VERSION_FILE" ]; then
  cp -p "$GATE_VERSION_FILE" "$BACKUP/gate-version"
  GV_BACKUP=1
fi
restore() {
  local f
  git reset -q -- "$@" "${SEAL_FILES[@]}" "$GATE_VERSION_FILE" 2>/dev/null || true
  for f in "${SEAL_FILES[@]}"; do
    if [ -f "$BACKUP/${f##*/}" ]; then cp -p "$BACKUP/${f##*/}" "$f"; else rm -f "$f"; fi
  done
  if [ -n "$GV_BACKUP" ]; then cp -p "$BACKUP/gate-version" "$GATE_VERSION_FILE"; elif [ "$need_gate_version" = true ]; then rm -f "$GATE_VERSION_FILE"; fi
}

if [ -n "$pending" ] || [ "$need_gate_version" = true ]; then
  changed=()
  while IFS= read -r -d '' f; do
    if [ -e "$f" ] || git ls-files --error-unmatch -- "$f" >/dev/null 2>&1; then changed+=("$f"); fi
  done < <(
    git -c core.quotePath=false diff --name-only -z HEAD -- "${WATCHED[@]}" "${NOT_WATCHED[@]}"
    git -c core.quotePath=false ls-files -o --exclude-standard -z -- "${WATCHED[@]}" "${NOT_WATCHED[@]}"
  )
  [ "${#changed[@]}" -eq 0 ] || git add -A -- "${changed[@]}"
  if [ "$need_gate_version" = true ]; then
    mkdir -p "$CONFIG_DIR"
    printf '%s\n' "$GATE_VERSION" >"$GATE_VERSION_FILE"
    git add -- "$GATE_VERSION_FILE"
  fi
  printf '%s\n' "$NEW_INIT" >"$GATE2_INIT_FILE"
  write_manifest
  git add -- "$MANIFEST_FILE" "$GATE2_INIT_FILE"
  if ! git commit -q -m "Update guardrails (human-approved reseal)"; then
    restore ${changed[@]+"${changed[@]}"}
    echo "[reseal] The commit gate rejected the guardrail change; nothing was sealed and the seal files are restored. Your edits are still in the working tree. Fix the reported issue and rerun." >&2
    exit 1
  fi
fi

printf '%s\n' "$NEW_INIT" >"$GATE2_INIT_FILE"
git rev-parse HEAD >"$GATE2_FILE"
write_manifest
git add -- "${SEAL_FILES[@]}"
if ! git commit -q -m "Reseal guardrails"; then
  restore
  echo "[reseal] The seal commit was rejected (see above); the seal files are restored." >&2
  exit 1
fi
echo "[reseal] Sealed at $(tr -d '[:space:]' <"$GATE2_FILE"); seal committed as $(git rev-parse --short HEAD)."
