<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 跨工具安装与接入指南（v5.0）

[中文安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md) · [English](HARNESS-INSTALL-PROMPT.md) · [中文快速上手](START.zh-CN.md) · [中文 README](README.zh-CN.md)

不同 AI 编程工具读取技能的位置不一样，有的允许技能目录里带脚本（`resources/`），有的**只认纯 Markdown 规则**。

常见的客户端直接用下面的命令按端安装，各自装到各自目录里互不打架；如果是清单之外的新工具，把下面的提示词发给它，让它“只负责装好接线，不要自作主张改写规则”。

## 各工具安装位置与模式

| 工具 | 全局加载路径 | 允许内置脚本？ | 保留 Adapter | 安装命令 |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `~/.gemini/config/plugins/make-a-useful-slop/` | 允许 | `gemini.md` | `bash scripts/install-skill.sh --target antigravity` |
| **Claude Code** | `~/.claude/skills/make-a-useful-slop/` | 允许 | `claude.md` | `bash scripts/install-skill.sh --target claude` |
| **Codex** | `~/.codex/skills/make-a-useful-slop/` | 允许 | `codex.md` | `bash scripts/install-skill.sh --target codex` |
| **Gemini CLI / Extensions** | `~/.gemini/` 扩展或自定义技能目录 | 扩展允许 / 纯 `GEMINI.md` 禁止 | `gemini.md` | 用下方提示词（纯规则模式走 `--markdown-only`） |
| **Cursor / Windsurf / Copilot / 受限 IDE** | `.cursor/rules/`、`.windsurfrules`、`copilot-instructions.md` | **不允许（仅纯 Markdown）** | `none` 或单份 `<=35L` | `scripts/install-skill.sh --target custom --dest <目录> --markdown-only` |

---

## 发给新工具助手的安装提示词（直接复制）

把 `<MAKEAUSEFULSLOP_PATH>` 换成你本机仓库绝对路径，发给任何你想接入的 AI 工具：

```text
请把 `<MAKEAUSEFULSLOP_PATH>/skills/make-a-useful-slop/` 里的技能装到当前工具的全局加载路径里。严格遵守下面 5 条，不要自由发挥：

1. 只管安装接线，禁止改写规则内容：
   - 原样使用 `SKILL.md`、`profiles/*`、`procedures/*`、`.guardrails/*` 与 `templates/*`，不要改写、合并、润色或扩充。
   - 如果当前工具需要专用入口文件（如 `.mdc`、`plugin.json`、`openai.yaml`、`GEMINI.md`/`AGENTS.md` 指针），只准写一个 <=15 行的简单路由指针指向 `make-a-useful-slop`，不要把流程和规则抄进入口文件。

2. 不要改源仓库，默认复制一份独立副本：
   - 不要修改 `<MAKEAUSEFULSLOP_PATH>` 里的任何文件。
   - 默认复制过去（除非我明确说建软链接，否则别建 symlink）。

3. 只留当前工具这一份 adapter：
   - 只保留 `adapters/` 里对应当前工具的那一个文件（`gemini.md`、`claude.md` 或 `codex.md`），删掉另外两份。
   - 如果是列表外的新工具，最多写一份 <=35 行的 adapter（只说明 `Light`/`Standard`/`Deep` 三档能力怎么对应、以及如何开全新的只读审稿子代理），不要写死具体模型版本号。

4. 按是否允许脚本分流：
   - 当前工具允许技能目录带脚本：原样复制 `resources/`，并用 `diff -rq -x .DS_Store` 确认它和源仓 `.guardrails`、`templates` 完全一致（0 diff）。
   - 当前工具只认纯 Markdown 规则：不要复制 `resources/`（目标目录里不能有任何 `.sh`/`.py`/`.json`/`.toml`/`.yml`/`.mjs`），并记下环境变量 `MAKEAUSEFULSLOP_HOME=<MAKEAUSEFULSLOP_PATH>`，方便 `bootstrap.md` 和 `guardrail-forger.md` 从源仓拷模板。

5. 回复控制在 20 行以内：
   - 只汇报 4 件事：写了哪些文件、0-diff 或纯 Markdown 检查结果、这里怎么调用/开关这个技能、以及一句话说明能力短板（如不支持全新只读跨模型子代理时，提醒 `audit_required=true` 与 `strict` 改动需要换另一家工具复审；如缺乏浏览器/运行时端到端工具，提醒 `slop-audit` 需诚实标明未覆盖真机交互）。
```
