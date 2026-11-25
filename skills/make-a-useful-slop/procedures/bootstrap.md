# bootstrap

用于初始化目标项目的 `.guardrails/` 门禁与 `.guardrails/profile`。

## 步骤
1. 与人类确认档位（`standard` 或 `strict`）；仅当项目涉及鉴权、资金或隐私数据时询问可选 `high_risk_paths`（如 `internal/auth/**,internal/billing/**`，须为仓库相对路径，勿带 `./`、`..` 或尾斜杠）。
2. 定位资产 `$SRC`：优先使用当前技能目录内的 `resources/`；纯 Markdown 模式无 `resources/` 时读取 `$MAKEAUSEFULSLOP_HOME`（未设则询问源仓路径）。
3. 复制 `$SRC/.guardrails/`（含 `verify-report.schema.json`）到目标 `.guardrails/`、`$SRC/templates/.gitleaks.toml` 到目标 `.gitleaks.toml`，确保 `.guardrails/*.sh` 与 `.guardrails/pre-commit` 可执行。
4. 写入 `.guardrails/profile`（`level=standard` 或 `strict`，按需加 `high_risk_paths=...`），并在 `.gitignore` 追加 `artifacts/`。
5. 执行 `git config core.hooksPath .guardrails`，跑 `.guardrails/commit-gate.sh --doctor`：轻量 `standard` 下 `gitleaks` 有则启用、缺失仅提示；`strict` 或设了 `high_risk_paths` 时缺失须给出安装命令待批。
6. 仅当 `strict` 或设了 `high_risk_paths` 时：写入初始 `.guardrails/gate2.sha`（空仓用 `4b825dc642cb6eb9a060e54bf8d69288fbee4904`），并询问是否复制 `$SRC/templates/github/workflows/verify.yml` 到 `.github/workflows/verify.yml` 与开启 `CODEOWNERS` 锁定 `.guardrails/`。
7. 新项目/新特性进入 `procedures/product-critique.md`；已接入的 `standard` 局部小修走对应快通道。
