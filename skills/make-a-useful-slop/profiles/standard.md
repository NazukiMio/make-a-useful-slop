# Standard（日常产品、前端 UI、CLI 与通用工具默认档）

轻量代码卫生（禁对话/偷懒注释、禁随手抑制符、类型与边界 lint、单测）+ 反 ADHD 与品味审稿；**默认免 SHA 封存**，`gitleaks` 有则扫、未装仅提示，触及安全边界再按需加载 `procedures/security-check.md`。

## 按改动量级调节打磨强度（防过度思考反降质量）
- **局部小修（1–3 文件、无新需求/无架构改动）**：
  1. 先复现问题或写 1 个失败测试（红），再用最小改动转绿。
  2. 执行 `.guardrails/commit-gate.sh`（若已设 `high_risk_paths` 或已封存，补跑 `.guardrails/verify.sh --since <任务前基线SHA>`）。
  3. 仅当改动触及认证/权限/资金/隐私/公网写操作或 `audit_required == true` 时，拉起只读审稿人执行 `slop-audit.md` + `security-check.md`；否则不拉多轮重型审稿，避免把小改改复杂。

## 新项目 / 新特性 / 阶段里程碑
仅在进入此中长型路径时，若当前以独立技能运行且本机未记拒绝，按 `procedures/plugin-forge.md` 轻问一次是否升级插件（局部小修与单次审计绝不打扰）。
| 阶段 | 输入 | 动作 | 出口 |
| :--- | :--- | :--- | :--- |
| 0 初始化 | 人类选 standard | `procedures/bootstrap.md` | `.guardrails/profile` + 已验证的提交门禁（无安全需求免封存） |
| 1 砍需求 | 人类想法或已批规格 | `procedures/product-critique.md`（安全初筛、复用已批决定、补齐缺口） | `01-scope.md`、`02-arch.md`、冷存 `deferred.md` |
| **Gate 1** | 核心体验、正常与边界样例、用户可感知的取舍 | **人类明确批准这些结果**；执行方负责最小架构和验证方案 | 批准前禁止写源码 |
| 2 护栏 | `02-arch.md` | `procedures/guardrail-forger.md`（或 `lang-forge.md`） | 配置边界规则与 `/tmp` 探针（仅设高危路径时封存） |
| 3 实现 | 已批范围 | 测试与真机交互对齐 `[KEEP]`；遵守**反 ADHD 刹车**；推后项仅进 `deferred.md` | 零废话注释、零私加功能、测试全绿 |
| 4 审稿 | **真实运行证据** | 按 `docs/spec/verify-playbook.md`（缺则 `procedures/verify-forge.md` 生成）实跑 CLI/UI 与测试，再派独立只读审稿人跑 `slop-audit.md` | 最多 2 轮收敛，有据 `PASS`（缺真环境必声明；涉安全加 `security-check.md`） |
| 5 交付 | 审稿 `PASS` | 交付可运行产物、真实运行/交互证据与改动量统计 | 人类验收；同类语法错 >=2 次走 Mode B |
