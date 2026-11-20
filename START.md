<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# AllCodeIsSlop 快速启动总导航

> 本仓库根目录保持**客户端中立**（不存放单端入口或单端隐藏配置）。请按你正在使用的 AI 客户端进入对应启动手册，照步骤挂载到目标项目即可。

## 选择你的客户端

| 客户端 | 启动手册（含复制命令与首句启动词） | 适配包路径 | 状态 |
| :--- | :--- | :--- | :---: |
| **Gemini / Antigravity** | [Gemini / Antigravity 启动指南](.harness/gemini/START.md) | `.harness/gemini/` + `mount/` | 就绪 |
| **Codex** | [Codex 启动指南](.harness/codex/START.md) | `.harness/codex/` | 就绪 |
| **Claude Code** | [Claude Code 启动指南](.harness/claude/START.md) | `.harness/claude/` + `mount/` | 就绪 |

## 三端通用 3 步基线

1. **检查本机护栏工具**：在任意终端运行 `.guardrails/commit-gate.sh --doctor`，确认 `git`、`python3`、`jq`、`gitleaks` 及目标语言检查器（如 `golangci-lint`、`ruff`+`mypy`、`bun`）可用。
2. **按上表进入对应客户端 `START.md`**：把 `.allcodeisslop/`、`.guardrails/`、`templates/` 以及该端专属的 `.harness/<client>/`（和对应 `mount/` 内容）复制到目标项目根目录，并在目标 `TIERS.md` 顶部记录母仓来源 Git SHA。
3. **激活本地 Git 门禁**：在目标项目根目录执行 `git config core.hooksPath .guardrails`，然后用手册中的首句启动词开启会话。

> **维护母仓提醒**：切勿直接在本母仓根目录提交单端入口文件（`GEMINI.md`、`AGENTS.md`、`CLAUDE.md`、`.gemini/`、`.agents/`、`.claude/`）；需要新增客户端时，请全部收拢在 `.harness/<client>/` 内。
