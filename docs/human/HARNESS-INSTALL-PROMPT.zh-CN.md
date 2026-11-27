<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 跨工具安装与接入指南（v0.6.0）

[中文安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md) · [English](HARNESS-INSTALL-PROMPT.md) · [中文快速上手](START.zh-CN.md) · [中文 README](README.zh-CN.md) · [插件规章与通用锻造指南](../plugin-forging.md)

MakeAUsefulSlop 提供**两个层级的安装方式**，按需要选择（互不冲突、可随时保留或升级）：

1. **层级 1：轻量 Skill（独立技能 / 纯 Markdown 规则）**：只安装共享工作流 + 当前端适配器，零 Hook 侵入、开箱即用。适合快速体验、单次代码审计或局部小修；在没有官方插件的客户端上，也作为制作专属插件的起点。
2. **层级 2：Harness 原生 Plugin（中长型项目推荐）**：在同源技能之外，打包宿主专属生命周期 Hook、只读审稿代理与原地升级保护。已有官方包的客户端（Antigravity、Codex、Claude Code）可直接安装；暂无官方包的客户端可先装轻量 Skill，再按 [plugin-forging.md](../plugin-forging.md) 与 [plugin-forge.md](../../skills/make-a-useful-slop/procedures/plugin-forge.md) 引导客户端根据自身能力锻造专属插件。*(中长型项目定级时 Skill 也会轻问一次是否升级，拒绝后记录在本机用户级偏好中，不再重复打扰。)*

## 各工具安装位置、层级与命令

| 工具 | 轻量 Skill（层级 1） | 原生 Plugin（层级 2） | 允许内置脚本？ | 保留 Adapter |
| :--- | :--- | :--- | :--- | :--- |
| **Antigravity** | `bash scripts/install-skill.sh --target antigravity-skill`<br>（`~/.gemini/config/skills/make-a-useful-slop/`） | `bash scripts/install-skill.sh --target antigravity`<br>（`~/.gemini/config/plugins/make-a-useful-slop/`，可选 `--handoff-mode remind\|enforce`；详看 [Antigravity 插件](../antigravity-plugin.md)） | 允许 | `gemini.md` |
| **Codex** | `bash scripts/install-skill.sh --target codex`<br>（`~/.codex/skills/make-a-useful-slop/`） | `bash scripts/install-skill.sh --target codex-plugin --dest <marketplace_dir>`<br>（原地升级加 `--upgrade`；详看 [Codex 插件](../codex-plugin.md)） | 允许 | `codex.md` |
| **Claude Code** | `bash scripts/install-skill.sh --target claude`<br>（`~/.claude/skills/make-a-useful-slop/`） | `bash scripts/install-skill.sh --target claude-plugin --dest <marketplace_dir>`<br>（再执行 `claude plugin marketplace add` 与 `claude plugin install`；原地升级加 `--upgrade`；详看 [Claude Code 插件](../claude-plugin.zh-CN.md)） | 允许 | `claude.md` |
| **Gemini CLI / Extensions** | 纯规则模式加 `--markdown-only` 或用下方提示词 | 若宿主机支持扩展，按下方锻造提示词接入（不可削弱宿主权限检查） | 扩展允许 / 纯 `GEMINI.md` 禁止 | `gemini.md` |
| **Cursor / Windsurf / Copilot / 受限 IDE** | `bash scripts/install-skill.sh --target custom --dest <目录> --markdown-only` | 仅当宿主真实支持插件与 Hook 时才按锻造流程生成；否则保持轻量纯 Markdown Skill | **不允许（仅纯 Markdown）** | `none` 或单份 `<=35L` |

---

## 一、先装轻量 Skill：发给清单外新工具的安装提示词（直接复制）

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

---

## 二、先装 Skill 再升级 / 制作专属插件（发给尚未打包官方插件的客户端）

当目标客户端已装好轻量 Skill（或直接打开了 MakeAUsefulSlop 源仓），把以下提示词发给它，让它严格按统一规章先探明自身能力并出方案：

```text
请读取 `<MAKEAUSEFULSLOP_PATH>/docs/plugin-forging.md` 与 `<MAKEAUSEFULSLOP_PATH>/skills/make-a-useful-slop/procedures/plugin-forge.md`，为当前客户端制定 MakeAUsefulSlop 原生插件升级方案：

1. 先核查当前客户端真实支持的插件规范、生命周期 Hook（特别是工具前钩子是否支持安全弃权而不削弱宿主权限检查）、内置只读子代理、持久化数据目录及工具路由能力；不支持的能力绝不虚构。
2. 严格遵守 `docs/plugin-forging.md` 的非侵入性与可升级性规章：`maus-` 命名空间、非 MAUS 仓零干扰、交付核验复用 `scripts/lib/handoff_core.py`、共享 Skill 保持客户端中立、原地升级保留用户偏好并配套端到端自测。
3. 先输出能力探测矩阵、拟新增/修改文件清单与验证计划（Gate 1），等我批准后再动手实现并把安装目标接入 `scripts/install-skill.sh` 与 `tests/guardrail-selftest/run.sh`。
```
