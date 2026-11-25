# Codex 本地插件试点

插件打包同一份 MakeAUsefulSlop 技能、Codex 适配器和共享护栏资源。需要 Codex 桌面执行环境、Git、Bash 和 Python 3。

## 安装和信任

在源码仓运行以下命令，生成独立的本地 marketplace 并安装插件。

```sh
marketplace_dir=$(mktemp -d)/marketplace
bash scripts/install-skill.sh --target codex-plugin --dest "$marketplace_dir"
codex plugin marketplace add "$marketplace_dir"
codex plugin add make-a-useful-slop@make-a-useful-slop-local
```

保留 marketplace 目录。在 Codex Desktop 打开 **设置 → Hooks**，或点击输入框附近的 **Review hooks**，审阅 MakeAUsefulSlop 的 `UserPromptSubmit` 和 `Stop`。终端版 Codex 的入口是 `/hooks`。信任记录对应当前包内容，更新后需要重新审阅。 [Codex hook 信任说明](https://learn.chatgpt.com/docs/hooks)

## 执行交付检查

在已初始化 MakeAUsefulSlop 的 Git 仓库中，把 `MAUS 交付检查` 写在提示的第一行，下一行照常描述任务。插件在收尾时检查当前 Git 状态及 `artifacts/verify-report.json`。遇到缺失、过期、失败的报告或未提交变更，当前回合只提醒一次。有效报告和普通回合保持静默。

在 macOS 桌面端切换到测试仓时，用 `⌘O` 打开文件夹选择器，再用 `⌘⇧G` 输入绝对路径。选择文件夹后，在该项目下发起本地会话。 [桌面端快捷键](https://learn.chatgpt.com/docs/reference/commands)

当前 Codex Desktop 将 `Stop` 的消息收在回复下方的 **… → Hook stats → Stop**。展开该次运行的 **Message** 查看交付检查结果。

hook 只用当前回合的本地模式元数据区分普通与计划模式，计划模式及无法确认模式的会话保持静默。提醒确认的是 v5.0 报告的状态和当前提交的对应关系。行为验收仍要用已确认的正常和边界场景。插件由用户决定何时启用检查，以及是否继续工作。
