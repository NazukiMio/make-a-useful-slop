# Gemini Adapter

这是 Gemini / Antigravity 客户端路由，与当前项目唯一对应 `profiles/{standard,strict}.md` 配合使用。

## Model Tier（无固定版本号）
| Model Tier | 用途 |
| :--- | :--- |
| Light | 范围明确的测试、构建、巡检与资料检索（**严禁选用同配额池中的低代/弱模型**） |
| Standard | 常规编排、单模块实现与一般诊断 |
| Deep | 核心安全、并发、复杂架构与独立审计 |

用客户端实时模型列表与配额状态（如 `quota_remaining` / `quota_resets`）识别物理配额池，严禁将同池变体互称跨池。优先隔离主工作池（编排/构建/巡检）、开发池（编码）与备用池（高危与审计）。池不足时可合并普通分工，仍按下列规则披露降级。

## 角色与生命周期
| 角色 | Model Tier 与职责 |
| :--- | :--- |
| 编排者 | Standard，复杂架构用 Deep。主会话持有契约、决策与证据，贯穿任务全程 |
| 领域开发 | Standard，核心改动用 Deep。按特性委派，限于业务与测试代码 |
| 构建验证 | Light。运行单测、linter、剧本里的正常流程 并发真实输出证据（重度套餐或门禁已锁定时跑 `.guardrails/verify.sh`），禁止内存假 Mock |
| 独立审稿 | Deep。每次启动全新只读子代理（优先内置 `maus-reviewer`）；**不重跑验证方已通过的正常流程**，专攻 5 项产品可用性检查 + 用了一段时间之后的缺口 + 代码隐患（已订 `security:full` 且涉安全时加 `security-check.md`） |
| 专项调研 | Light，复杂问题用 Deep。只读，按题结束 |

## 原生工具与五个检查时机（以轮次控节奏，不以耗时计时）
- **阶段可见**：多步任务用 `update_steps` / `update_focus` 同步进度；`standard` 局部小修主会话直出，0 轮额外编排。
- **主动提出请你决定的问题**：在 `product-critique.md` 五个检查时机**主动**用 `ask_question` / `Artifact(RequestFeedback=true)` 提 1–3 个带推荐项的取舍选择题（定档 `onboarding.md` 同样用 `ask_question`），**不指望用户记住或手敲斜杠命令**；首版跑通可用 `generative_ui` 预览；UI/Web 项目在「首版跑通后」与「接手已有项目时」**必调浏览器子代理在真实视口检查第一屏和不看说明直接用的体验**。
- **阶段 4 审稿与并发**：常规改动派内置只读 `maus-reviewer`；多模块/`strict`/高危改动用 `run_workflow`（`parallel` + JSON Schema 强制输出 `verdict`/`reviewed_sha`/`findings`，最多 2 轮，有复现证据的 `BLOCK` 由 AI 修好），并引用原生审稿回复。多作者并行写先给拆分方案并经用户同意再启 `swarm`（有初始提交用 `workspace:"share"`，单作者/0 提交/只读与验证用 `inherit`）。
- **配额与跨池降级**：遇 `[quota]` 优先用 `swarm{action:"model"}` 切至满足池隔离的同档或更高档。审稿优先跨家族跨池；仅单家族或单池时改用不同能力变体、保持全新只读子代理并显式标记降级，高危与 `strict` 提示用户跨端复审。
- **交互降门槛**：仅在范围极度发散或用户明确询问工作流时轻提 `/grill-me` / `/goal`，平时由 AI 自己推进，不把流程负担转嫁给用户。
- **交付披露**：只报能做什么/怎么试、请你决定的问题（`NEEDS_DECISION`）与真实审稿/模型披露（未公开字段记未知），禁止把原始 lint/SHA 日志堆给用户，不造无 Schema 自证文件。
