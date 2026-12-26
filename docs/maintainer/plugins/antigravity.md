# Antigravity 原生插件

Antigravity 提供两个可共存的本地插件版本，按审稿代理偏好二选一（可同时安装切换，建议在 Customizations 页面同一时间只启用一个）：

| 版本 | 安装命令 | 默认目录与名称 | 短别名 | 审稿方式 |
| :--- | :--- | :--- | :--- | :--- |
| **子代理版（默认）** | `bash scripts/install-skill.sh --target antigravity` | `~/.gemini/config/plugins/make-a-useful-slop`（`displayName: make-a-useful-slop`） | `maus` / `make-a-useful-slop` | 附带只读 `agents/maus-reviewer.md` + `adapters/gemini.md` |
| **官方子代理版** | `bash scripts/install-skill.sh --target antigravity-official` | `~/.gemini/config/plugins/make-a-useful-slop-official`（`displayName: make-a-useful-slop-official`） | `maus-o` / `make-a-useful-slop-official` | 不带 `agents/` 目录；`adapters/gemini-official.md` 用内置 `research` / `self` / `run_workflow`（均要求禁改仓且提示含 `slop-audit`） |

两版共享同一份 MakeAUsefulSlop 技能、共享护栏资源与根目录生命周期钩子（`hooks.json`；官方版使用 `maus-official-*` 钩子分组名避免命名冲突）。需要 Antigravity 执行环境、Git、Bash 和 Python 3。

## 安装与管理

在源码仓运行上方对应命令即可生成或原地升级本地插件；安装后可在 Antigravity 的 Customizations 页面一键启用或停用。若存在旧的独立技能目录 `~/.gemini/config/skills/make-a-useful-slop`，建议移除以免覆盖插件开关。重新运行对应 `--target` 即原地升级；旧版留下的 `hooks/handoff-mode.txt` 会随升级删除；卸载加 `--uninstall`。更多跨端规范见 [插件规章与通用锻造指南](../plugin-forging.md)。

## 自动护栏与 Hook 行为

所有 Hook 仅在存在有效 `.maus/policy.json` 的 Git 仓库内生效；非 MakeAUsefulSlop 仓库全程静默，返回 `{}`。

- **`SessionStart`**：探测 `.maus/policy.json`，向会话注入一行回复语言、当前套餐、已订模块与 `high_risk` 摘要（回复语言由 `PreInvocation` 按你在本仓说的第一句话自动记进 `prefs.json`）；有 `.guardrails/` 但 profile 写错时改为提示修好。Claude 版在改高风险路径的文件前还会再补一句提醒；Antigravity 改文件前的钩子只能放行、询问或拒绝，不能附带文字，所以这里只有开场这一行。
- **`PreToolUse`**：
  - `read_file` / `view_file` 读取 `docs/spec/deferred.md`（搁置的计划外想法）时触发 `force_ask`；项目里的其他文档照常可读，往 `deferred.md` 追加不受限制。
  - 读密钥文件的内容（`.env`、`.env.*`（示例/模板文件除外）、`*.pem`/`*.key`/`id_rsa` 等私钥、`.ssh/` 下的文件），不论用读文件工具还是 `run_command` 里的 `cat` 等，都触发 `force_ask`；用 `cut -s -d= -f1 .env`、`grep -q`、`ls`/`test` 只看名字，程序用 `--env-file` 加载，`ssh -i`/`ssh-add` 使用私钥，以及 `.ssh/` 下的 `.pub`、`config`、`known_hosts`，不受影响；`source .env` 仍要问。它只防常见写法，换个写法（如 `python -c "open('.env')"`）就拦不住；这是护栏，不是沙箱。
  - `write_to_file`、`replace_file_content`、`multi_replace_file_content` 等改文件工具，或 `run_command` 里明显的写入（`sed -i`、重定向、`cp`/`mv`/`rm`），改门禁与检查配置（`.guardrails/` 含 `profile` 里的套餐、`.gitleaks.toml`、`.golangci.*`、`eslint.config.*`、`ruff.toml`、`mypy.ini`、`.github/workflows/`）时触发 `force_ask`；`uninstall.sh` 同样先问；`maus-gate reseal` 直接拒绝，只能由你在终端里运行。
  - 每次询问都是 Antigravity 自己的确认框；你在终端里亲自运行过 `maus-gate grant <类别>` 的话，1 小时内不再问。
  - `run_command` 调用 `git commit --no-verify`、`git commit -n` 或 `git -c core.hooksPath=... commit` 时直接 `deny`。

## 交付检查

**默认自动进行，不用记任何口令**：在已初始化 MakeAUsefulSlop、且套餐订了交付核对（标准、严格默认都订）的仓库里，只要这一轮改过代码（含 HTML/CSS/Vue/Svelte 等网页文件），回合正常收尾时插件在 `PostInvocation` 核对 Git 状态和 `artifacts/verify-report.json`，用 `user_markdown` 内联告诉你「交付核对通过」「可以提交」或「交付核对没通过」加原因。它只看确定的状态（本轮有没有改代码、报告对不对应现在的文件、改动有没有提交；原样提交后结果继续有效，封存过规则的项目提交后要再跑一次），不读 AI 说了什么，也不把 AI 退回去重做。订了独立审稿的项目，还会说明这些改动有没有审稿记录 `artifacts/review.json`（谁审、用什么工具审都行，只要 `content_id` 对得上；只写了 `head_sha` 的记录要等改动都提交后才算）。只改文档的回合和计划模式保持静默。

检查复用 `scripts/lib/handoff_core.py`，三个插件的判定规则一致。

- 机器报告不替代独立审稿人回复与真实运行/交互验收。

## Antigravity 原生工具与轮次路由

- 阶段进度通过 `update_steps` / `update_focus` 同步（`standard` 1–3 文件局部小修与全部构建/测试/`verify.sh` 验证均在主会话直接完成，0 轮额外编排）。
- 新特性与 Gate 1 优先使用 `ask_question` 收敛正常/边界样例与取舍，并用带 `RequestFeedback: true` 的 Artifact 形成 Proceed 门禁；界面取舍可用 `generative_ui` 预览，UI 验收通过浏览器子代理获取真实证据。
- 多模块开发、并行作者（互斥文件范围）与多角色审查默认优先用 `/swarm`（`swarm` 工具）；单模块独立审稿在子代理版派 `maus-reviewer`，在官方版用内置 `research`（纯只读检查）或 `self`/`run_workflow`（需复现命令、多模块、`strict` 或高危改动，均禁止改仓并在提示中写明 `slop-audit`）。第 2 轮复审可续接同一审稿人并只给增量 `git diff <prev_sha>..HEAD` 与更新后的证据。
- 需要深度访谈、规划或大工程模式时，适配器仅推荐用户手动输入对应斜杠命令（如 `/grill-me`、`/plan`、`/goal`、`/compact`）。
