# Strict（高危后端、资金账本、多租户与核心公共库）

在 `product-critique.md` 与 `slop-audit.md` 基础上，强制开启全套物理防篡改（`gitleaks`、`gate2.sha`、`manifest.sha256`、`.guardrails/verify.sh`），且**任何代码改动无条件叠加 `procedures/security-check.md`**。

## 强制生命周期（阶段 0–5）
若当前以独立技能运行且本机未记拒绝，可在定级阶段按 `procedures/plugin-forge.md` 轻问一次是否升级插件（单次审计不打扰）。
| 阶段 | 输入 | 动作 | 出口 |
| :--- | :--- | :--- | :--- |
| 0 初始化 | 人类定级 strict | `procedures/bootstrap.md` | 已验证的提交门禁 + `level=strict` + `gate2.sha` + 强制 `gitleaks` + 建议 CI `CODEOWNERS` |
| 1 砍需求 | 人类想法 | `procedures/product-critique.md`（单点小修先写边界失败测试） | `01-scope.md` + 含威胁边界的 `02-arch.md` |
| **Gate 1** | 新特性/架构 | **停下来等人类明确批准** | 批准前禁止写源码 |
| 2 护栏 | `02-arch.md` | `procedures/guardrail-forger.md` / `lang-forge.md` | 锁定 `gate2.sha`、`gate2-init.sha` 与含 `profile` 的 `manifest.sha256` |
| 3 实现 | 已锁定护栏 | 为每条 `[KEEP]` 建边界测试；遵守**反 ADHD 刹车**；每次提交过门禁 | 零抑制符、零废话注释、测试全绿 |
| 4 审稿 | **真实证据 + HEAD** | 按 `docs/spec/verify-playbook.md`（缺则 `verify-forge.md` 生成）实跑并执行 `.guardrails/verify.sh`，再派只读审稿人跑 `slop-audit.md` + `security-check.md` | `profile_level == "strict"`、`overall_pass == true` 且裁决 `PASS` |
| 5 交付 | 双重闭环通过 | 交付可运行产物、运行证据与审稿模型披露 | 人类验收；同类语法错 >=2 次走 Mode B |

## 铁律
- 任何代码改动交付前都必须重跑 `.guardrails/verify.sh`（小修可带 `--since`）并完成全新只读审稿 + 安全核查，绝不口头自查放行。
- 无法跨模型家族/跨配额池审稿时必须显式标明降级并提示人类复审；远端防篡改推荐开启受保护分支 CI + `CODEOWNERS` 锁定 `.guardrails/`。
