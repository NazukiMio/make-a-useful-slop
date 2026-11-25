#!/usr/bin/env bash
set -euo pipefail

REPO=$(cd "$(dirname "$0")/.." && pwd)
SKILL_SRC="$REPO/skills/make-a-useful-slop"
RES_DIR="$SKILL_SRC/resources"

die() {
  printf '[install-skill] %s\n' "$*" >&2
  exit 1
}

usage() {
  cat <<'EOF'
Usage:
  scripts/install-skill.sh --sync
  scripts/install-skill.sh --check-sync
  scripts/install-skill.sh --target <antigravity|antigravity-skill|claude|codex|codex-plugin|all|custom> [options]

Options:
  --dest <path>       Install path (required for custom and codex-plugin)
  --adapter <name>    Adapter to bundle: gemini|claude|codex|none (default per target)
  --markdown-only     Omit resources/ scripts and configs (for no-script harnesses)
  --link              Symlink skill instead of copying snapshot (disables frozen v(N) judge)
  --dry-run           Print planned operations without writing files
  -h, --help          Show this help message
EOF
}

check_sync() {
  [ -d "$RES_DIR/.guardrails" ] || die "Missing $RES_DIR/.guardrails. Run: scripts/install-skill.sh --sync"
  [ -d "$RES_DIR/templates" ] || die "Missing $RES_DIR/templates. Run: scripts/install-skill.sh --sync"
  diff -rq -x '.DS_Store' "$REPO/.guardrails" "$RES_DIR/.guardrails" >/dev/null ||
    die "Drift between .guardrails/ and skills/make-a-useful-slop/resources/.guardrails/. Run: scripts/install-skill.sh --sync"
  diff -rq -x '.DS_Store' "$REPO/templates" "$RES_DIR/templates" >/dev/null ||
    die "Drift between templates/ and skills/make-a-useful-slop/resources/templates/. Run: scripts/install-skill.sh --sync"
}

sync_resources() {
  local stage
  mkdir -p "$SKILL_SRC"
  stage=$(mktemp -d "$SKILL_SRC/.resources-sync.XXXXXX")
  (cd "$REPO" && tar --exclude='.DS_Store' -cf - .guardrails templates) | (cd "$stage" && tar -xf -)
  rm -rf "$RES_DIR"
  mv "$stage" "$RES_DIR"
  check_sync
  printf '[install-skill] Synced .guardrails/ and templates/ -> %s (0 diff)\n' "$RES_DIR"
}

write_plugin_json() {
  cat >"$1/plugin.json" <<'EOF'
{
  "name": "make-a-useful-slop",
  "displayName": "MakeAUsefulSlop",
  "version": "5.0.0",
  "description": "Product critique, anti-ADHD scope control, evidence-first slop & taste review, and on-demand security gates for AI coding agents.",
  "repository": "https://github.com/NazukiMio/make-a-useful-slop",
  "suggestedPrompts": [
    "Plan and cut fake requirements with 5-part product critique before writing code.",
    "Run evidence-first slop & taste review on recent changes (with security check if touching auth/money/data).",
    "Initialize lightweight standard hygiene or strict tamper/security gates for this repository."
  ]
}
EOF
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
    (cd "$SKILL_SRC" && tar --exclude='.DS_Store' -cf - resources) | (cd "$dest_skill" && tar -xf -)
  fi
}

package_codex_plugin() (
  local dest=$1 stage plugin_dir source_dir="$REPO/scripts/codex-plugin"
  [ -n "$dest" ] || die "--dest is required when --target codex-plugin"
  [ -z "$ADAPTER" ] && [ "$MD_ONLY" = false ] && [ "$LINK_MODE" = false ] ||
    die "codex-plugin packages a complete Codex snapshot. Use only --dest and optional --dry-run."
  dest=${dest%/}
  [ -n "$dest" ] || die "Invalid Codex marketplace destination"
  [ ! -e "$dest" ] && [ ! -L "$dest" ] || die "Codex marketplace destination already exists: $dest"
  check_sync
  if [ "$DRY_RUN" = true ]; then
    printf '[dry-run] target=codex-plugin dest=%s\n' "$dest"
    return
  fi

  mkdir -p "$(dirname "$dest")"
  stage=$(mktemp -d "$(dirname "$dest")/.makeausefulslop-marketplace.XXXXXX")
  trap 'rm -rf "$stage"' EXIT
  plugin_dir="$stage/make-a-useful-slop"
  mkdir -p "$stage/.agents/plugins" "$plugin_dir/.codex-plugin"
  cp "$source_dir/marketplace.json" "$stage/.agents/plugins/marketplace.json"
  cp "$source_dir/plugin.json" "$plugin_dir/.codex-plugin/plugin.json"
  cp -R "$source_dir/hooks" "$plugin_dir/hooks"
  copy_filtered_skill "$plugin_dir/skills/make-a-useful-slop" codex false
  mv "$stage" "$dest"
  printf '[install-skill] Packaged Codex marketplace -> %s\n' "$dest"
)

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

install_one() {
  local target=$1 dest_override=$2 adapter_override=$3 md_only=$4 link_mode=$5 dry_run=$6
  local dest adapter
  case "$target" in
    antigravity)
      dest="${dest_override:-${HOME}/.gemini/config/plugins/make-a-useful-slop}"
      adapter="${adapter_override:-gemini}"
      ;;
    antigravity-skill)
      dest="${dest_override:-${HOME}/.gemini/config/skills/make-a-useful-slop}"
      adapter="${adapter_override:-gemini}"
      ;;
    claude)
      dest="${dest_override:-${HOME}/.claude/skills/make-a-useful-slop}"
      adapter="${adapter_override:-claude}"
      ;;
    codex)
      dest="${dest_override:-${HOME}/.codex/skills/make-a-useful-slop}"
      adapter="${adapter_override:-codex}"
      ;;
    custom)
      [ -n "$dest_override" ] || die "--dest is required when --target custom"
      dest="$dest_override"
      adapter="${adapter_override:-none}"
      ;;
    *)
      die "Unknown target '$target' (expected antigravity|antigravity-skill|claude|codex|codex-plugin|all|custom)"
      ;;
  esac

  case "$adapter" in
    gemini | claude | codex | none) ;;
    *) die "Unknown adapter '$adapter' (expected gemini|claude|codex|none)" ;;
  esac

  if [ "$md_only" != "true" ]; then
    check_sync
  fi

  if [ "$target" = "antigravity" ] && [ -e "${HOME}/.gemini/config/skills/make-a-useful-slop" ]; then
    printf '[install-skill] WARNING: loose skill exists at %s/.gemini/config/skills/make-a-useful-slop and may shadow UI plugin toggle.\n' "$HOME" >&2
  fi

  if [ "$link_mode" = "true" ]; then
    printf '[install-skill] WARNING: --link disables frozen v(N) judge isolation during self-hosting.\n' >&2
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
    write_plugin_json "$stage"
    if [ "$link_mode" = "true" ]; then
      mkdir -p "$stage/skills"
      ln -s "$SKILL_SRC" "$stage/skills/make-a-useful-slop"
    else
      copy_filtered_skill "$stage/skills/make-a-useful-slop" "$adapter" "$md_only"
    fi
  else
    if [ "$link_mode" = "true" ]; then
      rm -rf "$stage"
      ln -s "$SKILL_SRC" "$stage"
    else
      copy_filtered_skill "$stage" "$adapter" "$md_only"
    fi
  fi

  atomic_swap "$stage" "$dest"
  trap - RETURN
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

while [ "$#" -gt 0 ]; do
  case "$1" in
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
    -h | --help)
      usage
      exit 0
      ;;
    *)
      die "Unknown argument: $1"
      ;;
  esac
done

case "$MODE" in
  sync)
    sync_resources
    ;;
  check-sync)
    check_sync
    printf '[install-skill] resources/ is in sync (0 diff).\n'
    ;;
  install)
    if [ "$MD_ONLY" = "true" ] && [ "$LINK_MODE" = "true" ]; then
      die "--markdown-only cannot be combined with --link"
    fi
    if [ "$TARGET" = "codex-plugin" ]; then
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
