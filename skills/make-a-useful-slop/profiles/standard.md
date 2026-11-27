# Standard（日常工具、UI、CLI 与持续迭代项目默认档）

轻量代码卫生 + **5 个开发进度拐点自动推送 PM 决策单** + **5 项产品可用性硬检**；**全面免去 Stage 2 `/tmp` 探针与 SHA 封存仪式**，只保留基线 linter 与 `.guardrails/commit-gate.sh`，触及明确安全边界再按需叠加 `procedures/security-check.md`。

## 按改动量级调节打磨强度（防过度思考反降质量）
- **局部小修（1–3 文件、无新需求/无架构改动）**：
  1. 先复现问题或写 1 个失败测试（红），再用最小改动转绿。
  2. 执行 `.guardrails/commit-gate.sh`，交付前跑 `.guardrails/verify.sh`（已封存仓加 `--since <任务前基线SHA>`）。
  3. 仅当改动触及鉴权/权限/资金/隐私/公网写或 `audit_required == true` 时拉起只读审稿人；否则 0 轮重型审稿。

## 新项目 / 新特性 / 存量项目接入（人类当 PM，Agent 环内自闭环）
| 阶段 / 拐点 | 输入 | Agent 环内动作 | 推给 PM / 出口 |
| :--- | :--- | :--- | :--- |
| 0 初始化 | 中度套餐（`preset=medium`） | `procedures/bootstrap.md` | `.guardrails/profile` + 已验证的提交门禁 |
| 1 意图成形 | 人类想法或存量仓 | `procedures/product-critique.md` 拐点 1（按已订 `critique` 档位：`brief` 简版，`full` 加五维批判） | **方向拍板单**（`01-scope.md` / `02-arch.md` / `deferred.md`），确认前禁写码 |
| 2 护栏减负 | `02-arch.md` | `procedures/guardrail-forger.md` Mode A（只写基线 linter 配置，免 `/tmp` 探针与封存） | 已提交 lint 配置，立即开干 |
| 3 体验迭代 | 首版主流程跑通 | **拐点 2** 自跑零文档盲用 + **拐点 3** 反 ADHD 刹车（膨胀项仅进 `deferred.md`） | **首版体验简报 + 补强选择题**；先打磨顺手再扩功能 |
| 4 去重审稿 | 可运行代码 | 验证方跑单测/lint/剧本 happy-path；全新只读审稿人**不重跑已绿项**，专攻 5 项产品可用性硬检 + Day-2 + 坏味道（安全按已订档位：`security:light` 由主会话按清单自查，`security:full` 且涉高危时审稿人叠加 `security-check.md`） | 实锤 `BLOCK` 环内修通复审（<=2 轮），仅交 `NEEDS_DECISION` 与 `PASS` |
| 5 交付 PM | 审稿 `PASS` | 汇报现在能做什么、怎么试与待拍板建议（**禁糊原始 lint/SHA 日志**） | PM 验收；同类问题 >=2 次按拐点 5 固化 |
