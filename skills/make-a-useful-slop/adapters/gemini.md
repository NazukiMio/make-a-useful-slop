# Gemini Adapter

Gemini / Antigravity 客户端的专属做法，与 `profiles/{standard,strict}.md` 配合。Model Tier、角色分工、派活给便宜模型与审稿怎么派见 `procedures/team.md`（派子代理、做构建验证或审稿前读）。

- **Model Tier 与配额池**：用客户端实时模型列表与配额状态（如 `quota_remaining` / `quota_resets`）识别物理配额池，同池变体不能互称跨池；Light 档严禁选同池的低代弱模型。优先隔离主工作池（编排/构建/巡检）、开发池（编码）与备用池（高危与审稿）；池不足时可合并普通分工并披露降级。遇 `[quota]` 先用 `swarm{action:"model"}` 切到满足池隔离的同档或更高档。
- **进度**：多步任务用 `update_steps` / `update_focus` 同步；标准档局部小修由主会话直接完成，不额外编排。
- **提问**：定档（`onboarding.md`）与「请你决定的问题」用 `ask_question` / `Artifact(RequestFeedback=true)` 选择题，推荐项在前；首版跑通可用 `generative_ui` 预览。
- **真实视口**：UI/Web 项目在「首版跑通后」与「接手已有项目时」调浏览器子代理，在真实视口检查第一屏与不看说明直接用的体验。
- **审稿与并发**：常规改动派内置只读 `maus-reviewer`；多模块、严格档或高危改动用 `run_workflow`（`parallel` + JSON Schema 强制输出 `verdict`/`reviewed_sha`/`findings`），并引用原生审稿回复。多作者并行写先给拆分方案、经用户同意再启 `swarm`（有初始提交用 `workspace:"share"`，单作者/0 提交/只读与验证用 `inherit`）。
- **少打扰**：只在范围极度发散或用户明确问工作流时提一句 `/grill-me` / `/goal`，平时由 AI 自己推进。
