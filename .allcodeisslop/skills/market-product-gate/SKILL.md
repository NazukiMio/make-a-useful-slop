---
name: market-product-gate
description: Use when starting a new product or large feature, to strip self-indulgent scope and freeze architecture into two short specs before any code.
---
# market-product-gate

## 步骤
1. 检索 1–2 个真实同类产品（开源或商业），记录各自做对与做错之处；只取架构思路，不抄代码。
2. 对每个候选功能做剥离测试，标记 `[CUT]`（删除）、`[DEFER]`（推迟）或 `[KEEP]`（保留）。去掉后用户仍能完成核心任务的功能，不得 `[KEEP]`。
3. 写 `docs/spec/01-scope.md`（≤60 行）：目标用户、核心任务、`[KEEP]` 清单、明确不做的清单、验收信号。
4. 写 `docs/spec/02-arch.md`（≤80 行），必须包含：
   - 技术栈与真实目录树；
   - 允许的 import 方向（目录依赖有向图）；
   - 状态迁移与关键数据流；
   - 威胁边界（信任域、鉴权点、并发共享状态）；
   - 每条边界违规时 lint 报错应指向的正确模块。
5. 不写其他文档，不写源码，然后交回编排者等待人类批准。

## 判据
- 每个 `[KEEP]` 必须对应一个可观察的验收信号。
- 架构图中每条禁止方向都能被 Forger 翻译成 lint 规则；翻译不了的，改写成可检查的形式。
