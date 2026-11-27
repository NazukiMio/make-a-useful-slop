# guardrail-forger

从本技能 `resources/templates/` 解析基础模板（纯 Markdown 模式从 `$MAKEAUSEFULSLOP_HOME/templates/` 解析）。不得引用未声明路径。

## 一、首次配置（阶段 2，`standard` 只做基础部分）
1. 读 `docs/spec/02-arch.md`，跑 `.guardrails/commit-gate.sh --doctor` 检查所需 linter（Go `golangci-lint`、Py `ruff`/`mypy`、TS `bun`/`eslint`/`tsc`）；缺失给一行安装命令待批。
2. 按技术栈生成规则配置并替换 `[FORGER_INJECTION_SLOT: ...]`：
   - Go：`go-golangci-base.yml` -> `.golangci.yml`，执行 `golangci-lint config verify`；
   - Python：`py-ruff-base.toml` 合并入 `pyproject.toml`；
   - TS：`ts-eslint-base.mjs` -> `eslint.config.mjs`。
3. 若项目明确划分了跨模块边界，在报错中写明禁止原因与替代模块。
4. **`standard` 到此结束并提交配置即可**：日常 `standard` 不做 `/tmp` 临时目录试验，也不锁定门禁设置，直接开始做功能与打磨体验；但配了 `high_risk_paths` 时 `verify.sh` 要求锁定，按 `bootstrap.md` 第 6 步运行 `.guardrails/reseal.sh`。
5. **仅 `strict`（或用户明确要求锁定门禁设置）执行第 5 步**：在 `mktemp -d` 跑 1 反例 + 1 正例验证架构边界规则；运行 `.guardrails/reseal.sh`（先 `--dry-run` 把变动文件列给用户，再正式运行，用户点一次同意；它会经门禁自动提交改动与锁定记录，不用 `--no-verify`）。

## 二、同类问题返工两次时（把教训变成规则）
当用户纠正或同类结构/语法/体验问题重复出现 >=2 次时，按下列优先级从上往下向用户提方案（不能只在文档里加一句提示了事）：
**① 架构/目录物理隔离 → ② 强类型/UI 结构约束 → ③ 带修复指引的 Lint 规则 → ④ 自动化回归测试 → ⑤ 最后才写文档**。
每条新约束须先在错例上报错、正例上通过（门禁已锁定的仓改完后用 `.guardrails/reseal.sh` 重新锁定，用户点一次同意）。
