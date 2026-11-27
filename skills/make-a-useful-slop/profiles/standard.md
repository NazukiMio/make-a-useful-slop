# Standard（日常工具、UI、CLI 与持续迭代项目默认档）

轻量代码卫生 + **五个检查时机自动提出「请你决定的问题」** + **5 项产品可用性检查**；**不做 Stage 2 的 `/tmp` 临时试验，也不锁定门禁设置**，只保留基线 linter 与 `.guardrails/commit-gate.sh`，碰到明确的安全边界再按需叠加 `procedures/security-check.md`。

## 按改动大小调节打磨强度（想太多反而降质量）
- **局部小修（1–3 文件、无新需求/无架构改动）**：
  1. 先复现问题或写 1 个失败测试，再用最小改动让它通过。
  2. 执行 `.guardrails/commit-gate.sh`，交付前跑 `.guardrails/verify.sh`（门禁已锁定的仓加 `--since <任务前基线SHA>`）。
  3. 仅当改动碰到鉴权/权限/资金/隐私/公网写或 `audit_required == true` 时拉起只读审稿人；否则不做重型审稿。

## 新项目 / 新特性 / 接手已有项目（用户只做产品决定，其余 AI 自己完成）
| 阶段 / 时机 | 输入 | AI 自己做的事 | 交给用户 / 出口 |
| :--- | :--- | :--- | :--- |
| 0 初始化 | 中度套餐（`preset=medium`） | `procedures/bootstrap.md` | `.guardrails/profile` + 已验证的提交门禁 |
| 1 开工前 | 用户想法或已有仓 | `procedures/product-critique.md`「开工前」（按已订 `critique` 档位：`brief` 简版，`full` 加五问） | **方向确认问题**（`01-scope.md` / `02-arch.md` / `deferred.md`），确认前不写码 |
| 2 基础护栏 | `02-arch.md` | `procedures/guardrail-forger.md` 第一节（只写基线 linter 配置，不做 `/tmp` 试验与锁定） | 已提交 lint 配置，马上开工 |
| 3 体验迭代 | 首版主流程跑通 | 「首版跑通后」自己不看说明试用一遍 + 「功能越加越多时」先停下（新增项只进 `deferred.md`） | **首版体验简报 + 改进选择题**；先打磨顺再加功能 |
| 4 分工审稿 | 可运行代码 | 验证方跑单测/lint/剧本正常流程；全新只读审稿人**不重跑已通过项**，专攻 5 项产品可用性检查 + 用了一段时间之后 + 代码隐患（安全按已订档位：`security:light` 由主会话按清单自查，`security:full` 且涉高危时审稿人叠加 `security-check.md`） | 有复现证据的 `BLOCK` 由 AI 修好再审（<=2 轮），只交 `NEEDS_DECISION` 与 `PASS` |
| 5 交付 | 审稿 `PASS` | 汇报现在能做什么、怎么试与请你决定的建议（**不贴原始 lint/SHA 日志**） | 用户验收；同类问题返工两次按「同类问题返工两次时」固化 |
