#!/usr/bin/env bash
set -euo pipefail

ROOT=$(git rev-parse --show-toplevel 2>/dev/null || pwd)
cd "$ROOT"

TARGET_DIR="${UI_DIST_DIR:-}"
if [ -z "$TARGET_DIR" ]; then
  for d in dist build public .; do
    if [ -f "$d/index.html" ]; then
      TARGET_DIR="$d"
      break
    fi
  done
fi

if [ -z "$TARGET_DIR" ]; then
  echo "[ui-runtime] No index.html found; set UI_DIST_DIR or customize .guardrails/ui-runtime.sh." >&2
  exit 1
fi

RUNTIME_PY=""
for cand in \
  "${MAKEAUSEFULSLOP_HOME:-}/skills/make-a-useful-slop/tools/ui_runtime_check.py" \
  "$HOME/.gemini/config/plugins/make-a-useful-slop/skills/make-a-useful-slop/tools/ui_runtime_check.py" \
  "$HOME/.claude/skills/make-a-useful-slop/tools/ui_runtime_check.py" \
  "$HOME/.codex/skills/make-a-useful-slop/tools/ui_runtime_check.py"; do
  if [ -n "$cand" ] && [ -f "$cand" ]; then
    RUNTIME_PY="$cand"
    break
  fi
done

if [ -z "$RUNTIME_PY" ]; then
  echo "[ui-runtime] ui_runtime_check.py not found; set MAKEAUSEFULSLOP_HOME." >&2
  exit 1
fi

python3 -I -B "$RUNTIME_PY" --dir "$TARGET_DIR" --shots-dir artifacts/ui-shots --json artifacts/ui-verify.json --allow-missing-browser
