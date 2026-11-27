# Antigravity 原生插件

插件打包同一份 MakeAUsefulSlop 技能、`gemini` 适配器、共享护栏资源、插件内置只读审稿代理（`agents/maus-reviewer.md`）以及根目录生命周期钩子（`hooks.json`）。需要 Antigravity 执行环境、Git、Bash 和 Python 3。

## 安装与管理

在源码仓运行以下命令，生成或更新 Antigravity 本地插件（默认安装到 `~/.gemini/config/plugins/make-a-useful-slop/`）：

```sh
bash scripts/install-skill.sh --target antigravity
```

如需将默认交付检查模式设为“一次性拦回补跑”，安装时追加参数：

```sh
bash scripts/install-skill.sh --target antigravity --handoff-mode enforce
```

安装或更新后可在 Antigravity 的 Customizations 页面一键启用或停用插件；若存在旧的独立技能目录 `~/.gemini/config/skills/make-a-useful-slop`，建议移除以免覆盖插件开关。重新运行 `--target antigravity` 原地升级时若省略 `--handoff-mode`，会自动保留旧插件已有的 `hooks/handoff-mode.txt`。更多跨端规范见 [插件规章与通用锻造指南](plugin-forging.md)。

## 自动护栏与 Hook 行为

所有 Hook 仅在存在有效 `.guardrails/profile` 的 Git 仓库内生效；非 MakeAUsefulSlop 仓库全程静默，返回 `{}`。

- **`SessionStart`**：探测 `.guardrails/profile`，向会话注入一行当前套餐、已订模块与 `high_risk_paths` 摘要；有 `.guardrails/` 但 profile 写错时改为提示修好。
- **`PreToolUse`**：
  - `read_file` / `view_file` 读取 `docs/spec/deferred.md`（冷存的计划外想法）时触发 `force_ask`；项目里的其他文档照常可读，往 `deferred.md` 追加不受限制。
  - `write_to_file`、`replace_file_content`、`multi_replace_file_content` 等改文件工具，或 `run_command` 里明显的写入（`sed -i`、重定向、`cp`/`mv`/`rm`），改门禁与检查配置（`.guardrails/` 含 `profile` 里的套餐、`.gitleaks.toml`、`.golangci.*`、`eslint.config.*`、`ruff.toml`、`mypy.ini`、`.github/workflows/`）时触发 `force_ask`；`reseal.sh` / `uninstall.sh` 同样先问。
  - 你在自己的消息里说一句「这次允许你改门禁配置」（或「允许读冷存想法」「允许重新封存」），本次对话内就不再问。
  - `run_command` 调用 `git commit --no-verify`、`git commit -n` 或 `git -c core.hooksPath=... commit` 时直接 `deny`。

## 用户可选交付检查（`remind` / `enforce`）

**默认自动进行，不用记任何口令**：在已初始化 MakeAUsefulSlop、且套餐订了交付核对（中度、重度默认都订）的仓库里，只要这一轮改过代码（含 HTML/CSS/Vue/Svelte 等网页文件）、AI 又在宣布完成（如“做好了”“已修复”），插件就会自动核对 `artifacts/verify-report.json` 和 Git 状态；没通过就先退回给 AI 一次，让它自己提交并运行 `.guardrails/verify.sh` 补救，补救后仍没通过才给你一条大白话提醒。只改文档、或 AI 还在向你提问的回合保持静默。订了独立审稿的项目，交付新功能（新增代码文件或改动较大）时还会核对这一轮有没有派审稿子代理，没有就同样退回给 AI 一次。

下面这些首行指令仍然可用，作用是“不管有没有改代码，这一轮都检查”，或临时切换模式：

| 首行指令 | 行为 |
| :--- | :--- |
| `MAUS 交付检查` | 使用默认模式（安装时通过 `--handoff-mode` 指定，或写入 `$PLUGIN_DATA/handoff-mode`：`remind` / `enforce`，缺省为 `remind`） |
| `MAUS 交付检查 提醒`（或 `--remind`） | 本轮强制使用 **纯提醒** 模式 |
| `MAUS 交付检查 拦回`（或 `--enforce`） | 本轮强制使用 **一次性拦回** 模式 |

- **`remind`（纯提醒）**：在回合正常收尾的 `PostInvocation` 检查 Git 工作区状态及 `artifacts/verify-report.json`，有问题时通过 `user_markdown` 内联提醒用户，不增加模型轮次。
- **`enforce`（一次性拦回）**：在正常结束的 `Stop`（`terminationReason == "NO_TOOL_CALL"`）消费一次性标记，若报告缺失、过期、未通过或工作区未提交，返回 `decision: "continue"` 把 Agent 拉回补跑一次；同一回合最多拦回 1 轮，用户取消或异常退出均放行。
- 有效报告与普通对话保持静默；机器报告与 Hook 静默均不替代独立审稿人回复与真实运行/交互验收。

## Antigravity 原生工具与轮次路由

- 阶段进度通过 `update_steps` / `update_focus` 同步（`standard` 局部小修在主会话直接完成，0 轮额外编排）。
- 新特性与 Gate 1 优先使用 `ask_question` 收敛正常/边界样例与取舍，并用带 `RequestFeedback: true` 的 Artifact 形成 Proceed 门禁；界面取舍可用 `generative_ui` 预览，UI 验收通过浏览器子代理获取真实证据。
- 阶段 4 审稿常规改动派发内置只读 `maus-reviewer`，多模块、`strict` 或高危改动使用 `run_workflow` 并行审计并强制 JSON Schema 输出（最多 2 轮收敛）；多作者并行写文件先给出拆分方案并经用户同意后再启动 `swarm`。
- 需要深度访谈、规划或大工程模式时，适配器仅推荐用户手动输入对应斜杠命令（如 `/grill-me`、`/plan`、`/teamwork`、`/boost`、`/goal`、`/compact`）。
