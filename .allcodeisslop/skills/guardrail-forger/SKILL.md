---
name: guardrail-forger
description: Use when forging Go, Python or TypeScript guardrails from a frozen architecture spec, or when a syntactic defect recurs twice and must become a lint rule.
---
# guardrail-forger

模板路径相对仓库根目录解析：`templates/`。不得引用 `~/.agent-blueprint/` 或任何仓库外路径。

## Mode A：Phase 2 铸造
1. 读 `docs/spec/02-arch.md`，探测宿主工具（`gitleaks`、`golangci-lint`、`ruff`、`mypy`、`bun`）；缺失则给人类一行安装命令并等待批准。
2. 按栈复制模板到项目根并替换 `[FORGER_INJECTION_SLOT: ...]`：
   - Go：`templates/go-golangci-base.yml` → `.golangci.yml`，运行 `golangci-lint config verify`；
   - Python：`templates/py-ruff-base.toml` 合并进 `pyproject.toml`；
   - TS：`templates/ts-eslint-base.mjs` → `eslint.config.mjs`。
3. 每条边界规则的报错信息必须写明：为何禁止、应改用哪个具体模块。
4. `/tmp` 红队：在 `mktemp -d` 沙盒里造越界 import、假密钥、对话式注释、`noqa`/`nolint` 各一例，`.guardrails/commit-gate.sh` 必须全部非零退出。再造一个把禁用词放进字符串字面量的干净文件，必须零退出。任一不符则修规则，保持探针不变。向编排者汇报各探针退出码。
5. 封存（两次提交）：先提交护栏与配置；再把该提交的 `git rev-parse HEAD` 写入 `.guardrails/gate2.sha`（若 `.guardrails/gate2-init.sha` 不存在则同时写入并保留不改），对 `.guardrails/*`（除 `gate2.sha`、`manifest.sha256`）与全部 linter/类型检查配置执行 `shasum -a 256` 写入 `.guardrails/manifest.sha256`，单独提交。

## Mode B：规则演进
仅当缺陷是语法/结构性的，且同类出现 ≥2 次，才把它编译成 Error-Driven lint 规则（消息含原因与替代方案），并重新跑第 4、5 步。逻辑、越权、竞态类缺陷不编译成规则，交给契约测试与 `evidence-audit`。
