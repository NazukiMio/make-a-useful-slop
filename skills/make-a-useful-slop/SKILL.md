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
- 按需加载：`procedures/bootstrap.md`、`procedures/product-critique.md`、`procedures/guardrail-forger.md`、`procedures/lang-forge.md`、`procedures/slop-audit.md`、`procedures/security-check.md`。
