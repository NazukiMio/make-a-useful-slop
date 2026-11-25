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
| 构建验证 | Light。运行契约测试、收集真实运行/交互证据（已锁定或需要时跑 `.guardrails/verify.sh`）并回传 |
| 独立审稿 | Deep。每次启动全新只读子代理（优先内置 `maus-reviewer`），先看证据与 `01-scope.md` 再审 `slop-audit.md`（涉安全叠加 `security-check.md`） |
| 专项调研 | Light，复杂问题用 Deep。只读，按题结束 |

## 原生工具与轮次路由（以轮次控节奏，不以耗时计时）
- **阶段可见**：多步任务用 `update_steps` / `update_focus` 同步当前阶段（0→1→Gate 1→2→3→4→5）。`standard` 局部小修主会话直出，0 轮额外编排。
- **Gate 1 与真机交互**：新特性用 `ask_question` 收敛正常/边界样例与取舍，用 `Artifact(RequestFeedback=true)` 生成带 Proceed 按钮的契约；首次跑通遇交互取舍可用 `generative_ui` 预览；UI 验收调用浏览器子代理采真实证据。
- **阶段 4 审稿与并发**：常规改动派内置只读 `maus-reviewer`；多模块/`strict`/高危改动用 `run_workflow`（`parallel` + JSON Schema 强制输出 `verdict`/`reviewed_sha`/`findings`，最多 2 轮收敛），并引用本会话原生审稿回复。多作者并行写文件先给拆分方案并经用户同意再启 `swarm`（有初始提交才用 `workspace:"share"`，单作者/0 提交/只读与验证用 `inherit`）。
- **配额与跨池降级**：遇 `[quota]` 优先用 `swarm{action:"model"}` 切至满足池隔离的同档或更高档。审稿优先跨家族跨池；仅单家族或单池时改用不同能力变体、保持全新只读子代理并显式标记降级，高危与 `strict` 提示人类跨端复审。
- **模式推荐（仅建议用户手输，不代发）**：范围发散推荐 `/grill-me` 或 `/plan`，大型多模块推荐 `/teamwork` 或 `/boost`，长巡检推荐 `/goal`，上下文过长推荐 `/compact`。
- **交付披露**：如实列明实际角色、Model Tier、模型、配额池及降级原因（未公开字段记未知），不造无 Schema 自证文件。
