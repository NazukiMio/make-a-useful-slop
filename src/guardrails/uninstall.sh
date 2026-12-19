#!/usr/bin/env bash
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel) || exit 1
cd "$ROOT"
GATE_HOME=$(cd "$(dirname "$0")" && pwd)
# shellcheck source=/dev/null
. "$GATE_HOME/lib.sh"
resolve_config_dir

DRY_RUN=false
FORCE=false
for arg in "$@"; do
  case "$arg" in
    --dry-run) DRY_RUN=true ;;
    --force) FORCE=true ;;
    *)
      echo "Usage: maus-gate uninstall [--dry-run] [--force]" >&2
      exit 2
      ;;
  esac
done

hooks=$(git config --local --get core.hooksPath || true)
unset_hooks=false
case "${hooks%/}" in
  .guardrails | ./.guardrails | .maus | ./.maus) unset_hooks=true ;;
esac

pre_hook=$(git rev-parse --path-format=absolute --git-path hooks/pre-commit)
managed_pre=false
if [ -f "$pre_hook" ] && [ ! -L "$pre_hook" ] && grep -q 'MAUS-MANAGED-PRE-COMMIT' "$pre_hook" 2>/dev/null; then
  managed_pre=true
fi

callers=$(grep -rlsE 'commit-gate\.sh|maus-gate' .husky .pre-commit-config.yaml lefthook.yml .lefthook.yml \
  "$(git rev-parse --git-common-dir)/hooks" 2>/dev/null | grep -v '^\.guardrails/' || true)
if [ "$managed_pre" = true ] && [ -n "$callers" ]; then
  callers=$(printf '%s\n' "$callers" | grep -vF "$pre_hook" | grep -v 'hooks/pre-commit$' || true)
fi

if [ "$LEGACY_CONFIG" -eq 1 ]; then
  if [ ! -d .guardrails ] || [ -L .guardrails ]; then
    echo "[uninstall] No .guardrails/ directory in $ROOT; nothing to remove." >&2
    exit 1
  fi
  unsaved=$(git -c core.quotePath=false status --porcelain --ignored -- .guardrails)
  if [ -n "$unsaved" ]; then
    echo "[uninstall] .guardrails/ has uncommitted or untracked files that Git cannot restore after deletion:"
    printf '%s\n' "$unsaved" | sed 's/^/  /'
    if [ "$FORCE" = false ] && [ "$DRY_RUN" = false ]; then
      echo "[uninstall] Commit or copy them first, or rerun with --force to delete them anyway." >&2
      exit 1
    fi
  fi
  if [ "$DRY_RUN" = true ]; then
    echo "[dry-run] would delete .guardrails/"
    [ "$managed_pre" = false ] || echo "[dry-run] would remove managed pre-commit hook"
    [ "$unset_hooks" = false ] || echo "[dry-run] would unset core.hooksPath ($hooks)"
  else
    rm -rf .guardrails
    [ "$managed_pre" = false ] || rm -f "$pre_hook"
    [ "$unset_hooks" = false ] || git config --local --unset core.hooksPath
    echo "[uninstall] Deleted .guardrails/."
    [ "$managed_pre" = false ] || echo "[uninstall] Removed managed pre-commit hook."
    [ "$unset_hooks" = false ] || echo "[uninstall] Unset core.hooksPath; Git uses its default hooks again."
  fi
  if [ "$unset_hooks" = false ] && [ -n "$hooks" ]; then
    echo "[uninstall] core.hooksPath stays at '$hooks' because another hook manager owns it."
  fi
  if [ -n "$callers" ]; then
    echo "[uninstall] These hook files still call commit-gate.sh; remove that call yourself:"
    printf '%s\n' "$callers" | sed 's/^/  /'
  fi
  echo "[uninstall] Kept for you to decide: .gitleaks.toml, linter configs, docs/spec/, and the artifacts/ line in .gitignore."
  echo "[uninstall] Nothing was committed. Review with: git status"
  [ "$DRY_RUN" = true ] || echo "[uninstall] To undo: git restore .guardrails && git config core.hooksPath .guardrails"
  exit 0
fi

GATE_ITEMS=(
  .maus/profile
  .maus/prompt-budget
  .maus/approved-suppressions.txt
  .maus/linter-exceptions
  .maus/lang-rules.sh
  .maus/policy.json
  .maus/ui-runtime.sh
  .maus/gate-version
  .maus/gate2.sha
  .maus/gate2-init.sha
  .maus/manifest.sha256
  .maus/vendored
)
TARGETS=()
for item in "${GATE_ITEMS[@]}"; do
  [ -e "$item" ] || [ -L "$item" ] && TARGETS+=("$item")
done

if [ "${#TARGETS[@]}" -eq 0 ] && [ "$managed_pre" = false ] && [ "$unset_hooks" = false ]; then
  echo "[uninstall] No .maus/ gate configuration in $ROOT; nothing to remove." >&2
  exit 1
fi

unsaved=""
if [ "${#TARGETS[@]}" -gt 0 ]; then
  unsaved=$(git -c core.quotePath=false status --porcelain --ignored -- "${TARGETS[@]}")
fi
if [ -n "$unsaved" ]; then
  echo "[uninstall] .maus/ has uncommitted or local-only gate files that Git cannot restore after deletion:"
  printf '%s\n' "$unsaved" | sed 's/^/  /'
  if [ "$FORCE" = false ] && [ "$DRY_RUN" = false ]; then
    echo "[uninstall] Commit or copy them first, or rerun with --force to delete them anyway." >&2
    exit 1
  fi
fi

exclude_file=$(git rev-parse --path-format=absolute --git-path info/exclude)
has_local_exclude=false
if [ -f "$exclude_file" ] && grep -q '^# MAUS-LOCAL-ONLY-START$' "$exclude_file" 2>/dev/null; then
  has_local_exclude=true
fi
has_gitignore_block=false
if [ -f .gitignore ] && [ ! -L .gitignore ] && grep -q '^# MAUS-START' .gitignore 2>/dev/null; then
  has_gitignore_block=true
fi

if [ "$DRY_RUN" = true ]; then
  for item in "${TARGETS[@]}"; do
    echo "[dry-run] would delete $item"
  done
  [ ! -f .maus/preferences.json ] || echo "[dry-run] would keep .maus/preferences.json"
  [ "$managed_pre" = false ] || echo "[dry-run] would remove managed pre-commit hook"
  [ "$unset_hooks" = false ] || echo "[dry-run] would unset core.hooksPath ($hooks)"
  [ "$has_local_exclude" = false ] || echo "[dry-run] would clean # MAUS-LOCAL-ONLY rules from .git/info/exclude"
  [ "$has_gitignore_block" = false ] || echo "[dry-run] would remove # MAUS-START..# MAUS-END block from .gitignore"
else
  for item in "${TARGETS[@]}"; do
    rm -rf "$item"
  done
  [ -d .maus ] && rmdir .maus 2>/dev/null || true
  [ "$managed_pre" = false ] || rm -f "$pre_hook"
  [ "$unset_hooks" = false ] || git config --local --unset core.hooksPath
  if [ "$has_local_exclude" = true ]; then
    python3 -I -B - "$exclude_file" <<'PYEOF'
from pathlib import Path
import sys
p = Path(sys.argv[1])
lines = p.read_text(encoding='utf-8').splitlines(keepends=True)
out = []
skip = False
for line in lines:
    if line.strip() == '# MAUS-LOCAL-ONLY-START':
        skip = True
        continue
    if line.strip() == '# MAUS-LOCAL-ONLY-END':
        skip = False
        continue
    if not skip:
        out.append(line)
p.write_text(''.join(out), encoding='utf-8')
PYEOF
  fi
  if [ "$has_gitignore_block" = true ]; then
    python3 -I -B - ".gitignore" <<'PYEOF'
from pathlib import Path
import sys
p = Path(sys.argv[1])
lines = p.read_text(encoding='utf-8').splitlines(keepends=True)
out = []
skip = False
for line in lines:
    s = line.strip()
    if s.startswith('# MAUS-START'):
        skip = True
        continue
    if skip and s == '# MAUS-END':
        skip = False
        continue
    if not skip:
        out.append(line)
while out and not out[-1].strip():
    out.pop()
p.write_text(''.join(out), encoding='utf-8')
PYEOF
  fi
  echo "[uninstall] Removed MAUS gate configuration from .maus/ (preserved preferences.json if present)."
  [ "$managed_pre" = false ] || echo "[uninstall] Removed managed pre-commit hook."
  [ "$unset_hooks" = false ] || echo "[uninstall] Unset core.hooksPath; Git uses its default hooks again."
  [ "$has_gitignore_block" = false ] || echo "[uninstall] Removed # MAUS-START..# MAUS-END block from .gitignore."
fi
if [ "$unset_hooks" = false ] && [ -n "$hooks" ]; then
  echo "[uninstall] core.hooksPath stays at '$hooks' because another hook manager owns it."
fi
if [ -n "$callers" ]; then
  echo "[uninstall] These hook files still invoke MAUS gate; remove that call yourself:"
  printf '%s\n' "$callers" | sed 's/^/  /'
fi
echo "[uninstall] Kept for you to decide: .maus/preferences.json, .gitleaks.toml, linter configs, docs/spec/, and artifacts/ in .gitignore."
echo "[uninstall] Nothing was committed. Review with: git status"
