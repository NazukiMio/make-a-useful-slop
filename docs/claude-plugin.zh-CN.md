# Claude Code 原生插件

[English](claude-plugin.md) · [中文](claude-plugin.zh-CN.md) · [插件规章与通用锻造指南](plugin-forging.md)

插件与 `--target claude` 打包同一份 MakeAUsefulSlop 技能和 Claude 适配器，另外附带 Hook 和只读审稿代理。需要支持插件的 Claude Code、Git、Bash 和 Python 3，已在 Claude Code 2.1.330 实测。

| 组件 | 作用 |
| :--- | :--- |
| 技能 `make-a-useful-slop` | 与独立 Skill 相同的工作流，只保留 `adapters/claude.md` |
| `maus-session`（`SessionStart`） | 在有有效 `.guardrails/profile` 的仓库里，把回复语言、套餐、已订模块和 `high_risk_paths` 写入会话上下文（开场和每次对话被压缩后都会写，所以压缩后 AI 不会换成别的语言；回复语言由插件按你在本仓说的第一句话自动记进 `prefs.json`，按钮上的英文不算）；有 `.guardrails/` 但 profile 写错时改为提示修好 |
| `maus-guard`（`PreToolUse`） | AI 读 `docs/spec/deferred.md`（搁置的计划外想法；往里追加、读项目里其他文档不受影响）、读密钥文件的内容（`.env`、`.env.*`（示例/模板文件除外）、`*.pem`/`*.key`/`id_rsa` 等私钥、`.ssh/` 下的文件；用 `cut -s -d= -f1 .env`、`grep -q`、`ls`/`test` 只看名字，程序用 `--env-file` 加载，`ssh -i`/`ssh-add` 使用私钥，以及 `.ssh/` 下的 `.pub`、`config`、`known_hosts`，都不受影响；`source .env` 会把值载进 AI 的 shell，仍要问）、用 `Edit`/`Write` 或明显的 shell 写入去改门禁与检查配置（`.guardrails/` 含 `profile` 里的套餐、`.gitleaks.toml`、`.golangci.*`、`eslint.config.*`、`ruff.toml`、`mypy.ini`、`.github/workflows/`）、运行 `reseal.sh` / `uninstall.sh` 前先问你；拒绝 `git commit --no-verify`、`-n` 和 `-c core.hooksPath=…`。你在自己的消息里说一句「这次允许你改门禁配置」（或「允许读搁置的想法」「允许读 .env」「允许重新锁定门禁」），本次会话内就不再问。设了 `high_risk_paths` 时，AI 改这些路径里的文件前，会在 AI 的上下文里补一句提醒（最小改动、改完跑检查、交付前独立审稿、只用官方直连模型）；不问你也不拦，每条规则每次对话只提醒一次（子代理单独算），对话被压缩后重新提醒一次；删除或复制整个目录（如 `rm -rf src/auth`）也算。其余调用不输出任何内容 |
| `maus-handoff`（`UserPromptSubmit` + `Stop`） | 按需开启的交付检查，见下文 |
| 代理 `maus-reviewer` | 全新上下文的 Deep 档审稿人（`model: opus`），工具为 `Read, Grep, Glob, Bash, Skill`，不给编辑或写入工具 |

仓库没有有效 `.guardrails/profile` 时，所有 Hook 都保持静默，也不写任何文件。

## 安装

在 MakeAUsefulSlop 源码仓运行以下命令。marketplace 目录要保留：Claude Code 直接从这里读取插件。

```sh
marketplace_dir="$HOME/.local/share/make-a-useful-slop/claude-marketplace"
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir"
claude plugin marketplace add "$marketplace_dir"
claude plugin install make-a-useful-slop@make-a-useful-slop-local
```

第一条命令加 `--dry-run` 只预览。`--dest` 指向 Claude Code 自己的插件存储目录时，安装器会拒绝。

如果 `~/.claude/skills/make-a-useful-slop` 同时存在，安装器会提醒你。Claude Code 会同时加载两份技能，插件确认可用后请删掉独立 Skill。

## 原地升级

在新版源码仓运行，`--dest` 仍用原来的 marketplace 目录：

```sh
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir" --upgrade --dry-run
bash scripts/install-skill.sh --target claude-plugin --dest "$marketplace_dir" --upgrade
```

然后发起新会话，或在已打开的会话里运行 `/reload-plugins`。不需要 `claude plugin update`：对本地目录插件，Claude Code 会提示无需更新，重新加载时读取新文件。

升级不会改动 `${CLAUDE_PLUGIN_DATA}` 和 Claude Code 设置；旧版留下的 `hooks/handoff-mode.txt` 会随升级删除。安装器会记录每个打包文件的校验值。目标目录不是安装器创建的，或其中有被改过、多出来的文件时，安装器拒绝升级，避免覆盖你的修改；这种情况请另选目录重新打包。

## 交付检查

**默认自动进行，不用记任何口令**：在已初始化 MakeAUsefulSlop、且套餐订了交付核对（中度、重度默认都订）的仓库里，只要这一轮改过代码（含 HTML/CSS/Vue/Svelte 等网页文件）、AI 又在宣布完成（如“做好了”“已修复”），插件就会自动核对 `artifacts/verify-report.json` 和 Git 状态；没通过就先退回给 AI 一次，让它自己提交并运行 `.guardrails/verify.sh` 补救，补救后仍没通过才给你一条大白话提醒。只改文档、或 AI 还在向你提问的回合保持静默。订了独立审稿的项目，交付新功能（新增代码文件或改动较大）时还会核对这一轮有没有派审稿子代理，没有就同样退回给 AI 一次。

想让它不管有没有改代码都核对一次，直接在对话里说「再检查一遍」「帮我检查一下交付」或「check delivery」就行。这时无论通过与否，回合结束都会给你一条结果：通过就说通过，没通过就说明缺什么。说「不用再检查了」这类否定句不会触发；这句话要单独说（「你再查一下文档」这种在说别的事的话不算），也不会关掉这一轮的自动核对。

检查复用 `scripts/lib/handoff_core.py`，Git 状态与 `artifacts/verify-report.json` 的判定规则与 Antigravity、Codex 插件一致。自动核对时，报告有效、普通回合、计划模式以及被你中断的回合都保持静默。每次请求最多检查一次，`stop_hook_active` 为真时 Hook 不再介入，因此不会死循环。

## 已验证的行为

`tests/guardrail-selftest/claude-plugin.py` 检查包结构、用模拟的 Claude Code 事件检查各个 Hook，并检查安装器的升级规则；它包含在 `bash tests/guardrail-selftest/run.sh` 里。发布前还在 Claude Code 2.1.330 里手动核对过：

- `claude plugin validate --strict` 对 marketplace 和插件都通过。
- 在隔离的 `CLAUDE_CONFIG_DIR` 中 `marketplace add` 与 `install` 均成功，`claude plugin details` 列出技能、`maus-reviewer` 和 4 个 Hook。
- 真实的 `claude -p --plugin-dir` 会话中，会话上下文和读取保护均生效（`default` 与 `bypassPermissions` 模式都验证过），`--no-verify` 被拒绝且没有产生提交。（以上实测早于 0.6.0；交付检查现在按上文自动进行或在你要求时进行，由自测覆盖。）非 MAUS 仓库保持静默。

提交保护只分析命令文本：能识别包在 `env`、`sudo`、`time` 等之后，或放在 `( )`、`$( )`、反引号、`bash -c`、`eval` 里的 `git`，以及用 `GIT_CONFIG_*` 改写 `core.hooksPath` 的写法。脚本文件或 git 别名里的命令它看不到，这类绕过仍由 `.guardrails/verify.sh` 在事后查出。它也可能误拒 `echo git commit --no-verify` 这类无害文本。

保护能看到传给 `Read`、`Grep`、`Edit`、`Write`、`MultiEdit`、`NotebookEdit` 的路径，以及明显的 shell 写法（`cat`、重定向、`sed -i`、`cp`/`mv`/`rm`、`git checkout --`）。`cd docs/spec && cat deferred.md`、`python -c "open('.env')"` 这类间接写法、用变量绕一下的 `f=.env; cat "$f"`、在整个项目里递归搜索的 `grep -r KEY .`、`Grep` 用 `*` 这类宽泛的 glob、`docker run --env-file .env … env` 把值打印出来、对 `docs` 这类上级目录的 `Grep`、自己写文件的脚本都拦不住；它是防护栏，不是沙箱。非交互的 `claude -p` 无法回答保护提出的确认，会把这次读取当作被拒绝。
