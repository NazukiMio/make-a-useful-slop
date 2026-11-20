<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Claude Code 启动指南

本目录适配 **Claude Code**（CLI、桌面端、IDE 插件均适用）。共用流程与 4 个技能始终保留在 `.allcodeisslop/`，目标仓不复制、不符号链接任何 `SKILL.md`，也不需要 `.claude/skills/`。

| 文件 | 作用 |
| :--- | :--- |
| `mount/CLAUDE.md` | 3 行薄入口，Claude Code 启动时自动加载，引导读取 `.harness/claude/TIERS.md` |
| `TIERS.md` | 能力档位、原生子代理、独立审计与降级披露（≤35 行） |

## 挂载到目标项目（一次性操作）

假设母仓位于 `$BLUEPRINT`，目标项目位于 `$TARGET`：

```bash
mkdir -p "$TARGET/.harness/claude"
cp -R "$BLUEPRINT/.allcodeisslop" "$BLUEPRINT/.guardrails" "$BLUEPRINT/templates" "$TARGET/"
cp "$BLUEPRINT/.harness/claude/TIERS.md" "$TARGET/.harness/claude/TIERS.md"
if [ -e "$TARGET/CLAUDE.md" ]; then printf '\n' >>"$TARGET/CLAUDE.md"; cat "$BLUEPRINT/.harness/claude/mount/CLAUDE.md" >>"$TARGET/CLAUDE.md"; else cp "$BLUEPRINT/.harness/claude/mount/CLAUDE.md" "$TARGET/CLAUDE.md"; fi
git -C "$TARGET" config core.hooksPath .guardrails
```

1. 在 `$TARGET/.harness/claude/TIERS.md` 标题下补一行版本锚点并一起纳入 Git：
   ```markdown
   > 来源提交：<AllCodeIsSlop 完整 Git SHA>
   ```
2. 若 `$TARGET` 已有自己的 `CLAUDE.md`，上面的命令只在末尾追加入口段落，不覆盖原内容（原内容不得与 `.allcodeisslop/ORCHESTRATOR.md` 三条 MUST 冲突）。
3. `CLAUDE.md` 只放在**目标项目**根目录；母仓根目录禁止出现 `CLAUDE.md` 或 `.claude/`。

## 独立审计与降级

- 审计由 Claude Code 原生子代理执行：每次新建、不 fork 主会话、只授予只读工具。
- Claude Code 单端只能使用同一模型家族，审计会换用不同能力档位或变体并标记「降级放行」。涉及认证、加密或并发的高危改动，建议再用 Codex 或 Gemini 端做一次跨端复审。

## 首句启动词（直接复制发送）

- **新项目 / 跨模块大改动（Tier 2）**：
  > 先读取 `.harness/claude/TIERS.md`，再按其中指引启动 AllCodeIsSlop（Tier 2）：先完成 Phase 0 与 Phase 1 规格后在 Gate 1 停下等我批准。我的需求是：`<在此描述需求>`
- **1–3 文件小修或单模块改动（Tier 1）**：
  > 先读取 `.harness/claude/TIERS.md`，再按其中指引走 Tier 1 快速通道处理：`<在此描述问题或需求>`
