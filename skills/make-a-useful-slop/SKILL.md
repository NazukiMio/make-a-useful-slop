---
name: make-a-useful-slop
description: Use when planning, coding, reviewing, or gating a repository under MakeAUsefulSlop v5.0 (product critique, anti-ADHD scope control, evidence-first slop review, and on-demand security).
---
# MakeAUsefulSlop v5.0

先读 `.guardrails/profile`（`level=standard|strict`，可选 `high_risk_paths=...`）；若缺失或无效，请人类选 `standard`（日常前端/UI/CLI/通用工具）或 `strict`（鉴权/资金/隐私/核心库）并运行 `procedures/bootstrap.md`（一次性草稿可跳过本技能）。

## 核心铁律
1. **代码后行，测试与体验先走**；遇到计划外“顺便加一个/抽象一层”，先踩刹车质疑，默认追加进 `docs/spec/deferred.md` 冷处理，不讨好堆功能。
2. MUST NOT 读取 `docs/human/`、首行含 `<!-- HUMAN-ONLY` 的文件，或 `docs/spec/deferred.md`（冷存储，仅当人类明确点名回顾推后想法时才可读）。
3. 仅加载与 `.guardrails/profile` 匹配的唯一档位（`profiles/standard.md` 或 `profiles/strict.md`）；Coder MUST NOT 修改 `.guardrails/`、linter 配置或 `.github/workflows/`。

## 路由与按需过程
- 若技能内 `adapters/` 存在文件，直接读取其中唯一文件（勿凭客户端名称猜测路径）。
- 最小改动；优先删减而非包一层；不写解释性废话注释，防止下一位审稿者被注释带偏。
- 按需加载：`procedures/bootstrap.md`、`procedures/product-critique.md`、`procedures/guardrail-forger.md`、`procedures/lang-forge.md`、`procedures/verify-forge.md`、`procedures/slop-audit.md`、`procedures/security-check.md`、`procedures/plugin-forge.md`、`procedures/model-routing.md`（自配 API / 无法自动识别配额时按需配置临时项目路由）。

## 实现与交付
- 先按档位和任务类型分流。standard 的低风险局部小修可免审，新项目、新特性、阶段里程碑和 strict 代码改动须独立审稿。涉及安全边界、命中高危路径（`audit_required=true`）或 strict 代码改动，须由独立审稿人叠加安全核查。
- 新功能首次跑通时，若仍有会改变用户下一步操作的取舍，展示实际输出或可操作预览，说明选择的影响。暂停依赖该选择的工作；用户决定后更新原验收样例，用同一输入重跑并展示结果。已约定的行为直接验证。
- 应审任务须能定位本次独立审稿人的原生回复，核对其审过的版本、变更范围和结论。缺回复、仅有旧回复或合格审稿人不可用时标为「待审」。`BLOCK` 退回修复并复审，`NEEDS_DECISION` 说明待人决定的具体问题，覆盖当前变更的 `PASS` 才满足审稿条件。
- 交付先说用户现在能做什么、怎么亲自试，以及影响使用的限制或待决定事项。把运行证据和适用的审稿回复附在对应结论后。
