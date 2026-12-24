<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# v0.3.0 Infra Empirical Evidence (`verifier`, Stage A2)

Isolated verification of v0.3.0 guardrails and self-test suite. No v0.3.0 blueprint files were modified; `/tmp/allcodeisslop-ts-deps` was preserved; `/tmp/allcodeisslop-infra-probe` was cleaned up after capture.

## Summary Matrix

| Check | Outcome | Notes |
| :--- | :--- | :--- |
| 1. `commit-gate.sh --doctor` | **PASS (Exit 0)** | Resolves Homebrew `python3`, `jq`, `gitleaks`, `golangci-lint`, `ruff`, `mypy`, `uv`, `bun`, `bunx`, `shellcheck`; `pytest: null`. |
| 2. `guardrail-selftest/run.sh` (sandboxed, after `run_js` fix) | **42 pass, 0 fail, 0 skip (Exit 0)** | All 42 cases pass strictly inside standard sandbox (`BypassSandbox: false`) with `TS_DEPS_DIR=/tmp/allcodeisslop-ts-deps`. |
| 3a. `comment-guard.py` on `// 修复了xxx` | **PASS (blocked, Exit 1)** | Emits `[COMMENT-SLOP] Conversational or escape-hatch comment detected (修复了)`. |
| 3b. `comment-guard.py` on CJK business string | **PASS (Exit 0)** | `"配置已更新，修复了默认值冲突 // 提示"` passes in Go, Python, and TS. |
| 3c. Line counts (`wc -l`) | **PASS** | `GEMINI.md` (26), `ORCHESTRATOR.md` (34), `.agents/skills/*/SKILL.md` (16–21), total 138 lines. |
| 3d. Static checks (`shellcheck`, `golangci-lint`, `ruff`) | **PASS** | All 3 pass inside `run.sh` (`== 8 static checks`). |

## 1. `commit-gate.sh --doctor`

```json
{"git":"/usr/bin/git","python3":"/opt/homebrew/bin/python3","jq":"/opt/homebrew/bin/jq","shasum":"/usr/bin/shasum","gitleaks":"/opt/homebrew/bin/gitleaks","go":"/opt/homebrew/bin/go","golangci-lint":"/opt/homebrew/bin/golangci-lint","ruff":"/opt/homebrew/bin/ruff","mypy":"/opt/homebrew/bin/mypy","pytest":null,"uv":"/opt/homebrew/bin/uv","bun":"/opt/homebrew/bin/bun","bunx":"/opt/homebrew/bin/bunx","npx":"/Users/nazukimio/.local/bin/npx","shellcheck":"/opt/homebrew/bin/shellcheck"}
```

## 2. `guardrail-selftest/run.sh` (`TS_DEPS_DIR=/tmp/allcodeisslop-ts-deps`)

Inside standard sandbox (`BypassSandbox: false`, exit code `0`):

```text
== doctor
PASS  doctor emits JSON
== 1 docs-only
PASS  docs-only commit passes
== 2 clean code with CJK business string
PASS  clean Go passes
PASS  clean Python passes
PASS  Python tests/test_ok.py S101 per-file-ignores
PASS  clean TS passes
== 3 secret blocked and redacted
PASS  fake secret blocked
PASS  secret redacted in output
== 4 comment guard
PASS  go narration comment blocked
PASS  python todo comment blocked
PASS  block comment blocked
== 5 boundary violations
PASS  Go base commit via real hook
PASS  Go depguard blocks forbidden import
PASS  Python TID251 blocks banned import
PASS  TS no-restricted-imports blocks import
== 6 polyglot with CJK and space filenames
PASS  polyglot staged set passes
== suppressions and unguarded languages at commit time
PASS  noqa blocked at commit
PASS  nolint blocked at commit
PASS  unguarded language points to forge skill
PASS  registered language passes
== 7 --no-verify tamper caught by verify.sh
PASS  seal commit passes the hook
PASS  verify.sh passes and binds head_sha
PASS  tamper + suppressions caught after 6 filler commits
PASS  stale report no longer matches HEAD
== 8 static checks
PASS  shellcheck clean
PASS  golangci-lint config verify
PASS  ruff check comment-guard.py
PASS  templates parse as TOML
PASS  comment-guard passes on its own repo scripts
PASS  GEMINI.md has 26 lines (max 35)
PASS  ORCHESTRATOR.md has 34 lines (max 45)
PASS  .agents/skills/evidence-audit/SKILL.md has 21 lines (max 35)
PASS  evidence-audit frontmatter
PASS  .agents/skills/guardrail-forger/SKILL.md has 20 lines (max 35)
PASS  guardrail-forger frontmatter
PASS  .agents/skills/lang-guardrail-forge/SKILL.md has 16 lines (max 35)
PASS  lang-guardrail-forge frontmatter
PASS  .agents/skills/market-product-gate/SKILL.md has 21 lines (max 35)
PASS  market-product-gate frontmatter
PASS  legacy skills/ and templates/commit-gate.sh removed
PASS  AI files have no inbound human-doc references
PASS  foreign-repo terms purged
== summary: 42 passed, 0 failed, 0 skipped
```

*(Resolved: after `lib.sh` `run_js` prioritized `bun --bun`, all 42 cases pass inside the standard sandbox with `BypassSandbox: false`.)*

## 3. Extra Probes (`comment-guard.py` & `wc -l`)

```text
=== 3a: bad.ts ===
/tmp/allcodeisslop-infra-probe/bad.ts:1: [COMMENT-SLOP] Conversational or escape-hatch comment detected (修复了). Delete narration; encode intent in types, function names, or tests.
EXIT_3A=1
=== 3b: good.{go,py,ts} ===
EXIT_3B=0
```

Line counts (`wc -l`):
- `GEMINI.md`: 26
- `ORCHESTRATOR.md`: 34
- `.agents/skills/evidence-audit/SKILL.md`: 21
- `.agents/skills/guardrail-forger/SKILL.md`: 20
- `.agents/skills/lang-guardrail-forge/SKILL.md`: 16
- `.agents/skills/market-product-gate/SKILL.md`: 21
- Total: 138
