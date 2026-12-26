#!/usr/bin/env bash
set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
GUARDRAILS_SRC="$REPO/src/guardrails"
SKILL_SRC="$REPO/skills/make-a-useful-slop"
RES_DIR="$SKILL_SRC/resources"
RUNTIME="${MAUS_RUNTIME_HOME:-$HOME/.local/share/maus/runtime}"
ensure_runtime() {
  python3 -I -B "$REPO/scripts/lib/runtime.py" install "$RUNTIME"
}
MAUS_VERSION=$(tr -d '[:space:]' <"$GUARDRAILS_SRC/VERSION")

die() {
  printf '[install-skill] %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage:
  scripts/install-skill.sh --sync
  scripts/install-skill.sh --runtime-only
  scripts/install-skill.sh --check-sync
  scripts/install-skill.sh --pack-gate <dest.tar.gz> [--dry-run]
  scripts/install-skill.sh --target <antigravity|antigravity-official|antigravity-skill|claude|claude-plugin|codex|codex-plugin|all|custom> [options]

Options:
  --dest <path>           Install path (required for custom, claude-plugin and codex-plugin)
  --adapter <name>        Adapter to bundle: gemini|gemini-official|claude|codex|none (default per target)
  --upgrade               Update a managed local marketplace (claude-plugin and codex-plugin only)
  --uninstall             Remove what --target installed (refuses folders that are not MAUS installs)
  --markdown-only         Omit resources/ scripts and configs (for no-script harnesses)
  --link                  Legacy flag, installs a frozen snapshot
  --dry-run               Print planned operations without writing files
  -h, --help              Show this help message
EOF
}

check_sync() {
  if [ ! -f "$GUARDRAILS_SRC/maus-gate" ] && [ -f "$REPO/maus-runtime.tar.gz" ]; then return 0; fi
  [ -d "$RES_DIR/guardrails" ] || die "Missing $RES_DIR/guardrails. Run: scripts/install-skill.sh --sync"
  [ ! -e "$RES_DIR/.guardrails" ] || die "Legacy $RES_DIR/.guardrails present. Run: scripts/install-skill.sh --sync"
  [ -d "$RES_DIR/templates" ] || die "Missing $RES_DIR/templates. Run: scripts/install-skill.sh --sync"
  diff -rq -x '.DS_Store' -x __pycache__ "$GUARDRAILS_SRC" "$RES_DIR/guardrails" >/dev/null ||
    die "Drift between src/guardrails/ and skills/make-a-useful-slop/resources/guardrails/. Run: scripts/install-skill.sh --sync"
  diff -rq -x '.DS_Store' -x __pycache__ "$REPO/templates" "$RES_DIR/templates" >/dev/null ||
    die "Drift between templates/ and skills/make-a-useful-slop/resources/templates/. Run: scripts/install-skill.sh --sync"
}

sync_resources() {
  local stage
  mkdir -p "$SKILL_SRC"
  stage=$(mktemp -d "$SKILL_SRC/.resources-sync.XXXXXX")
  (cd "$REPO/src" && tar --exclude='.DS_Store' --exclude='__pycache__' -cf - guardrails) | (cd "$stage" && tar -xf -)
  (cd "$REPO" && tar --exclude='.DS_Store' -cf - templates) | (cd "$stage" && tar -xf -)
  rm -rf "$RES_DIR"
  mv "$stage" "$RES_DIR"
  check_sync
  printf '[install-skill] Synced src/guardrails/ and templates/ -> %s (0 diff)\n' "$RES_DIR"
}

maus_cfg_base() {
  local override="${MAUS_CONFIG_DIR:-}"
  if [ -n "$override" ]; then
    printf '%s' "$override"
  else
    printf '%s/make-a-useful-slop' "${XDG_CONFIG_HOME:-$HOME/.config}"
  fi
}

install_maus_gate_bin() {
  local gate_dir=$1 bin_dir tmp
  [ -f "$gate_dir/maus-gate" ] || return 0
  bin_dir="${MAUS_BIN_DIR:-$HOME/.local/bin}"
  mkdir -p "$bin_dir" 2>/dev/null || {
    printf '[install-skill] WARNING: cannot create %s; invoke maus-gate from %s/maus-gate.\n' "$bin_dir" "$gate_dir" >&2
    return 0
  }
  [ ! -L "$bin_dir/maus-gate" ] || rm -f "$bin_dir/maus-gate" 2>/dev/null || return 0
  tmp=$(mktemp "$bin_dir/.maus-gate.XXXXXX" 2>/dev/null) || {
    printf '[install-skill] WARNING: cannot write to %s; invoke maus-gate from %s/maus-gate.\n' "$bin_dir" "$gate_dir" >&2
    return 0
  }
  if printf '#!/usr/bin/env bash\nexec %q "$@"\n' "$gate_dir/maus-gate" >"$tmp" && chmod 755 "$tmp" && mv -f "$tmp" "$bin_dir/maus-gate"; then
    return 0
  else
    rm -f "$tmp"
    printf '[install-skill] WARNING: cannot install %s/maus-gate.\n' "$bin_dir" >&2
  fi
}

register_active_gate() {
  local gate_dir=$1 cfg tmp
  [ -f "$gate_dir/commit-gate.sh" ] && [ -f "$gate_dir/maus-gate" ] || return 0
  cfg=$(maus_cfg_base)
  mkdir -p "$cfg" 2>/dev/null || return 0
  [ ! -L "$cfg" ] && [ ! -L "$cfg/active-gate" ] && [ ! -L "$cfg/gates.list" ] || return 0
  tmp=$(mktemp "$cfg/.active-gate.XXXXXX" 2>/dev/null) || return 0
  if printf '%s\n' "$gate_dir" >"$tmp" && mv -f "$tmp" "$cfg/active-gate"; then
    :
  else
    rm -f "$tmp"
  fi
  python3 -I -B - "$cfg/gates.list" "$gate_dir" <<'PYEOF' || true
from pathlib import Path
import os, sys, tempfile
lst_path = Path(sys.argv[1])
gate_dir = sys.argv[2]
items = [gate_dir]
if lst_path.is_file() and not lst_path.is_symlink():
    for raw in lst_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line and line not in items and (Path(line) / 'commit-gate.sh').is_file():
            items.append(line)
fd, tmp_name = tempfile.mkstemp(dir=lst_path.parent, prefix='.gates.')
with os.fdopen(fd, 'w', encoding='utf-8') as fh:
    fh.write('\n'.join(items) + '\n')
os.replace(tmp_name, lst_path)
PYEOF
  install_maus_gate_bin "$gate_dir"
}

unregister_active_gate() {
  local removed=$1 cfg next_gate bin_dir
  cfg=$(maus_cfg_base)
  [ -d "$cfg" ] || return 0
  next_gate=$(python3 -I -B - "$cfg/gates.list" "$cfg/active-gate" "$removed" <<'PYEOF' || true
from pathlib import Path
import os, sys, tempfile
lst_path, active_path, removed = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3].rstrip('/')

def is_under(cand):
    c = cand.rstrip('/')
    return c == removed or c.startswith(removed + '/')

kept = []
if lst_path.is_file() and not lst_path.is_symlink():
    for raw in lst_path.read_text(encoding='utf-8', errors='replace').splitlines():
        line = raw.strip()
        if line and not is_under(line) and (Path(line) / 'commit-gate.sh').is_file() and line not in kept:
            kept.append(line)

if kept:
    fd, tmp_name = tempfile.mkstemp(dir=lst_path.parent, prefix='.gates.')
    with os.fdopen(fd, 'w', encoding='utf-8') as fh:
        fh.write('\n'.join(kept) + '\n')
    os.replace(tmp_name, lst_path)
elif lst_path.is_file() and not lst_path.is_symlink():
    lst_path.unlink(missing_ok=True)

cur_active = ''
if active_path.is_file() and not active_path.is_symlink():
    cur_active = active_path.read_text(encoding='utf-8', errors='replace').splitlines()[0].strip() if active_path.read_text(encoding='utf-8', errors='replace').strip() else ''

if not cur_active or is_under(cur_active) or not (Path(cur_active) / 'commit-gate.sh').is_file():
    if kept:
        fd, tmp_name = tempfile.mkstemp(dir=active_path.parent, prefix='.active.')
        with os.fdopen(fd, 'w', encoding='utf-8') as fh:
            fh.write(kept[0] + '\n')
        os.replace(tmp_name, active_path)
        print(kept[0])
    else:
        active_path.unlink(missing_ok=True)
        print('NONE')
else:
    print(cur_active)
PYEOF
)
  bin_dir="${MAUS_BIN_DIR:-$HOME/.local/bin}"
  if [ "$next_gate" = "NONE" ]; then
    [ -f "$bin_dir/maus-gate" ] && [ ! -L "$bin_dir/maus-gate" ] && rm -f "$bin_dir/maus-gate" 2>/dev/null || true
  elif [ -n "$next_gate" ] && [ -d "$next_gate" ]; then
    install_maus_gate_bin "$next_gate"
  fi
}

pack_gate() {
  local out=$1 stage parent
  [ -n "$out" ] || die "--pack-gate requires a destination path (e.g. maus-gate.tar.gz)"
  check_sync
  if [ "$DRY_RUN" = "true" ]; then
    printf '[dry-run] pack-gate dest=%s version=%s\n' "$out" "$MAUS_VERSION"
    return 0
  fi
  parent=$(dirname "$out")
  mkdir -p "$parent"
  stage=$(mktemp -d "$parent/.pack-gate.XXXXXX")
  trap 'rm -rf "$stage"' EXIT
  mkdir -p "$stage/guardrails" "$stage/templates"
  (cd "$GUARDRAILS_SRC" && tar --exclude='.DS_Store' --exclude='__pycache__' -cf - .) | (cd "$stage/guardrails" && tar -xf -)
  cp "$REPO/templates/.gitleaks.toml" "$stage/templates/.gitleaks.toml"
  tar -czf "$out" -C "$stage" guardrails templates
  rm -rf "$stage"
  trap - EXIT
  printf '[install-skill] Packed standalone gate archive -> %s (version %s)\n' "$out" "$MAUS_VERSION"
}

stamp_version() {
  python3 - "$1" "$MAUS_VERSION" <<'PY'
import json, sys
path, version = sys.argv[1:]
with open(path, encoding='utf-8') as handle:
    data = json.load(handle)
data = {'name': data.pop('name'), 'version': version, **data}
with open(path, 'w', encoding='utf-8') as handle:
    handle.write(json.dumps(data, indent=2, ensure_ascii=False) + '\n')
PY
}

write_plugin_json() {
  local dest=$1 name=${2:-make-a-useful-slop} desc
  if [ "$name" = "make-a-useful-slop-official" ]; then
    desc="Product critique, scope control, evidence-first review, and on-demand security gates (Official Edition, built-in subagents only; aliases: maus-o / make-a-useful-slop-official)."
  else
    desc="Product critique, scope control, evidence-first review, and on-demand security gates (Subagent Edition; aliases: maus / make-a-useful-slop)."
  fi
  cat >"$dest/plugin.json" <<EOF
{
  "name": "$name",
  "displayName": "$name",
  "description": "$desc",
  "logo": "assets/logo.png",
  "repository": "https://github.com/NazukiMio/make-a-useful-slop",
  "suggestedPrompts": [
    "Plan and cut fake requirements with 5-part product critique before writing code.",
    "Run evidence-first slop & taste review on recent changes (with security check if touching auth/money/data).",
    "Initialize lightweight standard hygiene or strict tamper/security gates for this repository."
  ]
}
EOF
  stamp_version "$dest/plugin.json"
}

write_alias_skill() {
  local dest_dir=$1 alias_name=$2 target_name=$3
  mkdir -p "$dest_dir"
  cat >"$dest_dir/SKILL.md" <<EOF
---
name: $alias_name
description: Short alias for $target_name — invoke $target_name for planning, coding, reviewing, or gating under MakeAUsefulSlop. Not for one-shot jobs unless the user asks for MAUS, a review or an audit.
---
Immediately read and follow \`../$target_name/SKILL.md\` in this plugin directory for the user's request.
EOF
}

write_shortcut_skills() {
  local skills_root=$1 prefix=$2 target_name=$3 include_studio=${4:-false}
  local shortcut_mark=${5:-/}
  local d

  d="$skills_root/${prefix}-new-style"
  mkdir -p "$d"
  cat >"$d/SKILL.md" <<EOF
---
name: ${prefix}-new-style
description: Extract a URL, screenshot, design file, or local UI into a reusable MAUS personal style card — works standalone without a target repo.
---
# ${shortcut_mark}${prefix}-new-style

1. Immediately read \`../$target_name/procedures/frontend-extract.md\` inside this plugin directory (never search the user's target workspace for \`frontend-extract.md\`).
2. **Standalone by default**: Do NOT require a git repository, target project, or \`.maus/policy.json\`. Run directly in an empty or scratch conversation.
3. **Board-first vs. lightweight routing**: If a write-capable design board (Figma, Penpot, Pencil, Stitch) is connected and \`extraction_mode\` is not \`maus_light\`, default to reproducing a **private template** (layout skeleton, variables, components — never raster illustrations) in that board first and pulling tokens back to MAUS with \`design_library_ref\`, while letting the user pick **"不做画板版本，制作简单的 MAUS 版"** anytime. For sync-from-board requests, read directly from \`design_library_ref.location\` and update in-place keeping the same \`id\`.
4. Produce the six-piece pack from section 4 of that procedure: manifest fields (\`plain_summary\`, \`color_rationale\`, \`copy_voice\`, \`not_for\`, \`anti_slop\`, tags), \`DESIGN.md\`, \`theme.css\` (light + \`[data-theme="dark"]\`, contrast-checked), a self-contained \`specimen.html\` (inline \`<style>\` only, NO \`<link rel="stylesheet">\`, with \`<section data-slide="showcase">\` for a 1024×1024 stage), and \`art.svg\` + \`art-dark.svg\` square abstract covers. Default \`name\` to \`<Case Name> Reproducted\` when reproducing a reference case unless the user gives a name.
5. Save directly via MCP tool \`save_style_pack\` (with \`art_svg\`/\`art_dark_svg\`, plus \`design_library_ref\` when a private board template was created; zero sandbox prompts), or fallback to \`python3 \${MAUS_RUNTIME_HOME:-\$HOME/.local/share/maus/runtime}/tools/ui_taste.py save-dossier --art ... --art-dark ...\` into \`\${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/ui-taste/packs/<id>/\`.
6. Before saying done, run the procedure's render check: specimen and both covers viewed in a real browser, nothing colliding with the gallery's tag and name corners.
EOF

  d="$skills_root/${prefix}-onboarding"
  mkdir -p "$d"
  cat >"$d/SKILL.md" <<EOF
---
name: ${prefix}-onboarding
description: Register the current repository into MAUS Studio and configure Light, Standard, or Strict guardrails.
---
# ${shortcut_mark}${prefix}-onboarding

1. If an active workspace exists, register and open it for the user via \`open_maus_studio\` (when available) or record the repository root in \`\${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/projects.json\`.
2. Immediately read and follow \`../$target_name/procedures/onboarding.md\` inside this plugin directory (never search the workspace for plugin procedures).
EOF

  d="$skills_root/${prefix}-upgrade"
  mkdir -p "$d"
  cat >"$d/SKILL.md" <<EOF
---
name: ${prefix}-upgrade
description: Upgrade an older MAUS repository (legacy .guardrails/ or outdated hook/gate/CI) to the decoupled .maus/ layout with preview-first confirmation.
---
# ${shortcut_mark}${prefix}-upgrade

1. Immediately read and follow \`../$target_name/procedures/upgrade.md\` inside this plugin directory (never search the workspace for \`upgrade.md\`).
2. Always run read-only inspection (\`maus-gate migrate --dry-run\` plus hook/CI status) and get 1 user confirmation before changing repository files; never auto-commit unrelated edits.
EOF

  d="$skills_root/${prefix}-tools"
  mkdir -p "$d"
  cat >"$d/SKILL.md" <<EOF
---
name: ${prefix}-tools
description: Connect or register external design tools (Figma, Stitch) or memory plugins (e.g. ValiseMemo) into MAUS without editing repo configs.
---
# ${shortcut_mark}${prefix}-tools

1. **Standalone by default**: Works with or without a target project.
2. Connect or register external tools as zero-secret JSON descriptors under \`\${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/tools/<tool-id>.json\` (strictly forbid API keys, tokens, cookies, or passwords).
3. If the user is connecting a memory plugin for "My Spokesperson" (\`category: "memory"\`), read \`../$target_name/procedures/spokesperson.md\` inside this plugin directory for capabilities (\`maus-spokesperson-read\`, \`maus-spokesperson-write\`) and namespaces (\`maus:global\`, \`maus:project:<repo>\`).
EOF

  d="$skills_root/${prefix}-critique"
  mkdir -p "$d"
  cat >"$d/SKILL.md" <<EOF
---
name: ${prefix}-critique
description: Audit repository direction, scope creep, and UI or architecture bloat before coding or expanding features.
---
# ${shortcut_mark}${prefix}-critique

1. Immediately read and follow \`../$target_name/procedures/product-critique.md\` section 3 ("Existing Project Audit") inside this plugin directory (explicit critique invocation counts as consent; do not re-ask).
2. Inspect \`docs/spec/01-scope.md\` (if present), actual entry points, and recent changes to separate real user needs from over-engineered additions or dead stubs. Look outside for existing alternatives (\`../$target_name/procedures/research.md\`), answer the product questions, and record the score (\`../$target_name/procedures/product-score.md\`).
3. Present at most 3 plain-language Decisions with recommended options; never delete or rewrite code before the user confirms.
EOF

  if [ "$include_studio" = "true" ]; then
    d="$skills_root/${prefix}-studio"
    mkdir -p "$d"
    cat >"$d/SKILL.md" <<EOF
---
name: ${prefix}-studio
description: Bind the current conversation workspace into MAUS Studio and open the interactive panel.
---
# /${prefix}-studio

Call \`open_maus_studio\` immediately and pass the current repository/workspace absolute path as \`workspace_path\` when inside a workspace (or \`{}\` otherwise) so this conversation's project is bound and remembered in MAUS Studio.
EOF
  fi
}

rebrand_official_skill() {
  python3 - "$1/SKILL.md" <<'PY'
import sys
from pathlib import Path

path = Path(sys.argv[1])
text = path.read_text(encoding='utf-8')
text = text.replace('name: make-a-useful-slop\n', 'name: make-a-useful-slop-official\n', 1)
text = text.replace('(short alias: maus)', '(short alias: maus-o)', 1)
path.write_text(text, encoding='utf-8')
PY
}

write_official_hooks_json() {
  python3 - "$1" "$2" <<'PY'
import json, sys
from pathlib import Path

src = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
renamed = {k.replace('maus-', 'maus-official-', 1): v for k, v in src.items()}
Path(sys.argv[2]).write_text(json.dumps(renamed, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
PY
}

# Only the stdio entry point and host-specific integration belong in a plugin.
copy_studio() {
  local harness_dir="$1" out_dir="$2"
  cp "$REPO/scripts/lib/runtime_bridge.py" "$out_dir/../runtime_bridge.py"
  if [ -f "$REPO/maus-runtime.tar.gz" ]; then
    python3 -IB - "$REPO" "$out_dir/../runtime_bridge.py" "${MAUS_RELEASE_HOME:-$REPO}" <<'PYEOF'
import hashlib, json, sys
from pathlib import Path
base, bridge, release = map(Path, sys.argv[1:])
manifest = json.loads((base / 'manifest.json').read_text())
files = ['scripts/install-skill.sh', 'scripts/lib/runtime.py', 'scripts/lib/atomic_dir.py', 'manifest.json']
pins = {name: hashlib.sha256((base / name).read_bytes()).hexdigest() for name in files}
meta = {'path': str(release), 'pins': pins, 'created': manifest['created'], 'build': manifest['build']}
bridge.write_text(bridge.read_text().replace('RELEASE = None', 'RELEASE = ' + repr(meta)))
PYEOF
  fi
  cp "$REPO/scripts/lib/launcher.py" "$out_dir/maus_mcp_server.py"
  if [ -f "$harness_dir/mcp/host_adapter.py" ]; then
    cp "$harness_dir/mcp/host_adapter.py" "$out_dir/"
  fi
}

write_official_mcp_config() {
  python3 - "$1" "$2" <<'PY'
import json, sys
from pathlib import Path

src = json.loads(Path(sys.argv[1]).read_text(encoding='utf-8'))
studio = src.get('mcpServers', {}).get('studio', {})
args = studio.get('args', [])
for i, item in enumerate(args):
    if item == 'MAUS Studio':
        args[i] = 'MAUS Studio (Official)'
Path(sys.argv[2]).write_text(json.dumps(src, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
PY
}

copy_filtered_skill() {
  local dest_skill=$1 adapter=$2 md_only=$3
  mkdir -p "$dest_skill"
  (cd "$SKILL_SRC" && tar --exclude='.DS_Store' -cf - SKILL.md profiles procedures) | (cd "$dest_skill" && tar -xf -)
  if [ "$adapter" != "none" ]; then
    [ -f "$SKILL_SRC/adapters/$adapter.md" ] || die "Unknown adapter: $adapter"
    mkdir -p "$dest_skill/adapters"
    cp "$SKILL_SRC/adapters/$adapter.md" "$dest_skill/adapters/$adapter.md"
  fi
  if [ "$md_only" != "true" ]; then
    python3 -IB - "$dest_skill" <<'PYEOF'
from pathlib import Path
import sys
home = '${MAUS_RUNTIME_HOME:-$HOME/.local/share/maus/runtime}'
for path in Path(sys.argv[1]).rglob('*.md'):
    text = path.read_text().replace('<skill-dir>/tools/', home + '/tools/')
    text = text.replace('resources/templates/', home + '/templates/').replace('`resources/` inside this skill dir', '`' + home + '/`')
    path.write_text(text)
PYEOF
  fi
}

package_codex_plugin() (
  local dest=$1 stage plugin_dir source_dir="$REPO/scripts/codex-plugin" operation=install
  [ -n "$dest" ] || die "--dest is required when --target codex-plugin"
  [ -z "$ADAPTER" ] && [ "$MD_ONLY" = false ] && [ "$LINK_MODE" = false ] ||
    die "codex-plugin packages a complete Codex snapshot. Use --dest with optional --upgrade and --dry-run."
  if [ "$UPGRADE" = true ]; then operation=upgrade; fi
  dest=$(python3 "$source_dir/package_marketplace.py" prepare "$dest" "$UPGRADE" && printf '.')
  dest=${dest%.}
  check_sync
  local codex_home="${CODEX_HOME:-$HOME/.codex}" loose_skill
  for loose_skill in "$codex_home/skills/make-a-useful-slop" "$HOME/.agents/skills/make-a-useful-slop"; do
    if [ -e "$loose_skill" ] || [ -L "$loose_skill" ]; then
      printf '[install-skill] WARNING: standalone Skill at %s may shadow the Codex plugin toggle.\n' "$loose_skill" >&2
    fi
  done
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] target=codex-plugin operation=%s dest=%s\n' "$operation" "$dest"
    return
  fi

  local parent=${dest%/*}
  parent=${parent:-/}
  mkdir -p "$parent"
  stage=$(mktemp -d "$parent/.makeausefulslop-marketplace.XXXXXX")
  trap 'rm -rf "$stage"' EXIT
  plugin_dir="$stage/make-a-useful-slop"
  mkdir -p "$stage/.agents/plugins" "$plugin_dir/.codex-plugin" "$plugin_dir/mcp"
  cp "$source_dir/marketplace.json" "$stage/.agents/plugins/marketplace.json"
  cp "$source_dir/plugin.json" "$plugin_dir/.codex-plugin/plugin.json"
  stamp_version "$plugin_dir/.codex-plugin/plugin.json"
  copy_studio "$source_dir" "$plugin_dir/mcp"
  python3 -I -B - "$plugin_dir/.mcp.json" "${MAUS_PACKAGE_CODEX_DEST:-$dest}/make-a-useful-slop/mcp/maus_mcp_server.py" <<'PY'
import json, sys
from pathlib import Path
Path(sys.argv[1]).write_text(json.dumps({
    'mcpServers': {
        'studio': {
            'command': 'python3',
            'args': ['-B', sys.argv[2], '--title', 'MAUS Studio'],
        },
    },
}, indent=2) + '\n', encoding='utf-8')
PY
  cp -R "$source_dir/hooks" "$plugin_dir/hooks"
  copy_filtered_skill "$plugin_dir/skills/make-a-useful-slop" codex false
  write_alias_skill "$plugin_dir/skills/maus" maus make-a-useful-slop
  write_shortcut_skills "$plugin_dir/skills" maus make-a-useful-slop false '$'
  cp -R "$source_dir/skills/." "$plugin_dir/skills/"
  ensure_runtime
  python3 "$source_dir/package_marketplace.py" publish "$dest" "$UPGRADE" "$stage"
  register_active_gate "$RUNTIME/guardrails"
  if [ "$UPGRADE" = true ]; then
    printf '[install-skill] Upgraded Codex marketplace source -> %s\n' "$dest"
    printf '[install-skill] Refresh the installed copy in Codex when ready. Then start a new chat and review Hook trust again in /hooks or Settings > Hooks.\n'
  else
    printf '[install-skill] Packaged Codex marketplace -> %s\n' "$dest"
  fi
)

package_claude_plugin() (
  local dest=$1 source_dir="$REPO/scripts/claude-plugin" checked operation=install stage plugin_dir
  [ -n "$dest" ] || die "--dest is required when --target claude-plugin"
  [ -z "$ADAPTER" ] && [ "$MD_ONLY" = false ] && [ "$LINK_MODE" = false ] ||
    die "claude-plugin packages a complete Claude Code snapshot. Use --dest with optional --upgrade and --dry-run."
  if [ "$UPGRADE" = true ]; then operation=upgrade; fi
  checked=$(python3 "$source_dir/package.py" check "$dest" "$UPGRADE")
  dest=${checked#*$'\n'}
  check_sync
  local loose_skill="${CLAUDE_CONFIG_DIR:-$HOME/.claude}/skills/make-a-useful-slop"
  if [ -e "$loose_skill" ] || [ -L "$loose_skill" ]; then
    printf '[install-skill] WARNING: standalone Skill at %s also loads in Claude Code; remove it to use only the plugin copy.\n' "$loose_skill" >&2
  fi
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] target=claude-plugin operation=%s dest=%s\n' "$operation" "$dest"
    return
  fi

  mkdir -p "${dest%/*}"
  stage=$(mktemp -d "${dest%/*}/.makeausefulslop-claude.XXXXXX")
  trap 'rm -rf "$stage"' EXIT
  plugin_dir="$stage/make-a-useful-slop"
  mkdir -p "$stage/.claude-plugin" "$plugin_dir/.claude-plugin" "$plugin_dir/hooks" "$plugin_dir/agents" "$plugin_dir/mcp"
  cp "$source_dir/marketplace.json" "$stage/.claude-plugin/marketplace.json"
  cp "$source_dir/plugin.json" "$plugin_dir/.claude-plugin/plugin.json"
  stamp_version "$plugin_dir/.claude-plugin/plugin.json"
  cp "$source_dir/.mcp.json" "$plugin_dir/.mcp.json"
  copy_studio "$source_dir" "$plugin_dir/mcp"
  cp "$source_dir/hooks/hooks.json" "$source_dir/hooks/maus_hook.py" "$source_dir/hooks/register.jsx" "$plugin_dir/hooks/"
  cp "$source_dir/agents/maus-reviewer.md" "$plugin_dir/agents/maus-reviewer.md"
  copy_filtered_skill "$plugin_dir/skills/make-a-useful-slop" claude false
  write_alias_skill "$plugin_dir/skills/maus" maus make-a-useful-slop
  write_shortcut_skills "$plugin_dir/skills" maus make-a-useful-slop true
  ensure_runtime
  python3 "$source_dir/package.py" publish "$dest" "$UPGRADE" "$stage"
  register_active_gate "$RUNTIME/guardrails"
  if [ "$UPGRADE" = true ]; then
    printf '[install-skill] Upgraded Claude marketplace source -> %s\n' "$dest"
    printf '[install-skill] Claude Code reads this folder directly. Start a new session to load it (after /reload-plugins alone, reconnect studio under /mcp).\n'
  else
    printf '[install-skill] Packaged Claude marketplace -> %s\n' "$dest"
    printf '[install-skill] Install it with: claude plugin marketplace add "%s" && claude plugin install make-a-useful-slop@make-a-useful-slop-local\n' "$dest"
  fi
)

replaceable_dest() {
  local dest=$1 target=$2 real repo listing
  [ -L "$dest" ] || [ ! -e "$dest" ] && return 0
  [ -d "$dest" ] && [ ! -e "$dest/.git" ] || return 1
  real=$(cd "$dest" && pwd -P) && repo=$(cd "$REPO" && pwd -P) || return 1
  case "$real/" in "$repo/"*) return 1 ;; esac
  case "$repo/" in "$real/"*) return 1 ;; esac
  listing=$(ls -A "$dest") || return 1
  [ -z "$listing" ] && return 0
  if [ "$target" = "antigravity" ]; then
    grep -qs '"name": "make-a-useful-slop"' "$dest/plugin.json"
  elif [ "$target" = "antigravity-official" ]; then
    grep -qs '"name": "make-a-useful-slop-official"' "$dest/plugin.json"
  else
    grep -qs '^name: make-a-useful-slop$' "$dest/SKILL.md"
  fi
}

atomic_swap() {
  local stage=$1 dest=$2 backup=""
  if [ -L "$dest" ]; then
    rm -f "$dest"
  elif [ -e "$dest" ]; then
    backup="${dest}.prev.$$"
    rm -rf "$backup"
    mv "$dest" "$backup"
  fi
  if mv "$stage" "$dest"; then
    [ -z "$backup" ] || rm -rf "$backup"
  else
    [ -z "$backup" ] || mv "$backup" "$dest"
    return 1
  fi
}

target_dest() {
  local dest
  case "$1" in
    antigravity) dest="${2:-${HOME}/.gemini/config/plugins/make-a-useful-slop}" ;;
    antigravity-official) dest="${2:-${HOME}/.gemini/config/plugins/make-a-useful-slop-official}" ;;
    antigravity-skill) dest="${2:-${HOME}/.gemini/config/skills/make-a-useful-slop}" ;;
    claude) dest="${2:-${HOME}/.claude/skills/make-a-useful-slop}" ;;
    codex) dest="${2:-${HOME}/.codex/skills/make-a-useful-slop}" ;;
    custom)
      [ -n "$2" ] || die "--dest is required when --target custom"
      dest=$2
      ;;
    *) die "Unknown target '$1' (expected antigravity|antigravity-official|antigravity-skill|claude|claude-plugin|codex|codex-plugin|all|custom)" ;;
  esac
  while [ "${#dest}" -gt 1 ] && [ "${dest%/}" != "$dest" ]; do dest=${dest%/}; done
  printf '%s' "$dest"
}

uninstall_one() {
  local target=$1 dest
  dest=$(target_dest "$target" "$2")
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    printf '[install-skill] Nothing installed at %s (%s).\n' "$dest" "$target"
    return 0
  fi
  replaceable_dest "$dest" "$target" ||
    die "$dest is not a MakeAUsefulSlop install (or is a git checkout / the source repo); refusing to remove it."
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] would remove %s (%s)\n' "$dest" "$target"
    return 0
  fi
  rm -rf "$dest"
  unregister_active_gate "$dest"
  printf '[install-skill] Removed (%s) %s\n' "$target" "$dest"
}

uninstall_claude_plugin() {
  local dest=$1
  [ -n "$dest" ] || die "--dest is required when --target claude-plugin"
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    printf '[install-skill] Nothing installed at %s (claude-plugin).\n' "$dest"
    return 0
  fi
  dest=$(python3 "$REPO/scripts/claude-plugin/package.py" check "$dest" true)
  dest=${dest#*$'\n'}
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] would remove Claude marketplace %s\n' "$dest"
    return 0
  fi
  rm -rf "$dest"
  unregister_active_gate "$dest"
  printf '[install-skill] Removed Claude marketplace %s\n' "$dest"
  printf '[install-skill] Also unregister it in Claude Code: claude plugin uninstall make-a-useful-slop@make-a-useful-slop-local && claude plugin marketplace remove make-a-useful-slop-local\n'
}

uninstall_codex_plugin() {
  local dest=$1
  [ -n "$dest" ] || die "--dest is required when --target codex-plugin"
  if [ ! -e "$dest" ] && [ ! -L "$dest" ]; then
    printf '[install-skill] Nothing installed at %s (codex-plugin).\n' "$dest"
    return 0
  fi
  python3 "$REPO/scripts/codex-plugin/package_marketplace.py" remove "$dest" "$DRY_RUN"
  [ "$DRY_RUN" = true ] || unregister_active_gate "$dest"
  [ "$DRY_RUN" = true ] ||
    printf '[install-skill] Also turn off or remove make-a-useful-slop and the make-a-useful-slop-local marketplace in Codex (its plugin settings or config.toml).\n'
}

install_one() {
  local target=$1 dest_override=$2 adapter_override=$3 md_only=$4 link_mode=$5 dry_run=$6
  local dest adapter
  dest=$(target_dest "$target" "$dest_override")
  case "$target" in
    antigravity | antigravity-skill) adapter="${adapter_override:-gemini}" ;;
    antigravity-official) adapter="${adapter_override:-gemini-official}" ;;
    claude) adapter="${adapter_override:-claude}" ;;
    codex) adapter="${adapter_override:-codex}" ;;
    *) adapter="${adapter_override:-none}" ;;
  esac

  case "$adapter" in
    gemini | gemini-official | claude | codex | none) ;;
    *) die "Unknown adapter '$adapter' (expected gemini|gemini-official|claude|codex|none)" ;;
  esac

  if [ "$md_only" != "true" ]; then
    check_sync
  fi

  replaceable_dest "$dest" "$target" ||
    die "$dest exists and is not a MakeAUsefulSlop install (or is a git checkout / the source repo); refusing to replace it. Pick an empty or new destination, or move that folder away first."

  if { [ "$target" = "antigravity" ] || [ "$target" = "antigravity-official" ]; } && [ -e "${HOME}/.gemini/config/skills/make-a-useful-slop" ]; then
    printf '[install-skill] WARNING: loose skill exists at %s/.gemini/config/skills/make-a-useful-slop and may shadow UI plugin toggle.\n' "$HOME" >&2
  fi

  if [ "$link_mode" = "true" ]; then
    link_mode=false
    printf '[install-skill] Legacy --link now installs a frozen snapshot.\n' >&2
  fi

  if [ "$dry_run" = "true" ]; then
    printf '[dry-run] target=%s dest=%s adapter=%s markdown_only=%s link=%s\n' \
      "$target" "$dest" "$adapter" "$md_only" "$link_mode"
    return 0
  fi

  mkdir -p "$(dirname "$dest")"
  local stage
  stage=$(mktemp -d "$(dirname "$dest")/.makeausefulslop-install.XXXXXX")
  trap 'rm -rf "${stage:-}"' RETURN

  if [ "$target" = "antigravity" ]; then
    write_plugin_json "$stage" make-a-useful-slop
    local agy_src="$REPO/scripts/antigravity-plugin"
    mkdir -p "$stage/assets"
    cp "$agy_src/assets/logo.png" "$stage/assets/logo.png"
    if [ "$md_only" != "true" ]; then
      cp "$agy_src/hooks.json" "$stage/hooks.json"
      mkdir -p "$stage/hooks" "$stage/agents"
      cp "$agy_src/hooks/maus_hook.py" "$stage/hooks/maus_hook.py"
      cp "$agy_src/agents/maus-reviewer.md" "$stage/agents/maus-reviewer.md"
      cp "$agy_src/mcp_config.json" "$stage/mcp_config.json"
      mkdir -p "$stage/mcp"
      copy_studio "$agy_src" "$stage/mcp"
    fi
    copy_filtered_skill "$stage/skills/make-a-useful-slop" "$adapter" "$md_only"
    write_alias_skill "$stage/skills/maus" maus make-a-useful-slop
    write_shortcut_skills "$stage/skills" maus make-a-useful-slop true
  elif [ "$target" = "antigravity-official" ]; then
    write_plugin_json "$stage" make-a-useful-slop-official
    local agy_src="$REPO/scripts/antigravity-plugin"
    mkdir -p "$stage/assets"
    cp "$agy_src/assets/logo-official.png" "$stage/assets/logo.png"
    if [ "$md_only" != "true" ]; then
      write_official_hooks_json "$agy_src/hooks.json" "$stage/hooks.json"
      mkdir -p "$stage/hooks"
      cp "$agy_src/hooks/maus_hook.py" "$stage/hooks/maus_hook.py"
      write_official_mcp_config "$agy_src/mcp_config.json" "$stage/mcp_config.json"
      mkdir -p "$stage/mcp"
      copy_studio "$agy_src" "$stage/mcp"
    fi
    copy_filtered_skill "$stage/skills/make-a-useful-slop-official" "$adapter" "$md_only"
    rebrand_official_skill "$stage/skills/make-a-useful-slop-official"
    write_alias_skill "$stage/skills/maus-o" maus-o make-a-useful-slop-official
    write_shortcut_skills "$stage/skills" maus-o make-a-useful-slop-official true
  else
    copy_filtered_skill "$stage" "$adapter" "$md_only"
  fi

  if [ "$md_only" != true ]; then ensure_runtime; fi
  atomic_swap "$stage" "$dest"
  trap - RETURN
  if [ "$md_only" != "true" ] && [ "$target" != "custom" ]; then
    register_active_gate "$RUNTIME/guardrails"
  fi
  printf '[install-skill] Installed (%s) -> %s [adapter=%s, markdown_only=%s, link=%s]\n' \
    "$target" "$dest" "$adapter" "$md_only" "$link_mode"
  if [ "$md_only" = "true" ]; then
    printf '[install-skill] Set MAKEAUSEFULSLOP_HOME=%s in your environment for bootstrap/forger fallback.\n' "$REPO"
  fi
}

MODE=""
TARGET=""
DEST=""
ADAPTER=""
MD_ONLY="false"
LINK_MODE="false"
DRY_RUN="false"
UPGRADE="false"
UNINSTALL="false"
PACK_DEST=""

while [ "$#" -gt 0 ]; do
  case "$1" in
    --runtime-only)
      [ -z "$MODE" ] || die "Conflicting mode flags"
      shift
      MODE=runtime-only
      ;;
    --sync)
      [ -z "$MODE" ] || die "Conflicting mode flags"
      MODE="sync"
      shift
      ;;
    --check-sync)
      [ -z "$MODE" ] || die "Conflicting mode flags"
      MODE="check-sync"
      shift
      ;;
    --pack-gate)
      [ "$#" -ge 2 ] || die "--pack-gate requires a destination path"
      [ -z "$MODE" ] || die "Conflicting mode flags"
      MODE="pack-gate"
      PACK_DEST="$2"
      shift 2
      ;;
    --target)
      [ "$#" -ge 2 ] || die "--target requires a value"
      [ -z "$MODE" ] || [ "$MODE" = "install" ] || die "Conflicting mode flags"
      MODE="install"
      TARGET="$2"
      shift 2
      ;;
    --dest)
      [ "$#" -ge 2 ] || die "--dest requires a value"
      DEST="$2"
      shift 2
      ;;
    --adapter)
      [ "$#" -ge 2 ] || die "--adapter requires a value"
      ADAPTER="$2"
      shift 2
      ;;
    --markdown-only)
      MD_ONLY="true"
      shift
      ;;
    --link)
      LINK_MODE="true"
      shift
      ;;
    --dry-run)
      DRY_RUN="true"
      shift
      ;;
    --upgrade)
      UPGRADE="true"
      shift
      ;;
    --uninstall)
      UNINSTALL="true"
      shift
      ;;
    -h | --help)
      usage
      exit 0
      ;;
    *)
      die "Unknown argument: $1"
      ;;
  esac
done

if [ "$UPGRADE" = "true" ] && { [ "$MODE" != "install" ] || { [ "$TARGET" != "codex-plugin" ] && [ "$TARGET" != "claude-plugin" ]; }; }; then
  die "--upgrade is only supported with --target claude-plugin or codex-plugin"
fi

case "$MODE" in
  runtime-only)
    if [ "$DRY_RUN" = true ]; then echo "[dry-run] runtime=$RUNTIME"; exit 0; fi
    check_sync
    ensure_runtime
    register_active_gate "$RUNTIME/guardrails"
    ;;
  sync)
    sync_resources
    ;;
  check-sync)
    check_sync
    printf '[install-skill] resources/ is in sync (0 diff).\n'
    ;;
  pack-gate)
    pack_gate "$PACK_DEST"
    ;;
  install)
    if [ "$UNINSTALL" = "true" ]; then
      [ "$UPGRADE$MD_ONLY$LINK_MODE" = falsefalsefalse ] && [ -z "$ADAPTER" ] ||
        die "--uninstall only combines with --target, --dest and --dry-run"
      case "$TARGET" in
        claude-plugin) uninstall_claude_plugin "$DEST" ;;
        codex-plugin) uninstall_codex_plugin "$DEST" ;;
        all)
          [ -z "$DEST" ] || die "--dest cannot be combined with --target all"
          for t in antigravity claude codex; do uninstall_one "$t" ""; done
          ;;
        *) uninstall_one "$TARGET" "$DEST" ;;
      esac
      exit 0
    fi
    if [ "$MD_ONLY" = "true" ] && [ "$LINK_MODE" = "true" ]; then
      die "--markdown-only cannot be combined with --link"
    fi
    if [ "$TARGET" = "claude-plugin" ]; then
      package_claude_plugin "$DEST"
    elif [ "$TARGET" = "codex-plugin" ]; then
      package_codex_plugin "$DEST"
    elif [ "$TARGET" = "all" ]; then
      [ -z "$DEST" ] || die "--dest cannot be combined with --target all"
      [ -z "$ADAPTER" ] || die "--adapter cannot be combined with --target all"
      for t in antigravity claude codex; do
        install_one "$t" "" "" "$MD_ONLY" "$LINK_MODE" "$DRY_RUN"
      done
    else
      install_one "$TARGET" "$DEST" "$ADAPTER" "$MD_ONLY" "$LINK_MODE" "$DRY_RUN"
    fi
    ;;
  *)
    usage >&2
    exit 1
    ;;
esac
