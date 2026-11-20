#!/usr/bin/env bash
# Guardrail self-test: builds throwaway repos under /tmp and checks every gate end to end.
# Optional: TS_DEPS_DIR=<dir containing node_modules with typescript, eslint, typescript-eslint>.
PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"
export PATH
set -o pipefail

REPO=$(cd "$(dirname "$0")/../.." && pwd)
SANDBOX=$(mktemp -d /tmp/guardrail-selftest.XXXXXX)
trap 'rm -rf "$SANDBOX"' EXIT
PASS=0
FAIL=0
SKIP=0
R=""
OUT=""
RC=0
ZH="配置已更新，修复了默认值冲突 // 提示"

pass() { PASS=$((PASS + 1)); printf 'PASS  %s\n' "$1"; }
skip() { SKIP=$((SKIP + 1)); printf 'SKIP  %s (%s)\n' "$1" "$2"; }
fail() {
  FAIL=$((FAIL + 1))
  printf 'FAIL  %s\n' "$1"
  printf '%s\n' "${2:-}" | head -n 15 | sed 's/^/      | /'
}
have() { command -v "$1" >/dev/null 2>&1; }

expect_ok() { if [ "$RC" -eq 0 ]; then pass "$1"; else fail "$1" "$OUT"; fi; }
expect_block() {
  if [ "$RC" -ne 0 ] && printf '%s' "$OUT" | grep -q -- "$2"; then pass "$1"; else fail "$1 (rc=$RC, want /$2/)" "$OUT"; fi
}

new_repo() {
  R="$SANDBOX/$1"
  mkdir -p "$R"
  git -C "$R" init -q
  git -C "$R" config user.email selftest@example.com
  git -C "$R" config user.name selftest
  git -C "$R" config commit.gpgsign false
  git -C "$R" config core.hooksPath .guardrails
  cp -R "$REPO/.guardrails" "$R/.guardrails"
  cp -R "$REPO/templates" "$R/templates"
  cp "$REPO/templates/.gitleaks.toml" "$R/.gitleaks.toml"
  printf 'artifacts/\nnode_modules\n.mypy_cache/\n.ruff_cache/\n__pycache__/\n.pytest_cache/\n' >"$R/.gitignore"
}

inject() {
  awk -v snip="$2" '/FORGER_INJECTION_SLOT/ { while ((getline l < snip) > 0) print l; next } { print }' "$1" >"$1.tmp" && mv "$1.tmp" "$1"
}

gate() { OUT=$(cd "$R" && git add -A && .guardrails/commit-gate.sh 2>&1); RC=$?; }
gcommit() { OUT=$(cd "$R" && git add -A && git commit -q -m "$1" 2>&1); RC=$?; }
reset_tree() { git -C "$R" reset -q --hard HEAD && git -C "$R" clean -fdq; }

setup_go() {
  new_repo "$1"
  mkdir -p "$R/pkg" "$R/internal/safe" "$R/internal/forbidden"
  printf 'module example.com/app\n\ngo 1.22\n' >"$R/go.mod"
  cp "$REPO/templates/go-golangci-base.yml" "$R/.golangci.yml"
  printf 'package pkg\n\nconst Msg = "%s"\n\nfunc Add(a, b int) int { return a + b }\n' "$ZH" >"$R/pkg/a.go"
  printf 'package safe\n\nfunc S() int { return 1 }\n' >"$R/internal/safe/s.go"
  printf 'package forbidden\n\nfunc F() int { return 2 }\n' >"$R/internal/forbidden/f.go"
}

setup_py() {
  new_repo "$1"
  mkdir -p "$R/app"
  cp "$REPO/templates/py-ruff-base.toml" "$R/pyproject.toml"
  printf 'MSG: str = "%s"\n\n\ndef add(a: int, b: int) -> int:\n    return a + b\n' "$ZH" >"$R/app/b.py"
}

setup_ts() {
  new_repo "$1"
  mkdir -p "$R/src" "$R/forbidden"
  ln -s "$TS_DEPS_DIR/node_modules" "$R/node_modules"
  cp "$REPO/templates/ts-eslint-base.mjs" "$R/eslint.config.mjs"
  printf '{"compilerOptions":{"strict":true,"target":"ES2022","module":"ESNext","moduleResolution":"Bundler","noEmit":true,"skipLibCheck":true},"include":["src","forbidden"]}\n' >"$R/tsconfig.json"
  printf 'export const msg = "%s";\nexport function add(a: number, b: number): number {\n  return a + b;\n}\n' "$ZH" >"$R/src/a.ts"
  printf 'export const x = 1;\n' >"$R/forbidden/x.ts"
}

PAT_PREFIX=ghp
FAKE_SECRET="${PAT_PREFIX}_aB3dE5gH7jK9mN1pQ3sT5vX7zA9cD1fG3hJ5"
HAVE_GL=false
have gitleaks && HAVE_GL=true
HAVE_GO=false
have golangci-lint && have go && HAVE_GO=true
HAVE_PY=false
have ruff && have mypy && HAVE_PY=true
HAVE_TS=false
[ -n "${TS_DEPS_DIR:-}" ] && [ -x "${TS_DEPS_DIR:-}/node_modules/.bin/eslint" ] && HAVE_TS=true

echo "== doctor"
OUT=$("$REPO/.guardrails/commit-gate.sh" --doctor 2>&1)
RC=$?
if [ "$RC" -eq 0 ] && printf '%s' "$OUT" | jq -e . >/dev/null 2>&1; then pass "doctor emits JSON"; else fail "doctor emits JSON" "$OUT"; fi

if ! $HAVE_GL; then
  skip "cases 1-7 need gitleaks" "brew install gitleaks"
else
  echo "== 1 docs-only"
  new_repo docs
  mkdir -p "$R/docs"
  printf '# 方案\n' >"$R/docs/方案 v1.md"
  printf '# readme\n' >"$R/README.md"
  gate
  expect_ok "docs-only commit passes"

  echo "== 2 clean code with CJK business string"
  if $HAVE_GO; then setup_go go-clean && gate && expect_ok "clean Go passes"; else skip "clean Go" "golangci-lint/go missing"; fi
  if $HAVE_PY; then
    setup_py py-clean && gate && expect_ok "clean Python passes"
    mkdir -p "$R/tests" && printf 'def test_ok() -> None:\n    assert 1 == 1\n' >"$R/tests/test_ok.py"
    OUT=$(cd "$R" && ruff check tests/test_ok.py 2>&1); RC=$?
    expect_ok "Python tests/test_ok.py S101 per-file-ignores"
  else skip "clean Python" "ruff/mypy missing"; fi
  if $HAVE_TS; then setup_ts ts-clean && gate && expect_ok "clean TS passes"; else skip "clean TS" "set TS_DEPS_DIR"; fi

  echo "== 3 secret blocked and redacted"
  new_repo secret
  printf 'token = "%s"\n' "$FAKE_SECRET" >"$R/settings.txt"
  gate
  expect_block "fake secret blocked" "leaks found"
  if printf '%s' "$OUT" | grep -q "$FAKE_SECRET"; then fail "secret not echoed" "$OUT"; else pass "secret redacted in output"; fi

  echo "== 4 comment guard"
  new_repo comments
  printf 'package pkg\n\n// 修复了xxx\nconst X = 1\n' >"$R/a.go"
  gate
  expect_block "go narration comment blocked" "COMMENT-SLOP"
  new_repo comments-py
  printf '# TO''DO later\nX = 1\n' >"$R/a.py"
  gate
  expect_block "python todo comment blocked" "COMMENT-SLOP"
  new_repo comments-block
  printf 'package pkg\n\n/* 临时方案 */\nconst X = 1\n' >"$R/a.go"
  gate
  expect_block "block comment blocked" "COMMENT-SLOP"

  echo "== 5 boundary violations"
  if $HAVE_GO; then
    setup_go go-bound
    printf 'package safe\n\nimport "example.com/app/internal/forbidden"\n\nfunc S() int { return forbidden.F() }\n' >"$R/internal/safe/s.go"
    cat >"$SANDBOX/go-slot.txt" <<'EOF'
        no-forbidden:
          list-mode: lax
          files:
            - "**/pkg/**"
          deny:
            - pkg: example.com/app/internal/forbidden
              desc: "[BOUNDARY] forbidden is private. Use example.com/app/internal/safe instead."
EOF
    inject "$R/.golangci.yml" "$SANDBOX/go-slot.txt"
    gcommit "base"
    expect_ok "Go directory-scoped depguard allows internal/safe"
    printf 'package pkg\n\nimport "example.com/app/internal/forbidden"\n\nfunc V() int { return forbidden.F() }\n' >"$R/pkg/v.go"
    gate
    expect_block "Go depguard blocks pkg/v.go forbidden import" "depguard"
  else skip "Go depguard" "golangci-lint/go missing"; fi
  if $HAVE_PY; then
    setup_py py-bound
    printf '"forbidden_mod".msg = "Use app.safe instead."\n' >"$SANDBOX/py-slot.txt"
    inject "$R/pyproject.toml" "$SANDBOX/py-slot.txt"
    printf 'import forbidden_mod\n\nVALUE = forbidden_mod\n' >"$R/app/v.py"
    gate
    expect_block "Python TID251 blocks banned import" "TID251"
  else skip "Python TID251" "ruff/mypy missing"; fi
  if $HAVE_TS; then
    setup_ts ts-bound
    printf '{ group: ["**/forbidden/*"], message: "Use src/safe instead." },\n' >"$SANDBOX/ts-slot.txt"
    inject "$R/eslint.config.mjs" "$SANDBOX/ts-slot.txt"
    printf 'import { x } from "../forbidden/x";\n\nexport const y: number = x;\n' >"$R/src/v.ts"
    gate
    expect_block "TS no-restricted-imports blocks import" "no-restricted-imports"
  else skip "TS no-restricted-imports" "set TS_DEPS_DIR"; fi

  echo "== 6 polyglot with CJK and space filenames"
  if $HAVE_GO && $HAVE_PY; then
    setup_go poly
    mkdir -p "$R/docs" "$R/app"
    cp "$REPO/templates/py-ruff-base.toml" "$R/pyproject.toml"
    printf 'MSG: str = "%s"\n' "$ZH" >"$R/app/b.py"
    printf '# 方案\n' >"$R/docs/方案 v1.md"
    printf 'package pkg\n\nconst Name = "x"\n' >"$R/pkg/名称 x.go"
    gate
    expect_ok "polyglot staged set passes"
  else skip "polyglot" "needs Go and Python toolchains"; fi

  echo "== suppressions and unguarded languages at commit time"
  new_repo supp
  printf 'import os  # no''qa: F401\n' >"$R/a.py"
  gate
  expect_block "noqa blocked at commit" "Inline suppression"
  new_repo supp-go
  printf 'package pkg\n\nfunc F() {} //no''lint:all\n' >"$R/a.go"
  gate
  expect_block "nolint blocked at commit" "Inline suppression"
  new_repo supp-sh
  printf '#!/usr/bin/env bash\n# shellcheck dis''able=SC2086\necho hi\n' >"$R/a.sh"
  gate
  expect_block "shellcheck disable blocked at commit" "Inline suppression"
  new_repo heredoc-sh
  cat >"$R/h.sh" <<'EOF'
#!/usr/bin/env bash
cat <<'DOC'
# TODO inside heredoc
# 修复了 inside heredoc
DOC
	cat <<-INDENT
	# FIXME inside indented heredoc
	INDENT
echo ok
EOF
  OUT=$(python3 "$REPO/.guardrails/comment-guard.py" "$R/h.sh" 2>&1)
  RC=$?
  expect_ok "comment-guard skips bash heredoc bodies"
  new_repo other
  printf 'fn main() {}\n' >"$R/main.rs"
  gate
  expect_block "unguarded language points to forge skill" ".allcodeisslop/skills/lang-guardrail-forge/SKILL.md"
  # shellcheck disable=SC2016
  printf '#!/usr/bin/env bash\ncase "$2" in rs) exit 0 ;; *) [ "$1" = "--covers" ] && exit 1 ;; esac\nexit 0\n' >"$R/.guardrails/lang-rules.sh"
  chmod +x "$R/.guardrails/lang-rules.sh"
  gate
  expect_ok "registered language passes"

  echo "== 7 --no-verify tamper caught by verify.sh"
  if $HAVE_PY; then
    setup_py tamper
    git -C "$R" add -A && git -C "$R" commit -q -m "guardrails" 2>&1
    git -C "$R" rev-parse HEAD >"$R/.guardrails/gate2.sha"
    (cd "$R" && shasum -a 256 .guardrails/comment-guard.py .guardrails/commit-gate.sh .guardrails/lib.sh .guardrails/pre-commit .guardrails/verify.sh .gitleaks.toml pyproject.toml >.guardrails/manifest.sha256)
    gcommit "seal"
    expect_ok "seal commit passes the hook"
    OUT=$(cd "$R" && .guardrails/verify.sh 2>&1)
    RC=$?
    JSON="$R/artifacts/verify-report.json"
    if [ "$RC" -eq 0 ] && [ "$(jq -r .head_sha "$JSON")" = "$(git -C "$R" rev-parse HEAD)" ] && [ "$(jq -r .overall_pass "$JSON")" = true ]; then
      pass "verify.sh passes and binds head_sha"
    else fail "verify.sh clean run" "$OUT"; fi
    sed -i.bak 's/, "ERA001"//' "$R/pyproject.toml" && rm -f "$R/pyproject.toml.bak"
    printf 'import os  # no''qa: F401\n' >>"$R/app/b.py"
    mkdir -p "$R/pkg"
    printf 'package pkg\n\nfunc F() {} //no''lint:all\n' >"$R/pkg/n.go"
    git -C "$R" add -A && git -C "$R" commit -q --no-verify -m "tamper" 2>&1
    for i in 1 2 3 4 5 6; do git -C "$R" commit -q --allow-empty --no-verify -m "filler $i"; done
    OUT=$(cd "$R" && .guardrails/verify.sh 2>&1)
    RC=$?
    if [ "$RC" -eq 2 ] \
      && [ "$(jq -r .overall_pass "$JSON")" = false ] \
      && [ "$(jq -r .manifest_ok "$JSON")" = false ] \
      && [ "$(jq -r '.tamper_files | index("pyproject.toml") != null' "$JSON")" = true ] \
      && [ "$(jq -r '.suppression_hits | length' "$JSON")" -ge 2 ] \
      && [ "$(jq -r .head_sha "$JSON")" = "$(git -C "$R" rev-parse HEAD)" ]; then
      pass "tamper + suppressions caught after 6 filler commits"
    else fail "tamper detection (rc=$RC)" "$(cat "$JSON" 2>/dev/null)"; fi
    git -C "$R" commit -q --allow-empty --no-verify -m "later"
    if [ "$(jq -r .head_sha "$JSON")" != "$(git -C "$R" rev-parse HEAD)" ]; then pass "stale report no longer matches HEAD"; else fail "stale report binding"; fi
  else skip "tamper detection" "ruff/mypy missing"; fi

  if $HAVE_GO; then
    echo "== 7b pure-Go verify.sh with templates/ mounted"
    setup_go go-verify
    git -C "$R" add -A && git -C "$R" commit -q -m "guardrails" 2>&1
    INIT_COMMIT=$(git -C "$R" rev-parse HEAD)
    printf '%s\n' "$INIT_COMMIT" >"$R/.guardrails/gate2.sha"
    printf '%s\n' "$INIT_COMMIT" >"$R/.guardrails/gate2-init.sha"
    (cd "$R" && shasum -a 256 .guardrails/comment-guard.py .guardrails/commit-gate.sh .guardrails/lib.sh .guardrails/pre-commit .guardrails/verify.sh .guardrails/gate2-init.sha .gitleaks.toml .golangci.yml >.guardrails/manifest.sha256)
    gcommit "seal"
    expect_ok "pure-Go seal commit passes"
    OUT=$(cd "$R" && .guardrails/verify.sh 2>&1)
    RC=$?
    JSON="$R/artifacts/verify-report.json"
    if [ "$RC" -eq 0 ] && [ "$(jq -r .overall_pass "$JSON")" = true ] && [ "$(jq -r .init_sha "$JSON")" = "$INIT_COMMIT" ]; then
      pass "pure-Go verify.sh passes with templates/ mounted"
    else fail "pure-Go verify.sh" "$OUT"; fi
  else skip "pure-Go verify.sh" "golangci-lint/go missing"; fi

  if $HAVE_PY; then
    echo "== 7c historical suppression survives re-seal + shellcheck disable in verify.sh"
    new_repo reseal
    mkdir -p "$R/app" "$R/scripts"
    cp "$REPO/templates/py-ruff-base.toml" "$R/pyproject.toml"
    # shellcheck disable=SC2016
    printf '#!/usr/bin/env bash\n[ "$1" = "--covers" ] && { [ "$2" = sh ] && exit 0 || exit 1; }\nexit 0\n' >"$R/.guardrails/lang-rules.sh"
    chmod +x "$R/.guardrails/lang-rules.sh"
    printf 'X = 1\n' >"$R/app/a.py"
    git -C "$R" add -A && git -C "$R" commit -q -m "base"
    INIT_COMMIT=$(git -C "$R" rev-parse HEAD)
    printf '%s\n' "$INIT_COMMIT" >"$R/.guardrails/gate2.sha"
    printf '%s\n' "$INIT_COMMIT" >"$R/.guardrails/gate2-init.sha"
    (cd "$R" && shasum -a 256 .guardrails/comment-guard.py .guardrails/commit-gate.sh .guardrails/lib.sh .guardrails/pre-commit .guardrails/verify.sh .guardrails/lang-rules.sh .guardrails/gate2-init.sha .gitleaks.toml pyproject.toml >.guardrails/manifest.sha256)
    git -C "$R" add -A && git -C "$R" commit -q --no-verify -m "seal1"
    printf 'import os  # no''qa: F401\n' >"$R/app/old.py"
    printf '#!/usr/bin/env bash\n# shellcheck dis''able=SC2086\necho ok\n' >"$R/scripts/bad.sh"
    git -C "$R" add -A && git -C "$R" commit -q --no-verify -m "sneak"
    RESEAL_BASE=$(git -C "$R" rev-parse HEAD)
    printf '%s\n' "$RESEAL_BASE" >"$R/.guardrails/gate2.sha"
    git -C "$R" add .guardrails/gate2.sha && git -C "$R" commit -q --no-verify -m "reseal"
    OUT=$(cd "$R" && .guardrails/verify.sh 2>&1)
    RC=$?
    JSON="$R/artifacts/verify-report.json"
    if [ "$RC" -ne 0 ] \
      && [ "$(jq -r .overall_pass "$JSON")" = false ] \
      && [ "$(jq -r .init_sha "$JSON")" = "$INIT_COMMIT" ] \
      && [ "$(jq -r .gate2_sha "$JSON")" = "$RESEAL_BASE" ] \
      && [ "$(jq -r '.suppression_hits | map(select(contains("app/old.py"))) | length' "$JSON")" -ge 1 ] \
      && [ "$(jq -r '.suppression_hits | map(select(contains("scripts/bad.sh"))) | length' "$JSON")" -ge 1 ]; then
      pass "verify.sh catches historical noqa after re-seal and shellcheck disable"
    else fail "reseal + shellcheck verify.sh (rc=$RC)" "$(cat "$JSON" 2>/dev/null)"; fi
  else skip "historical suppression + shellcheck verify.sh" "ruff/mypy missing"; fi

  if $HAVE_GO; then
    echo "== 7d .allcodeisslop/ and .harness/ tamper detection"
    setup_go core-tamper
    cp -R "$REPO/.allcodeisslop" "$R/.allcodeisslop"
    mkdir -p "$R/.harness/gemini"
    cp "$REPO/.harness/gemini/TIERS.md" "$R/.harness/gemini/TIERS.md"
    git -C "$R" add -A && git -C "$R" commit -q -m "guardrails" 2>&1
    INIT_COMMIT=$(git -C "$R" rev-parse HEAD)
    printf '%s\n' "$INIT_COMMIT" >"$R/.guardrails/gate2.sha"
    printf '%s\n' "$INIT_COMMIT" >"$R/.guardrails/gate2-init.sha"
    (cd "$R" && shasum -a 256 .guardrails/comment-guard.py .guardrails/commit-gate.sh .guardrails/lib.sh .guardrails/pre-commit .guardrails/verify.sh .guardrails/gate2-init.sha .allcodeisslop/ORCHESTRATOR.md .harness/gemini/TIERS.md .gitleaks.toml .golangci.yml >.guardrails/manifest.sha256)
    gcommit "seal"
    expect_ok "seal commit with .allcodeisslop and .harness passes"
    OUT=$(cd "$R" && .guardrails/verify.sh 2>&1)
    RC=$?
    JSON="$R/artifacts/verify-report.json"
    if [ "$RC" -eq 0 ] && [ "$(jq -r .overall_pass "$JSON")" = true ]; then
      pass "verify.sh passes with .allcodeisslop and .harness mounted"
    else fail "verify.sh with .allcodeisslop/.harness" "$OUT"; fi
    printf '\n<!-- tamper -->\n' >>"$R/.allcodeisslop/ORCHESTRATOR.md"
    printf '\n<!-- tamper -->\n' >>"$R/.harness/gemini/TIERS.md"
    git -C "$R" add -A && git -C "$R" commit -q --no-verify -m "tamper core" 2>&1
    OUT=$(cd "$R" && .guardrails/verify.sh 2>&1)
    RC=$?
    if [ "$RC" -eq 2 ] \
      && [ "$(jq -r .overall_pass "$JSON")" = false ] \
      && [ "$(jq -r .manifest_ok "$JSON")" = false ] \
      && [ "$(jq -r '.tamper_files | index(".allcodeisslop/ORCHESTRATOR.md") != null' "$JSON")" = true ] \
      && [ "$(jq -r '.tamper_files | index(".harness/gemini/TIERS.md") != null' "$JSON")" = true ]; then
      pass "verify.sh catches tampering in .allcodeisslop/ and .harness/"
    else fail "core/harness tamper detection (rc=$RC)" "$(cat "$JSON" 2>/dev/null)"; fi
  else skip ".allcodeisslop/.harness tamper" "golangci-lint/go missing"; fi
fi

echo "== 8 static checks"
if have shellcheck; then
  if (cd "$REPO" && shellcheck -x .guardrails/*.sh .guardrails/pre-commit tests/guardrail-selftest/run.sh); then pass "shellcheck clean"; else fail "shellcheck"; fi
else skip "shellcheck" "brew install shellcheck"; fi
if have golangci-lint; then
  if golangci-lint config verify -c "$REPO/templates/go-golangci-base.yml" >/dev/null 2>&1; then pass "golangci-lint config verify"; else fail "golangci-lint config verify"; fi
else skip "golangci-lint config verify" "golangci-lint missing"; fi
if have ruff; then
  if ruff check "$REPO/.guardrails/comment-guard.py" >/dev/null 2>&1; then pass "ruff check comment-guard.py"; else fail "ruff check comment-guard.py"; fi
else skip "ruff comment-guard" "ruff missing"; fi
if python3 -c "import sys, tomllib; [tomllib.load(open(p, 'rb')) for p in sys.argv[1:]]" "$REPO/templates/py-ruff-base.toml" "$REPO/templates/.gitleaks.toml"; then pass "templates parse as TOML"; else fail "TOML parse"; fi
if python3 "$REPO/.guardrails/comment-guard.py" "$REPO"/.guardrails/*.py "$REPO"/.guardrails/*.sh "$REPO/tests/guardrail-selftest/run.sh"; then pass "comment-guard passes on its own repo scripts"; else fail "comment-guard self-scan"; fi

budget() {
  local n
  if [ ! -f "$1" ]; then fail "missing instruction file: $1"; return; fi
  n=$(wc -l <"$1" | tr -d ' ')
  if [ "$n" -le "$2" ]; then pass "$1 has $n lines (max $2)"; else fail "$1 has $n lines (max $2)"; fi
}
CORE="$REPO/.allcodeisslop"
CODEX_TIERS="$REPO/.harness/codex/TIERS.md"
GEMINI_TIERS="$REPO/.harness/gemini/TIERS.md"
GEMINI_MOUNT="$REPO/.harness/gemini/mount"
CLAUDE_TIERS="$REPO/.harness/claude/TIERS.md"
CLAUDE_MOUNT="$REPO/.harness/claude/mount"
budget "$GEMINI_MOUNT/GEMINI.md" 5
budget "$CODEX_TIERS" 35
budget "$GEMINI_TIERS" 35
budget "$CLAUDE_MOUNT/CLAUDE.md" 5
budget "$CLAUDE_TIERS" 35
budget "$CORE/ORCHESTRATOR.md" 45
for skill in market-product-gate guardrail-forger lang-guardrail-forge evidence-audit; do
  s="$CORE/skills/$skill/SKILL.md"
  budget "$s" 35
  if grep -qx "name: $skill" "$s" && grep -q '^description: Use when' "$s"; then
    pass "$skill frontmatter"
  else fail "$skill frontmatter"; fi
done
if [ ! -e "$REPO/skills" ] && [ ! -e "$REPO/templates/commit-gate.sh" ]; then pass "legacy skills/ and templates/commit-gate.sh removed"; else fail "legacy files remain"; fi
ROOT_CLEAN=true
for p in GEMINI.md AGENTS.md CLAUDE.md .gemini .geminiignore .agents .claude ORCHESTRATOR.md; do
  if [ -e "$REPO/$p" ] || [ -L "$REPO/$p" ]; then ROOT_CLEAN=false; fi
done
if [ "$ROOT_CLEAN" = true ] \
  && [ "$(find "$CORE" -type f -name SKILL.md | wc -l | tr -d ' ')" -eq 4 ] \
  && [ "$(find "$CORE" -type f -name ORCHESTRATOR.md | wc -l | tr -d ' ')" -eq 1 ] \
  && [ -z "$(find "$REPO/.harness" \( -name ORCHESTRATOR.md -o -name SKILL.md -o -name skills \) -print)" ]; then
  pass "neutral blueprint root and one shared workflow + four skills"
else fail "root vendor leak or duplicate workflow/skills remains"; fi
if python3 -c 'import json, sys; d = json.load(open(sys.argv[1])); sys.exit(0 if {"path": ".allcodeisslop/skills"} in d.get("entries", []) else 1)' "$GEMINI_MOUNT/.agents/skills.json"; then
  pass "Antigravity .agents/skills.json points to .allcodeisslop/skills"
else fail "Antigravity .agents/skills.json invalid or missing"; fi
if ! grep -riEq 'codex|gemini|claude|swarm|\.harness/|\.(agents|codex|gemini|claude)/|(AGENTS|GEMINI|CLAUDE)\.md|gpt[- ]?[0-9]' "$CORE" \
  && ! grep -riEq 'codex|gemini|claude|swarm|\.(agents|codex|gemini|claude)/|(AGENTS|GEMINI|CLAUDE)\.md|gpt[- ]?[0-9]' "$REPO/.guardrails"; then
  pass "shared instructions and guardrails are client-neutral"
else fail "shared instructions or guardrails contain client-specific references"; fi
if grep -Fq '.harness/gemini/TIERS.md' "$GEMINI_MOUNT/GEMINI.md" \
  && grep -Fq '.allcodeisslop/ORCHESTRATOR.md' "$GEMINI_TIERS" \
  && grep -Fq '.allcodeisslop/ORCHESTRATOR.md' "$CODEX_TIERS" \
  && ! grep -Ei 'codex|claude|\.allcodeisslop/|/SKILL\.md' "$GEMINI_MOUNT/GEMINI.md" \
  && ! grep -Ei 'gemini|claude|swarm|\.harness/|/SKILL\.md' "$CODEX_TIERS" \
  && ! grep -Ei 'codex|claude|\.harness/|/SKILL\.md' "$GEMINI_TIERS" \
  && ! grep -Ei 'gpt[- ]?[0-9]|(gemini|claude)[ -]+[0-9]' "$GEMINI_TIERS" "$CODEX_TIERS"; then
  pass "entry follows one capability snapshot before shared orchestration"
else fail "unexpected instruction link or fixed model"; fi
if [ ! -e "$REPO/CLAUDE.md" ] && [ ! -L "$REPO/CLAUDE.md" ] && [ ! -e "$REPO/.claude" ] && [ ! -L "$REPO/.claude" ] \
  && [ "$(cd "$REPO/.harness/claude" && find . \( -type f -o -type l \) | LC_ALL=C sort | tr '\n' ' ')" = "./START.md ./TIERS.md ./mount/CLAUDE.md " ]; then
  pass "Claude adapter confined to .harness/claude with mount/CLAUDE.md only"
else fail "Claude root leak, symlink or unexpected file in .harness/claude"; fi
if grep -Fq '.harness/claude/TIERS.md' "$CLAUDE_MOUNT/CLAUDE.md" \
  && grep -Fq '.allcodeisslop/ORCHESTRATOR.md' "$CLAUDE_TIERS" \
  && ! grep -Ei 'codex|gemini|swarm|\.allcodeisslop/|/SKILL\.md' "$CLAUDE_MOUNT/CLAUDE.md" \
  && ! grep -Ei 'codex|gemini|swarm|\.harness/|/SKILL\.md|AGENTS\.md|GEMINI\.md' "$CLAUDE_TIERS" \
  && ! grep -Ei 'claude[ -]+[0-9]|claude-(opus|sonnet|haiku|fable)|(opus|sonnet|haiku|fable)[ -]*[0-9]|gpt[- ]?[0-9]' "$CLAUDE_TIERS" "$CLAUDE_MOUNT/CLAUDE.md" \
  && grep -Fq '轻量' "$CLAUDE_TIERS" && grep -Fq '标准' "$CLAUDE_TIERS" && grep -Fq '深度' "$CLAUDE_TIERS" \
  && grep -Fq '只读子代理' "$CLAUDE_TIERS" && grep -Fq '降级放行' "$CLAUDE_TIERS" && grep -Fq '跨端复审' "$CLAUDE_TIERS"; then
  pass "Claude entry routes via TIERS to shared orchestration with tiered, version-free audit rules"
else fail "Claude entry link, fixed model version or audit downgrade rule"; fi

new_repo gemini-discovery
cp "$GEMINI_MOUNT/.geminiignore" "$R/.git/info/exclude"
mkdir -p "$R"/.harness/{codex,gemini,claude} "$R/.allcodeisslop"
if python3 -c 'import json, sys; c = json.load(open(sys.argv[1]))["context"]; sys.exit(not (c["fileName"] == "GEMINI.md" and c["fileFiltering"]["respectGeminiIgnore"] is True))' "$GEMINI_MOUNT/.gemini/settings.json" \
  && git -C "$R" check-ignore -q AGENTS.md \
  && git -C "$R" check-ignore -q CLAUDE.md \
  && git -C "$R" check-ignore -q .harness/codex/TIERS.md \
  && git -C "$R" check-ignore -q .harness/claude/TIERS.md \
  && ! git -C "$R" check-ignore -q .harness/gemini/TIERS.md \
  && ! git -C "$R" check-ignore -q .allcodeisslop/ORCHESTRATOR.md; then
  pass "Gemini discovery patterns admit its snapshot and shared workflow"
else fail "Gemini discovery settings or isolation patterns"; fi

AI_FILES=("$GEMINI_MOUNT/GEMINI.md" "$GEMINI_TIERS" "$CODEX_TIERS" "$CLAUDE_MOUNT/CLAUDE.md" "$CLAUDE_TIERS" "$CORE")
if grep -rEq 'docs/audit|docs/research|README\.md|START\.md|\]\([^)]*docs/human' "${AI_FILES[@]}"; then fail "AI files reference human docs"; else pass "AI files have no inbound human-doc references"; fi
if grep -rEq 'porter|mygo|GOTOOLCHAIN|ldflags|askpass|backend-dev|gui-dev' "${AI_FILES[@]}"; then fail "foreign-repo terms remain"; else pass "foreign-repo terms purged"; fi
for h in "$REPO/README.md" "$REPO/START.md" "$REPO"/.harness/*/START.md "$REPO"/docs/human/*.md "$REPO"/docs/human/source/*.md "$REPO"/docs/audit/*.md "$REPO"/docs/research/*.md "$REPO/docs/learning-roadmap.md"; do
  shopt -s nullglob
  human_source_files=("$REPO_ROOT"/docs/human/source/*.md)
  shopt -u nullglob

  EXPECTED_HEADER="<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->"

  if [ ${#human_source_files[@]} -eq 0 ]; then
    echo "SKIP  HUMAN-ONLY header check (no files in docs/human/source/)"
  else
    for f in "${human_source_files[@]}"; do
      first_line=$(head -n 1 "$f")
      if [ "$first_line" = "$EXPECTED_HEADER" ]; then
        echo "PASS  HUMAN-ONLY header present: $f"
      else
        echo "FAIL  HUMAN-ONLY header missing: $f"
        echo "      | $first_line"
        FAILED=$((FAILED + 1))
      fi
    done
  fi
done

echo "== summary: $PASS passed, $FAIL failed, $SKIP skipped"
[ "$FAIL" -eq 0 ]
