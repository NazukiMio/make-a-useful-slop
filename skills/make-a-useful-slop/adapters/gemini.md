# Gemini Adapter

这是 Gemini / Antigravity 客户端路由，与当前项目唯一对应 `profiles/{standard,strict}.md` 配合使用。

## Model Tier（无固定版本号）
| Model Tier | 用途 |
| :--- | :--- |
| Light | 范围明确的测试、构建、巡检与资料检索（**严禁选用同配额池中的低代/弱模型**） |
| Standard | 常规编排、单模块实现与一般诊断 |
| Deep | 核心安全、并发、复杂架构与独立审计 |

用客户端实时模型列表与配额状态（如 `quota_remaining` / `quota_resets`）识别物理配额池，严禁将同池变体互称跨池。优先隔离主工作池（编排/构建/巡检）、开发池（编码）与备用池（高危与审计）。池不足时可合并普通分工，但仍按下列审计规则披露降级。

## 角色与生命周期
| 角色 | Model Tier 与职责 |
| :--- | :--- |
| 编排者 | Standard，复杂架构用 Deep。主会话持有契约、决策与证据，贯穿任务全程 |
| 领域开发 | Standard，核心改动用 Deep。按特性委派，限于业务与测试代码 |
| 构建验证 | Light。运行契约测试、收集真实运行/交互证据（已锁定或需要时跑 `.guardrails/verify.sh`）并回传结果 |
| 独立审稿 | Deep。每次启动全新只读子代理，先看运行证据与 `01-scope.md` 再审 `procedures/slop-audit.md`（涉安全叠加 `security-check.md`） |
| 专项调研 | Light，复杂问题用 Deep。只读，按题结束 |

- 使用客户端原生委派与状态查询；并行写入先划分互斥范围。支持 `swarm` 时，仅**多作者并行写入且仓库已有初始提交**用 `workspace:"share"`；单作者、0 提交空仓与只读/验证一律用 `inherit`。回收证据后关闭临时角色。
- 独立审稿优先跨模型家族且跨物理配额池（支持 `swarm` 时审稿人可用 `swarm status`/`models` 核对）。若仅剩单家族或单池，须改用不同能力变体、保持全新只读子代理，并在消息板及交付说明中显式标记降级，高危（`audit_required=true`）与 strict 改动提示人类跨端复审；不造无 Schema 的纸面自证文件。
- 遇 `[quota]` 或模型不可用，优先用 `swarm{action:"model"}` 原地切换至满足池隔离的同档或更高档 Model Tier 并保留原子代理，在消息板登记变动与降级原因；无合格替代或不支持原地切换时报告受影响任务。
- 交付说明中如实列明实际角色、Model Tier、模型、配额池及降级原因（未公开字段记为未知）。
