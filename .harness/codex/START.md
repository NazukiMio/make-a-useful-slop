<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Codex 启动指南

本目录适配 **Codex**。为避免覆盖目标项目已有的 `AGENTS.md`，Codex 适配包**不提供根目录 `AGENTS.md`**，而是通过会话首句显式引导读取 `.harness/codex/TIERS.md`。

## 挂载到目标项目（一次性操作）

假设母仓位于 `$BLUEPRINT`，目标项目位于 `$TARGET`：

```bash
mkdir -p "$TARGET/.harness/codex"
cp -R "$BLUEPRINT/.allcodeisslop" "$BLUEPRINT/.guardrails" "$BLUEPRINT/templates" "$TARGET/"
cp "$BLUEPRINT/.harness/codex/TIERS.md" "$TARGET/.harness/codex/TIERS.md"
git -C "$TARGET" config core.hooksPath .guardrails
```

1. 在 `$TARGET/.harness/codex/TIERS.md` 标题下补一行版本锚点并一起纳入 Git：
   ```markdown
   > 来源提交：<AllCodeIsSlop 完整 Git SHA>
   ```
2. 若 `$TARGET` 已有自己的 `AGENTS.md`，可原样保留（只要不与 `.allcodeisslop/ORCHESTRATOR.md` 三条 MUST 冲突即可）。

## 首句启动词（直接复制发送）

- **新项目 / 跨模块大改动（Tier 2）**：
  > 先读取 `.harness/codex/TIERS.md`，再按其中指引启动 AllCodeIsSlop（Tier 2）：先完成 Phase 0 与 Phase 1 规格后在 Gate 1 停下等我批准。我的需求是：`<在此描述需求>`
- **1–3 文件小修或单模块改动（Tier 1）**：
  > 先读取 `.harness/codex/TIERS.md`，再按其中指引走 Tier 1 快速通道处理：`<在此描述问题或需求>`
