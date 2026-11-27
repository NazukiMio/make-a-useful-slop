# Claude Code Adapter

这是 Claude Code 客户端路由，与当前项目唯一对应 `profiles/{standard,strict}.md` 配合使用。

## Model Tier（无固定版本号）
| Model Tier | 用途 |
| :--- | :--- |
| Light | 范围明确的测试、构建、巡检与资料检索 |
| Standard | 常规编排、单模块实现与一般诊断 |
| Deep | 核心安全、并发、复杂架构与独立审计 |

按客户端当前可选的模型别名、推理强度、可委派能力与额度匹配 Model Tier，不写死具体版本号。模型下线或限额时优先换同档，再选可用的更高档。缺少满足要求的选项时，报告受影响的任务并保留现有证据。

## 角色与生命周期
| 角色 | Model Tier 与职责 |
| :--- | :--- |
| 编排者 | Standard，复杂架构用 Deep。主会话持有契约、决策和证据，贯穿任务全程 |
| 领域开发 | Standard，核心改动用 Deep。按特性委派，限于业务与测试代码 |
| 构建验证 | Light。运行单测、linter 与剧本 happy-path 并回传真实输出（重度套餐或已封存时跑 `.guardrails/verify.sh`） |
| 独立审稿 | Deep。每次启动全新只读子代理（插件模式优先 `maus-reviewer`）；**不重跑验证方已绿项**，专攻 5 项产品可用性硬检 + Day-2 + 坏味道（已订 `security:full` 且涉安全时加 `security-check.md`） |
| 专项调研 | Light，复杂问题用 Deep。只读，按题结束 |

- 使用 Claude Code 原生子代理并在进度拐点主动推带推荐项的 PM 决策单，不指望人类记命令；定档（`onboarding.md`）与决策单一律用 `AskUserQuestion` 选择题，推荐项放第一个并标「（推荐）」（该工具不可用时退回编号选项）；并行写入先划分互斥范围，重叠时串行或用隔离 worktree，取回结果后不续用临时子代理。
- 独立审稿须新建只读子代理：不继承主会话上下文（不用 fork），不续接已有子代理，只授予读取与只读命令；实锤 `BLOCK` 在 Agent 环内修通复审（<=2 轮），仅把 `NEEDS_DECISION` 推给 PM。
- 审稿优先选择与实际编码不同家族的模型。单端环境无法跨家族时，换用同家族不同能力档位或变体并显式标记降级放行，高危与 strict 改动提示人类跨端复审。交付时只报怎么试、`NEEDS_DECISION`、审稿回复与模型披露（未公开字段记未知），不把原始 lint/SHA 日志堆给人类，不造无 Schema 自证文件。
