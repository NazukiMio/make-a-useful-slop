---
name: make-a-useful-slop
description: Use when planning, coding, reviewing, or gating a repository under MakeAUsefulSlop v0.5.1 (product critique, anti-ADHD scope control, evidence-first slop review, and on-demand security).
---
# MakeAUsefulSlop v0.5.1

先读 `.guardrails/profile`（`level=standard|strict`，可选 `high_risk_paths=...`）；若缺失或无效，请人类选 `standard`（日常工具/UI/后端）或 `strict`（鉴权/资金/隐私/核心库）并运行 `procedures/bootstrap.md`（一次性小脚本可跳过本技能）。

## 核心铁律（人类当 PM，Agent 环内自闭环）
1. **人类只当产品经理拍板**：不要求用户记命令或自己催审计；机械门禁、验证、独立审稿与实锤修 Bug 全留在 Agent 环内，仅在**开发进度拐点**推送 `1–3` 项带推荐默认项的「PM 决策单」。
2. **代码后行，体验先走**：遇到计划外功能先踩刹车，说明对主流程干扰后冷存 `docs/spec/deferred.md`。
3. MUST NOT 读取 `docs/human/`、首行含 `<!-- HUMAN-ONLY` 的文件，或 `docs/spec/deferred.md`（仅人类明确点名回顾时可读）。
4. 仅加载与 `.guardrails/profile` 匹配的唯一档位（`profiles/standard.md` 或 `profiles/strict.md`）；Coder MUST NOT 修改 `.guardrails/`、linter 配置或 `.github/workflows/`。

## 路由与按需过程
- 若技能内 `adapters/` 存在文件，直接读取其中唯一文件（勿凭客户端名称猜测路径）。
- 最小改动；优先删减而非包一层；不写解释性废话注释，防止下一位审稿者被注释带偏。
- 按需加载：`procedures/bootstrap.md`、`procedures/product-critique.md`、`procedures/guardrail-forger.md`、`procedures/lang-forge.md`、`procedures/verify-forge.md`、`procedures/slop-audit.md`、`procedures/security-check.md`、`procedures/plugin-forge.md`、`procedures/model-routing.md`（自配 API 时按需配置临时项目路由）。

## 实现与交付
- 按开发进度拐点自动推进：`standard` 局部小修免重审；新项目/新特性/存量审计在 `product-critique.md` 五拐点自动触发体检、体验简报与刹车。仅在触及鉴权/资金/隐私/公网写或 `strict` 时按需叠加 `security-check.md`（防安全洁癖反噬常规可用性）。
- 构建验证方与独立审稿人禁止重复跑已绿 happy-path；审稿人专攻「5 项产品可用性硬检 + Day-2 缺口 + 代码坏味道 + 按需安全」，实锤 `BLOCK` 环内修通复审，仅把 `NEEDS_DECISION` 与覆盖当前版本的 `PASS` 证据交由 PM 拍板。
- 交付只报三件事：现在能做什么与怎么亲自试、待 PM 拍板的取舍建议（若有）、以及可复核的运行/审稿依据（禁止把原始 lint/SHA 日志直接糊给用户）。
