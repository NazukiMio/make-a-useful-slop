---
name: make-a-useful-slop
description: Use when planning, coding, reviewing, or gating a repository under MakeAUsefulSlop v0.7.0 (product critique, scope control, evidence-first review, and on-demand security).
---
# MakeAUsefulSlop v0.7.0

套餐有三档：轻度（light）、标准（Standard，也叫中度、medium）、严格（Strict，也叫重度、heavy）；用户用哪种叫法都算同一档，对用户统一说「轻度 / 标准 / 严格」。先读 `.guardrails/profile`（`preset=medium|heavy`，可选 `modules=`、`high_risk_paths=`；无 `modules=` 即用套餐默认模块）、`docs/spec/decisions.md` 与用户级 `prefs.json`；轻度没有 profile，记在 `decisions.md` 并走 `procedures/lite.md`。profile 缺失/无效或未定汇报方式时先走 `procedures/onboarding.md`（只读审计可先按推荐套餐进行，在「请你决定的问题」里补问；只读审稿人与子代理不定档）。

## 核心规则（用户只做产品决定，其余由 AI 自己完成）
1. **用户只做产品决定**：不要求用户记命令或自己催审计；门禁、验证、独立审稿和修好有复现证据的问题都由 AI 自己完成，只在 `product-critique.md` 的五个检查时机提出 `1–3` 个带推荐项的「请你决定的问题」。给用户的一切汇报按 `prefs.json` 的汇报方式和回复语言说话，未定时用大白话；BLOCK / NEEDS_DECISION / PASS、方括号标签、模块 id 与文件名只在 AI 之间使用，对用户要翻成「对你有什么影响」。
2. **先把主流程做顺，再加新功能**：遇到计划外功能先停下，说明它对主流程的干扰，记进搁置清单 `docs/spec/deferred.md`。
3. MUST NOT 读取 `docs/spec/deferred.md`（读了容易顺手做掉；仅用户明确点名回顾时可读）。密钥文件（`.env`、私钥）只看变量名：用 `cut -s -d= -f1 .env` 或看 `.env.example`；要看值先说明原因并等用户同意。
4. 只加载套餐对应的档位（标准读 `profiles/standard.md`；严格先读它再读 `profiles/strict.md`），**未订的模块不执行**；Coder MUST NOT 修改 `.guardrails/`、linter 配置或 `.github/workflows/`（例外：按 forger/bootstrap 经用户同意运行 `.guardrails/reseal.sh` 重新锁定门禁设置；用户要求增减模块时按 `onboarding.md` 改 profile 的 `modules=` 行，门禁已锁定的仓改 profile 也走 `reseal.sh`）。

## 路由与按需过程
| 用户意图 | 第一步 |
| :--- | :--- |
| 首次在本项目使用 / 未定汇报方式 | `procedures/onboarding.md`（已带具体任务时：套餐缺失先定档；只缺汇报方式则把该题并入此任务的第一次提问或汇报，不单独打断小修） |
| 新项目、新特性 | 订了 `critique` 走 `product-critique.md`「开工前」（`brief` 走简版；轻度套餐按 `lite.md` 只问一次体检邀请） |
| 审计 / 体检 / review 已有项目 | `product-critique.md`「接手已有项目时」（用户已明说即视为同意，不再追问，也不受套餐限制），再 `slop-audit.md` |
| 修 bug、小改 | 档位里的小修流程（见 profile） |
| 交付、收尾 | 构建验证；本轮改过代码且仓里有 `.guardrails/` 时，宣布完成前先提交并跑 `.guardrails/verify.sh`（订了 `delivery` 时插件会自动核对，没过先退回给你补救一次；订了 `review` 的新功能还会核对有没有派审稿）；再报下方「交付三件事」 |

- 若技能内 `adapters/` 存在文件，直接读取其中唯一文件（勿凭客户端名称猜测路径）。最小改动；优先删减而非包一层；不写解释性废话注释，防止下一位审稿者被注释带偏。
- 模块 → 文件（未订不加载）：`critique` → `product-critique.md`；`review` → `slop-audit.md`；`security:light` → `security-check.md` 轻度清单，`security:full` → 全文件；`delivery` 由插件执行；`structure` → `structure-check.md`；`prompt` → `prompt-check.md`（只在开这个模块、改到 `prompt-budget` 的 `limit` 覆盖的文件、或门禁报它的错时读）。其余按需：`onboarding.md`、`lite.md`、`bootstrap.md`、`guardrail-forger.md`、`lang-forge.md`、`verify-forge.md`，派子代理、做构建验证或审稿前读 `team.md`；`plugin-forge.md` 与 `model-routing.md` 仅在用户主动提出时加载。

## 实现与交付
- 安全检查按已订档位走（不为了安全把普通报错改得让人看不懂）；未订但项目碰到账号/资金/隐私时按 `onboarding.md` 提醒一次；标准档局部小修免审稿。
- 验证时把原始输出按 `team.md` 落盘到 `artifacts/`，不造无 Schema 的自证文件；订了 `review` 时，审稿分工、审什么、怎么判按 `slop-audit.md`：有复现证据的问题由 AI 修好再审，只把要用户决定的事交给用户。
- 交付只报三件事：现在能做什么与怎么亲自试、请你决定的取舍建议（若有）、以及可复核的运行/审稿依据（禁止把原始 lint/SHA 日志直接贴给用户）。
