# Strict（高危后端、资金账本、多租户与核心公共库）

在 `product-critique.md` 五拐点、PM 决策单与 5 项产品可用性硬检基础上，强制开启全套物理防篡改（`gitleaks`、`gate2.sha`、`manifest.sha256`、`.guardrails/verify.sh`），且**任何代码改动按已订 `security` 档位叠加安全检查**（默认 `security:full` 即全文件 `procedures/security-check.md`）（注意防回显仅限凭据与隐私字段，禁反噬常规报错）。

## 强制生命周期（阶段 0–5 + 五拐点推送）
| 阶段 / 拐点 | 输入 | Agent 环内动作 | 出口 |
| :--- | :--- | :--- | :--- |
| 0 初始化 | 重度套餐（`preset=heavy`） | `procedures/bootstrap.md` | 提交门禁 + `preset=heavy` + `gate2.sha` + 强制 `gitleaks` + 建议 CI `CODEOWNERS` |
| 1 意图成形 | 人类想法 | `procedures/product-critique.md` 拐点 1（单点小修先写边界失败测试） | **方向拍板单** + `01-scope.md` + 含威胁边界的 `02-arch.md` |
| 2 护栏封存 | `02-arch.md` | `procedures/guardrail-forger.md`（仅 strict 跑 `/tmp` 探针与封存） | 锁定 `gate2.sha`、`gate2-init.sha` 与含 `profile` 的 `manifest.sha256` |
| 3 体验迭代 | 已锁定护栏 | 为 `[KEEP]` 建边界测试；**拐点 2** 首版体验自检 + **拐点 3** 反 ADHD 刹车 | 零抑制符、零废话注释、测试全绿 |
| 4 去重双审 | 真实证据 + HEAD | 验证方跑单测/剧本 happy-path 与 `.guardrails/verify.sh`；只读审稿人**不重跑已绿项**，专攻 5 项可用性硬检 + 按已订档位的安全检查（<=2 轮） | `profile_level == "strict"`、`overall_pass == true`、`BLOCK` 环内修通、`PASS` |
| 5 交付 PM | 双重闭环通过 | 交付可运行产物、怎么试、待拍板 `NEEDS_DECISION` 与审稿模型披露 | PM 验收；同类问题 >=2 次走拐点 5 固化 |

## 铁律
- 任何代码改动交付前都必须重跑 `.guardrails/verify.sh`（小修可带 `--since`）并完成全新只读可用性+安全双审（用户把 `security` 降为轻度或退订时，按 `slop-audit.md` 对应处理，变更已记在 `decisions.md`），绝不口头自查放行。
- 无法跨模型家族/跨配额池审稿时必须显式标明降级并提示人类复审；远端防篡改推荐开启受保护分支 CI + `CODEOWNERS` 锁定 `.guardrails/`。
