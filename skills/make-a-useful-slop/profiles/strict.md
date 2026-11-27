# Strict（高危后端、资金账本、多租户与核心公共库）

在 `product-critique.md` 五个检查时机、「请你决定的问题」与 5 项产品可用性检查基础上，强制开启全套防篡改（`gitleaks`、`gate2.sha`、`manifest.sha256`、`.guardrails/verify.sh`，即锁定门禁设置），且**任何代码改动按已订 `security` 档位叠加安全检查**（默认 `security:full` 即全文件 `procedures/security-check.md`；不回显的要求只针对凭据与隐私字段，不影响常规报错）。

## 强制生命周期（阶段 0–5 + 五个检查时机）
| 阶段 / 时机 | 输入 | AI 自己做的事 | 出口 |
| :--- | :--- | :--- | :--- |
| 0 初始化 | 重度套餐（`preset=heavy`） | `procedures/bootstrap.md` | 提交门禁 + `preset=heavy` + `gate2.sha` + 强制 `gitleaks` + 建议 CI `CODEOWNERS` |
| 1 开工前 | 用户想法 | `procedures/product-critique.md`「开工前」（单点小修先写边界失败测试） | **方向确认问题** + `01-scope.md` + 含威胁边界的 `02-arch.md` |
| 2 锁定门禁设置 | `02-arch.md` | `procedures/guardrail-forger.md`（仅 strict 做 `/tmp` 试验与锁定） | 锁定 `gate2.sha`、`gate2-init.sha` 与含 `profile` 的 `manifest.sha256` |
| 3 体验迭代 | 已锁定门禁 | 为 `[KEEP]` 建边界测试；「首版跑通后」体验自检 + 「功能越加越多时」先停下 | 零抑制符、零废话注释、测试全通过 |
| 4 分工双审 | 真实证据 + HEAD | 验证方跑单测/剧本正常流程与 `.guardrails/verify.sh`；只读审稿人**不重跑已通过项**，专攻 5 项可用性检查 + 按已订档位的安全检查（<=2 轮） | `profile_level == "strict"`、`overall_pass == true`、`BLOCK` 由 AI 修好、`PASS` |
| 5 交付 | 双重检查通过 | 交付可运行产物、怎么试、请你决定的问题（`NEEDS_DECISION`）与审稿模型披露 | 用户验收；同类问题返工两次按「同类问题返工两次时」固化 |

## 规则
- 任何代码改动交付前都必须重跑 `.guardrails/verify.sh`（小修可带 `--since`）并完成全新只读的可用性 + 安全双审（用户把 `security` 降为轻度或退订时，按 `slop-audit.md` 对应处理，变更已记在 `decisions.md`），不能口头自查放行。
- 无法跨模型家族/跨配额池审稿时必须写明降级并提示用户复审；远端防篡改推荐开启受保护分支 CI + `CODEOWNERS` 锁定 `.guardrails/`。
