# Claude Code Adapter

Claude Code 客户端的专属做法，与 `profiles/{standard,strict}.md` 配合。Model Tier、角色分工、派活给便宜模型与审稿怎么派见 `procedures/team.md`（派子代理、做构建验证或审稿前读）。

- **Model Tier**：按客户端当前可选的模型别名与推理强度匹配，不写死版本号。
- **提问**：定档（`onboarding.md`）与「请你决定的问题」一律用 `AskUserQuestion` 选择题，推荐项放第一个并标「（推荐）」；该工具不可用时退回编号选项。
- **子代理**：用原生子代理；独立审稿优先插件自带的只读 `maus-reviewer`，不用 fork、不续接；并行写入范围重叠时串行或用隔离 worktree；取回结果后不续用临时子代理。
