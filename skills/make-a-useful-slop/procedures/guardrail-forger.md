# guardrail-forger

从本技能 `resources/templates/` 解析基础模板（纯 Markdown 模式从 `$MAKEAUSEFULSLOP_HOME/templates/` 解析）。不得引用未声明路径。

## Mode A：阶段 2 配置与验证
1. 读 `docs/spec/02-arch.md`，跑 `.guardrails/commit-gate.sh --doctor` 检查所需 linter（Go `golangci-lint`、Py `ruff`/`mypy`、TS `bun`/`eslint`/`tsc`）；缺失给一行安装命令待批。
2. 按技术栈生成规则配置并替换 `[FORGER_INJECTION_SLOT: ...]`：
   - Go：`go-golangci-base.yml` -> `.golangci.yml`，执行 `golangci-lint config verify`；
   - Python：`py-ruff-base.toml` 合并入 `pyproject.toml`；
   - TS：`ts-eslint-base.mjs` -> `eslint.config.mjs`。
3. 每条架构禁止规则的报错里写明禁止原因与替代模块。
4. `/tmp` 沙盒探针（用 shell 命令操作 `/tmp`，勿调文件写入工具）：在 `mktemp -d` 中测 **1 个项目定制越界反例**（必须非零）和 **1 个干净正例**（必须零退出）；不符则修规则。
5. **仅当 `level=strict` 或配置了 `high_risk_paths` 时锁定**：先提交规则与配置；再把该提交 SHA 写入 `.guardrails/gate2.sha`（缺 `gate2-init.sha` 则一并写入），对 `.guardrails/profile`、`.guardrails/*`（除 `gate2.sha`、`manifest.sha256`）、`.gitleaks.toml` 与 linter/类型配置计算 `shasum -a 256` 写入 `.guardrails/manifest.sha256` 并单独提交。轻量 `standard` 提交配置即可，免锁定仪式。

## Mode B：结构防御演进
当人类纠偏或同类结构/语法错误重复出现 >=2 次时，严格按五级优先级从上往下固化（禁止仅在文档加一句提示词了事）：
**① 架构/目录物理隔离 → ② 强类型约束 → ③ 带修复指引的 Lint 规则 → ④ 自动化回归测试 → ⑤ 最后才写文档/提示词**。
每条新约束须先在历史错例上验证打红，再在干净正例上验证打绿（已锁定仓须人类批准更新 `manifest.sha256`）。产品逻辑、体验与安全审查交给 `slop-audit.md` / `security-check.md`。
