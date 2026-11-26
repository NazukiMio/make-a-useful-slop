# guardrail-forger

从本技能 `resources/templates/` 解析基础模板（纯 Markdown 模式从 `$MAKEAUSEFULSLOP_HOME/templates/` 解析）。不得引用未声明路径。

## Mode A：阶段 2 配置（已按 `standard` 减负）
1. 读 `docs/spec/02-arch.md`，跑 `.guardrails/commit-gate.sh --doctor` 检查所需 linter（Go `golangci-lint`、Py `ruff`/`mypy`、TS `bun`/`eslint`/`tsc`）；缺失给一行安装命令待批。
2. 按技术栈生成规则配置并替换 `[FORGER_INJECTION_SLOT: ...]`：
   - Go：`go-golangci-base.yml` -> `.golangci.yml`，执行 `golangci-lint config verify`；
   - Python：`py-ruff-base.toml` 合并入 `pyproject.toml`；
   - TS：`ts-eslint-base.mjs` -> `eslint.config.mjs`。
3. 若项目明确划分了跨模块边界，在报错中写明禁止原因与替代模块。
4. **`standard` 到此结束并提交配置即可**——日常 `standard`（即使配了 `high_risk_paths`）**免 `/tmp` 越界探针与 3 文件 SHA 封存**，直接开干功能与体验打磨。
5. **仅 `strict`（或人类明确要求防篡改封存）执行第 5 步**：在 `mktemp -d` 跑 1 反例 + 1 正例验证架构边界规则；先提交配置，再写 `.guardrails/gate2.sha`（缺 `gate2-init.sha` 一并写入）并对 `.guardrails/profile`、`.guardrails/*`（除 `gate2.sha`/`manifest.sha256`）、`.gitleaks.toml` 与 linter 配置算 `shasum -a 256` 写入 `.guardrails/manifest.sha256` 单独提交。

## Mode B：结构防御演进（拐点 5 触发）
当人类纠偏或同类结构/语法/体验缺陷重复出现 >=2 次时，按五级优先级从上往下向 PM 提方案（禁止仅在文档加提示词了事）：
**① 架构/目录物理隔离 → ② 强类型/UI 结构约束 → ③ 带修复指引的 Lint 规则 → ④ 自动化回归测试 → ⑤ 最后才写文档**。
每条新约束须先在错例上打红、正例上打绿（`strict` 已封存仓经人类拍板后重封 `manifest.sha256`）。
