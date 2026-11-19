<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Gemini / Antigravity 启动指南

本目录适配 **Antigravity IDE / CLI** 与 **Gemini CLI**。共用流程与 4 个技能始终保留在 `.allcodeisslop/`，目标仓不复制多份技能文件。

## Antigravity 与 Gemini CLI 的文件区别

| 文件 | 生效端 | 作用 |
| :--- | :--- | :--- |
| `GEMINI.md` | 两者均读 | 3 行薄入口，引导加载 `.harness/gemini/TIERS.md` |
| `.agents/skills.json` | **仅 Antigravity** | 5 行零复制配置，将 `.allcodeisslop/skills` 纳入 Antigravity 原生渐进式技能发现 |
| `.gemini/settings.json` 与 `.geminiignore` | **仅 Gemini CLI** | 配置 `fileName: GEMINI.md` 与忽略别端入口（Antigravity 不读取这两份文件） |

## 挂载到目标项目（一次性操作）

假设母仓位于 `$BLUEPRINT`，目标项目位于 `$TARGET`：

```bash
mkdir -p "$TARGET/.harness/gemini"
cp -R "$BLUEPRINT/.allcodeisslop" "$BLUEPRINT/.guardrails" "$BLUEPRINT/templates" "$TARGET/"
cp "$BLUEPRINT/.harness/gemini/TIERS.md" "$TARGET/.harness/gemini/TIERS.md"
cp -R "$BLUEPRINT/.harness/gemini/mount/." "$TARGET/"
git -C "$TARGET" config core.hooksPath .guardrails
```

在 `$TARGET/.harness/gemini/TIERS.md` 标题下补一行版本锚点并提交：

```markdown
> 来源提交：<AllCodeIsSlop 完整 Git SHA>
```

## 首句启动词（直接复制发送）

- **新项目 / 跨模块大改动（Tier 2）**：
  > 请按 `.harness/gemini/TIERS.md` 与 `.allcodeisslop/ORCHESTRATOR.md` 启动 AllCodeIsSlop（Tier 2）：先完成 Phase 0 与 Phase 1 规格后在 Gate 1 停下等我批准。我的需求是：`<在此描述需求>`
- **1–3 文件小修或单模块改动（Tier 1）**：
  > 请按 `.harness/gemini/TIERS.md` 与 `.allcodeisslop/ORCHESTRATOR.md` 走 Tier 1 快速通道处理：`<在此描述问题或需求>`
