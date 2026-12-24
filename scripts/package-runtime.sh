#!/usr/bin/env bash
# Build offline install media without modifying any live gate, profile or plugin.
set -euo pipefail
root=$(cd "$(dirname "$0")/.." && pwd)
cd "$root"
dest=${1:-"$root/dist/maus"}
mkdir -p "$(dirname "$dest")"
dest="$(cd "$(dirname "$dest")" && pwd)/$(basename "$dest")"
if [ -L "$dest" ] || { [ -e "$dest" ] && { [ ! -f "$dest/maus-runtime.tar.gz" ] || [ ! -f "$dest/manifest.json" ]; }; }; then echo "Refusing to replace $dest" >&2; exit 1; fi
scripts/install-skill.sh --check-sync
stage=$(mktemp -d "$(dirname "$dest")/.maus-release.XXXXXX")
scratch=$(mktemp -d)
trap 'rm -rf "$stage" "$scratch"' EXIT
export HOME="$scratch" XDG_CONFIG_HOME="$scratch/config" MAUS_RUNTIME_HOME="$scratch/runtime" MAUS_BIN_DIR="$scratch/bin" MAUS_CONFIG_DIR="$scratch/config/maus"
python3 -IB scripts/lib/runtime.py pack "$stage"
mkdir -p "$stage/scripts/lib" "$stage/src/guardrails" "$stage/skills/make-a-useful-slop"
cp INSTALL.md LICENSE "$stage/"
cp src/guardrails/VERSION "$stage/src/guardrails/"
cp scripts/install-skill.sh "$stage/scripts/"
cp scripts/lib/{runtime,atomic_dir,launcher,runtime_bridge}.py "$stage/scripts/lib/"
(cd scripts && tar --exclude='.DS_Store' --exclude='__pycache__' --exclude='tests' -cf - ./*-plugin) | (cd "$stage/scripts" && tar -xf -)
cp -R skills/make-a-useful-slop/{SKILL.md,profiles,procedures,adapters} "$stage/skills/make-a-useful-slop/"
export MAUS_RELEASE_HOME="$dest" MAUS_PACKAGE_CODEX_DEST="$dest/plugins/codex-plugin"
for client in antigravity antigravity-official claude-plugin codex-plugin; do
  "$stage/scripts/install-skill.sh" --target "$client" --dest "$stage/plugins/$client" >/dev/null
done
python3 -IB - "$root/scripts/lib" "$stage" "$dest" <<'PY'
import sys
from pathlib import Path
sys.path.insert(0, sys.argv[1])
from atomic_dir import atomic_swap
stage, dest = map(Path, sys.argv[2:])
atomic_swap(stage, dest, dest.exists())
PY
echo "MAUS release: $dest"
