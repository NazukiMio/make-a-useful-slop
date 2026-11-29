<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# v0.2.0 Sandbox Empirical Evidence (`verifier`)

Isolated probe executed in `/tmp/allcodeisslop-v2-probe` (cleaned up via `rm -rf /tmp/allcodeisslop-v2-probe` after capture). Host workspace was not modified; no software was installed on the host.

## Summary Matrix

| Probe | Outcome | Key Finding |
| :--- | :--- | :--- |
| 1. Host Toolchain | **PASS** (recorded) | `git`, `python3`, `uv`, `bun`, `go`, `jq`, `bash` installed; `gitleaks`, `ruff`, `mypy`, `node`, `npx`, `eslint`, `golangci-lint`, `gosec`, `shellcheck` missing. |
| 2. `commit-gate.sh` (no `gitleaks`) | **FAIL (Exit 1)** | `templates/.gitleaks.toml` does not exist; `commit-gate.sh` hard-blocks even docs-only commits when `gitleaks` is absent. |
| 3A. Mocked `gitleaks` (docs-only) | **PASS (Exit 0)** | `docs/spec.md` skips language linters cleanly. |
| 3B. Multi-lang staged (`a.py`, `b.ts`, `dir with space/c.go`) | **FAIL (Exit 126 / 127)** | `npx` fails (`Operation not permitted`, Exit 126); with stubbed `npx`/`ruff`/`mypy`, `eslint` receives `a.py` (cross-language!), and `golangci-lint` fails (`command not found`, Exit 127). |
| 3C. `git commit --no-verify` | **BYPASSED (Exit 0)** | Local `pre-commit` hook is trivially bypassed with `--no-verify` even with a fake AWS key (`secret.txt`). |
| 4. Template Syntax & Injection | **PARTIAL FAIL** | `commit-gate.sh` (`bash -n`), `py-ruff-base.toml` (`tomllib`), `go-golangci-base.yml` (`ruby -ryaml`) parse OK; `ts-eslint-base.mjs` **throws `Parse error`** when an object is injected at `// [FORGER_INJECTION_SLOT: ARCHITECTURE_BOUNDARIES]` due to missing trailing comma. |
| 5. Repo File Metrics | **PASS** (recorded) | Total 12 files; `docs/source/AI时代方法论与代码的关系.md` is 814 lines / 64,857 bytes (~16,215 tokens). |

## 1. Host Tool Versions

```text
INSTALLED git: git version 2.54.0 (Apple Git-157)
INSTALLED python3: Python 3.15.0
INSTALLED uv: uv 0.12.5 (Homebrew 2026-08-14 aarch64-apple-darwin)
INSTALLED bun: 1.4.4
INSTALLED go: go version go1.27.3 darwin/arm64
INSTALLED jq: jq-1.7.1-apple
INSTALLED bash: GNU bash, version 5.3.15(1)-release (aarch64-apple-darwin25.4.0)
MISSING: gitleaks, ruff, mypy, node, npx, eslint, golangci-lint, gosec, shellcheck
```

## 2. `commit-gate.sh` Without `gitleaks`

```text
$ cp templates/.gitleaks.toml .
cp: /Users/nazukimio/Documents/GitHub/AllCodeIsSlop/templates/.gitleaks.toml: No such file or directory
$ ./commit-gate.sh
🛡️ [Guardrail Gate] 启动确定性物理门禁检查...
❌ [安全阻断] 宿主机未安装 gitleaks，拒绝提交！请先安装 gitleaks 以保障安全基线。
EXIT_CODE=1
```

## 3. Mocked `gitleaks` & Bypass Probes

### 3A. Phase 1 Docs-Only (`docs/spec.md`)

```text
$ ./commit-gate.sh
🛡️ [Guardrail Gate] 启动确定性物理门禁检查...
📄 [Guardrail Gate] 本次提交仅包含非源码文件（如 Phase 1 架构文档），跳过代码编译器检查。
EXIT_CODE_3A=0
```

### 3B. Multi-Language Staged Commit

```text
$ ./commit-gate.sh
🛡️ [Guardrail Gate] 启动确定性物理门禁检查...
🔍 执行 TypeScript 严格类型检查与 AST 规则拦截...
./commit-gate.sh: line 29: /Users/nazukimio/.local/bin/npx: Operation not permitted
EXIT_CODE_3B=126
```

With `npx`, `ruff`, `mypy` stubbed in `/tmp/allcodeisslop-v2-probe/bin`:

```text
🔍 执行 TypeScript 严格类型检查与 AST 规则拦截...
CALLED npx ARGS: tsc --noEmit
CALLED npx ARGS: eslint a.py --max-warnings=0
  ARG: [eslint]
  ARG: [a.py]
  ARG: [--max-warnings=0]
🔍 执行 Python Ruff (含 AST 注释与 Bandit 安全规则) 与 Mypy 严格检查...
CALLED ruff ARGS: check a.py
CALLED mypy ARGS: --strict a.py
🔍 执行 Go 编译、golangci-lint 与 gosec 静态安全扫描...
./commit-gate.sh: line 41: golangci-lint: command not found
EXIT_CODE_3B_STUB=127
```

### 3C. `--no-verify` Bypass

```text
$ git commit --no-verify -m "bypass test"
[main (root-commit) b010d5f] bypass test
 9 files changed, 7 insertions(+)
EXIT_CODE_3C=0
```

## 4. Template Syntax & Injection Checks

```text
=== 4A: commit-gate.sh bash -n ===
EXIT_CODE_BASH_N=0
=== 4B: py-ruff-base.toml tomllib ===
TOML_OK (EXIT_CODE_TOML=0)
=== 4C: go-golangci-base.yml ruby yaml ===
YAML_OK (EXIT_CODE_YAML=0)
=== 4D: ts-eslint-base.mjs bun parse & injection ===
BASE_MJS_PARSE_OK
INJECTED_PARSE_ERROR: Parse error
EXIT_CODE_MJS=0
```

## 5. Repository File Metrics

| File | Lines | Bytes | Est. Tokens |
| :--- | ---: | ---: | ---: |
| `./GEMINI.md` | 48 | 5,143 | ~1,286 |
| `./ORCHESTRATOR.md` | 50 | 4,787 | ~1,197 |
| `./README.md` | 36 | 3,490 | ~873 |
| `./docs/source/AI时代方法论与代码的关系.md` | 814 | 64,857 | ~16,215 |
| `./docs/verification-matrix.md` | 24 | 2,594 | ~649 |
| `./skills/01-market-product-gate/SKILL.md` | 18 | 1,192 | ~298 |
| `./skills/02-guardrail-forger/SKILL.md` | 22 | 1,970 | ~493 |
| `./skills/03-evidence-audit/SKILL.md` | 19 | 1,620 | ~405 |
| `./templates/commit-gate.sh` | 50 | 1,942 | ~486 |
| `./templates/go-golangci-base.yml` | 26 | 784 | ~196 |
| `./templates/py-ruff-base.toml` | 10 | 449 | ~113 |
| `./templates/ts-eslint-base.mjs` | 20 | 685 | ~172 |
