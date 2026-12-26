# Codex 本地插件试点

插件打包同一份 MakeAUsefulSlop 技能、Codex 适配器和共享护栏资源。需要 Codex 桌面执行环境、Git、Bash 和 Python 3。原地升级需要 macOS 或 Linux，以及支持原子目录交换的文件系统。

## 安装和信任

在源码仓运行以下命令，生成独立的本地 marketplace 并安装插件。

```sh
marketplace_dir="$HOME/.local/share/make-a-useful-slop/codex-marketplace"
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir"
codex plugin marketplace add "$marketplace_dir"
codex plugin add make-a-useful-slop@make-a-useful-slop-local
```

保留 marketplace 目录。在 Codex Desktop 打开 **设置 → Hooks**，或点击输入框附近的 **Review hooks**，审阅 MakeAUsefulSlop 的 `UserPromptSubmit` 和 `Stop`（`UserPromptSubmit` 还会按你在接入了 MAUS 的仓库里说的第一句话，把回复语言记进 `~/.config/make-a-useful-slop/prefs.json`；Codex 不能往对话里注入文字，AI 要靠技能说明自己去读这个文件）。终端版 Codex 的入口是 `/hooks`。信任记录对应当前包内容，更新后需要重新审阅。 [Codex hook 信任说明](https://learn.chatgpt.com/docs/hooks)

## 原地升级

在新版源码仓执行以下命令。`marketplace_dir` 指向最初注册给 Codex 的本地 marketplace 源目录。第一条命令预览并检查升级资格，第二条命令替换 MakeAUsefulSlop 插件包。

```sh
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir" --upgrade --dry-run
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir" --upgrade
```

升级保留 marketplace 清单、其中的安装策略和其他插件，以及 Codex 配置、已安装缓存、个人插件偏好和 `$PLUGIN_DATA`。安装器会拒绝包含未知文件或自定义配置的包，并用所有权标记核对新版包的文件内容。旧版包依照受管路径识别，原地升级会更新这些路径下的 Hook 脚本和 Skill 文件。旧包源码有手动修改时，请保留原目录，另行打包到新目录。

检测到 Codex 用户目录或 `~/.agents/skills` 下的独立 MakeAUsefulSlop Skill 时，安装器会提醒它可能遮蔽插件开关。

Codex 运行的是已安装缓存。若要更新当前启用的插件，运行 `codex plugin add make-a-useful-slop@make-a-useful-slop-local`，然后发起新会话并重新审阅 Hook 信任。`codex plugin add` 会启用插件，原本停用的用户可等到准备启用时再刷新。 [Codex 本地 marketplace 和缓存说明](https://developers.openai.com/plugins/build/plugins#how-local-marketplaces-work)

## 运行前保护（`PreToolUse`）

Codex 的钩子只能放行或拒绝，不能弹窗确认。所以下面这些操作先被拒绝，AI 会把原因告诉你；你在自己的终端里运行对应的命令，1 小时内放行（`maus-gate grant --revoke` 立即收回）：

| 操作 | 放行命令 |
| :--- | :--- |
| 读 `docs/spec/deferred.md`（搁置的计划外想法；往里追加不受影响） | `maus-gate grant deferred` |
| 读密钥文件的内容：`.env`、`.env.*`（示例/模板文件除外）、`*.pem`/`*.key`/`id_rsa` 等私钥、`.ssh/` 下的文件（`cut -s -d= -f1 .env`、`grep -q`、`ls`/`test` 只看名字，程序用 `--env-file` 加载，`ssh -i`/`ssh-add` 使用私钥，以及 `.ssh/` 下的 `.pub`、`config`、`known_hosts` 都不受影响；`source .env` 仍要问） | `maus-gate grant secret` |
| 改门禁与检查配置：`.maus/`（含 `policy.json` 里的档位与模块）、旧的 `.guardrails/`、`.gitleaks.toml`、`.golangci.*`、`eslint.config.*`、`ruff.toml`、`mypy.ini`、`.github/workflows/` | `maus-gate grant config` |
| 运行 `uninstall.sh`（`--dry-run` 不受影响） | `maus-gate grant uninstall` |
| 运行 `maus-gate reseal`（`--dry-run` 不受影响） | 不能授权给 AI，由你在自己的终端里运行 |

`git commit --no-verify`、`-n` 和 `-c core.hooksPath=…` 一律拒绝。`maus-gate grant` 只在真正的终端里运行（AI 的命令工具没有终端，钩子也会拒绝 AI 运行它），对话里的任何说法都不算授权。授权只对当前仓库有效。改门禁配置的保护在 profile 有效之后才生效，所以第一次接入时不会被拦。shell 写入与读取只识别常见写法（`cat`、`sed -i`、重定向、`cp`/`mv`/`rm` 等），不追绕法，换个写法（如 `python -c "open('.env')"`）就拦不住；官方也说明钩子是防护栏，不是完整的安全边界，真正的硬关卡是提交门禁。

## 执行交付检查

**默认自动进行，不用记任何口令**：在已初始化 MakeAUsefulSlop、且套餐订了交付核对（标准、严格默认都订）的仓库里，只要这一轮改过代码（含 HTML/CSS/Vue/Svelte 等网页文件），回合结束时插件就核对 Git 状态和 `artifacts/verify-report.json`，告诉你「交付核对通过」「可以提交」或「交付核对没通过」加原因。它只看确定的状态（本轮有没有改代码、报告对不对应现在的文件、改动有没有提交；原样提交后结果继续有效，封存过规则的项目提交后要再跑一次），不读 AI 说了什么，也不把 AI 退回去重做。订了独立审稿的项目，还会说明这些改动有没有审稿记录 `artifacts/review.json`（谁审、用什么工具审都行，只要 `content_id` 对得上；只写了 `head_sha` 的记录要等改动都提交后才算）。只改文档的回合和计划模式保持静默。

检查复用 `scripts/lib/handoff_core.py`，三个插件的判定规则一致。

在 macOS 桌面端切换到测试仓时，用 `⌘O` 打开文件夹选择器，再用 `⌘⇧G` 输入绝对路径。选择文件夹后，在该项目下发起本地会话。 [桌面端快捷键](https://learn.chatgpt.com/docs/reference/commands)

当前 Codex Desktop 将 `Stop` 的消息收在回复下方的 **… → Hook stats → Stop**。展开该次运行的 **Message** 查看交付检查结果。

hook 只用当前回合的本地模式元数据区分普通与计划模式，计划模式及无法确认模式的会话保持静默。检查确认的是 schema 0.5 报告的状态和当前提交的对应关系。行为验收仍要用已确认的正常和边界场景。插件由用户决定何时启用检查，以及是否继续工作。
