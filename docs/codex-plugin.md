<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->

# Codex 本地插件试点

插件打包同一份 MakeAUsefulSlop 技能、Codex 适配器和共享护栏资源。需要 Codex 桌面执行环境、Git、Bash 和 Python 3。原地升级需要 macOS 或 Linux，以及支持原子目录交换的文件系统。

## 安装和信任

在源码仓运行以下命令，生成独立的本地 marketplace 并安装插件。

```sh
marketplace_dir=$(mktemp -d)/marketplace
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir"
codex plugin marketplace add "$marketplace_dir"
codex plugin add make-a-useful-slop@make-a-useful-slop-local
```

保留 marketplace 目录。在 Codex Desktop 打开 **设置 → Hooks**，或点击输入框附近的 **Review hooks**，审阅 MakeAUsefulSlop 的 `UserPromptSubmit` 和 `Stop`。终端版 Codex 的入口是 `/hooks`。信任记录对应当前包内容，更新后需要重新审阅。 [Codex hook 信任说明](https://learn.chatgpt.com/docs/hooks)

## 原地升级

在新版源码仓执行以下命令。`marketplace_dir` 指向最初注册给 Codex 的本地 marketplace 源目录。第一条命令预览并检查升级资格，第二条命令替换 MakeAUsefulSlop 插件包。

```sh
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir" --upgrade --dry-run
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir" --upgrade
```

升级保留 marketplace 清单、其中的安装策略和其他插件，以及 Codex 配置、已安装缓存、个人插件偏好和 `$PLUGIN_DATA`。安装器会拒绝包含未知文件或自定义配置的包，并用所有权标记核对新版包的文件内容。旧版包依照受管路径识别，原地升级会更新这些路径下的 Hook 脚本和 Skill 文件。旧包源码有手动修改时，请保留原目录，另行打包到新目录。

检测到 Codex 用户目录或 `~/.agents/skills` 下的独立 MakeAUsefulSlop Skill 时，安装器会提醒它可能遮蔽插件开关。

Codex 运行的是已安装缓存。若要更新当前启用的插件，运行 `codex plugin add make-a-useful-slop@make-a-useful-slop-local`，然后发起新会话并重新审阅 Hook 信任。`codex plugin add` 会启用插件，原本停用的用户可等到准备启用时再刷新。 [Codex 本地 marketplace 和缓存说明](https://developers.openai.com/plugins/build/plugins#how-local-marketplaces-work)

## 执行交付检查

**默认自动进行，不用记任何口令**：在已初始化 MakeAUsefulSlop、且套餐订了交付核对（中度、重度默认都订）的仓库里，只要这一轮改过代码（含 HTML/CSS/Vue/Svelte 等网页文件）、AI 又在宣布完成（如“做好了”“已修复”），插件就会自动核对 `artifacts/verify-report.json` 和 Git 状态；没通过就先退回给 AI 一次，让它自己提交并运行 `.guardrails/verify.sh` 补救，补救后仍没通过才给你一条大白话提醒。只改文档、或 AI 还在向你提问的回合保持静默。

也可以把 `MAUS 交付检查` 写在提示第一行，强制这一轮无论是否改过代码都检查。插件在收尾时检查当前 Git 状态及 `artifacts/verify-report.json`。遇到缺失、过期、失败的报告或未提交变更，当前回合只提醒一次。有效报告和普通回合保持静默。

在 macOS 桌面端切换到测试仓时，用 `⌘O` 打开文件夹选择器，再用 `⌘⇧G` 输入绝对路径。选择文件夹后，在该项目下发起本地会话。 [桌面端快捷键](https://learn.chatgpt.com/docs/reference/commands)

当前 Codex Desktop 将 `Stop` 的消息收在回复下方的 **… → Hook stats → Stop**。展开该次运行的 **Message** 查看交付检查结果。

hook 只用当前回合的本地模式元数据区分普通与计划模式，计划模式及无法确认模式的会话保持静默。提醒确认的是 schema 0.5 报告的状态和当前提交的对应关系。行为验收仍要用已确认的正常和边界场景。插件由用户决定何时启用检查，以及是否继续工作。
