# 标准档（Standard；也叫中度 / medium）

日常工具、UI、CLI 与持续迭代项目的默认档。整体流程按 `SKILL.md` 的路由与已订模块走，本档只有下面几条自己的做法。

- **局部小修（1–3 个文件、没有新需求、不动架构）**：先复现问题或写 1 个失败测试，再用最小改动让它通过；提交走 `.guardrails/commit-gate.sh`，交付前跑 `.guardrails/verify.sh`（门禁已锁定的仓加 `--since <任务前基线SHA>`）。只有改动碰到鉴权/权限/资金/隐私/公网写或 `audit_required == true` 才派审稿。
- **基础护栏**：初始化走 `bootstrap.md`（`preset=medium`），lint 只按 `guardrail-forger.md` 第一节写基线配置；不做 `/tmp` 临时试验，也不锁定门禁设置（设了 `high_risk_paths` 时例外，按 `bootstrap.md` 第 6 步锁定）。
- **新项目、新特性**：方向确认前不写源码；首版主流程跑通后，先按 `product-critique.md`「首版跑通后」把体验打磨顺再加功能，新增项只进 `deferred.md`。
- **安全**：订 `security:light` 时由主会话按 `security-check.md` 轻度清单自查；订 `security:full` 且改动涉及高危时，审稿人叠加 `security-check.md` 全文。
