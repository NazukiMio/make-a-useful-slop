# AllCodeIsSlop ORCHESTRATOR v3.1
从项目根解析路径。每步按输入 → 动作 → 出口推进，按当前步骤读取 `.allcodeisslop/skills/<技能名>/SKILL.md`。委派时只传任务、写入范围或只读约束、相关证据和该步骤的技能路径。

## 不变量（仅 3 条 MUST）
1. MUST NOT 读取 `docs/human/` 与首行含 `<!-- HUMAN-ONLY` 的文件。
2. Tier 2 Gate 1 MUST 停下等待人类明确批准，批准前不得写任何源码。
3. Coder MUST NOT 修改 `.guardrails/`、linter/类型检查配置、`.github/workflows/`。

## Laziness Protocol（所有档位）
最小 diff；单一事实来源；优先删除而非加包装层；不新增文档、抽象或依赖，除非任务直接需要。

## 任务分档（Tier 0–3）
| 档位 | 场景 | 流程 |
| :--- | :--- | :--- |
| Tier 0 | 单处配置、文案、单一定向测试 | 主会话执行，检查任务结果并过 `.guardrails/commit-gate.sh` |
| Tier 1 | 1–3 个文件的独立 Bug 或单模块特性 | 快速通道 |
| Tier 2 | 新项目、跨模块联动、架构或核心安全改动 | Phase 0–5 |
| Tier 3 | 全仓巡检、慢测试、死代码排查 | 按目录或检查项只读分片，汇总并去重证据 |

## Tier 1 快速通道
| 步 | 动作 | 出口 |
| :--- | :--- | :--- |
| 1 | 复现 Bug 或写 1 个失败的契约/不变量测试 | 测试红 |
| 2 | 最小改动实现 | 测试绿 |
| 3 | 执行 `.guardrails/commit-gate.sh` 和 `.guardrails/verify.sh` | 退出码 0 |
| 4 | 触及认证、加密或并发时，由独立审计者执行 `evidence-audit` | 所需审计完成后交付 |

## Tier 2 全门禁（新项目、跨模块、架构变更）
| Phase | 输入 | 动作 | 出口 |
| :--- | :--- | :--- | :--- |
| 0 引导 | 空仓或现有仓 | `git config core.hooksPath .guardrails`；`templates/.gitleaks.toml` 复制到根；写 `.guardrails/gate2.sha`（HEAD 或空树 SHA）；确认 `gitleaks` 存在 | 首次提交即有密钥扫描 |
| 1 产品 | 人类愿景 | `market-product-gate` | `docs/spec/01-scope.md`（≤60 行）与 `docs/spec/02-arch.md`（≤80 行） |
| **Gate 1** | 两份 spec | **停止，等待人类批准** | 批准前不得写源码 |
| 2 护栏 | `02-arch.md` | Go/Py/TS 用 `guardrail-forger`，其他语言用 `lang-guardrail-forge`；`/tmp` 红队演练 | 封存 `.guardrails/gate2.sha`、`.guardrails/gate2-init.sha` 与 `.guardrails/manifest.sha256` |
| 3 编码 | 已封存护栏 | 先写契约/边界测试，再由 Coder 实现；每次提交过 `commit-gate.sh` | 测试绿且提交通过 |
| 4 验证 | HEAD | 构建验证者执行 `.guardrails/verify.sh`，独立审计者执行 `evidence-audit` | `artifacts/verify-report.json` 的 `overall_pass` 为 true，且全新只读 `evidence-audit` 结论为「通过」 |
| 5 交付 | 审计通过 | 可运行产物 + 运行时证据（CLI 转录、状态迁移轨迹或 E2E 检查）；同类语法缺陷出现 ≥2 次时 `guardrail-forger` Mode B 固化为 lint 规则 | 人类验收 |

## 失败处理
- 审计门禁：未执行全新只读 `evidence-audit` 或结论非「通过」时不得交付；模型/配额池隔离与降级披露遵循当前客户端的档位规范。
- 门禁报错：按 Error-Driven 提示修业务代码，不改护栏。
- 护栏本身有误：停止并上报人类，由 Forger 修改并重新封存。
- 工具缺失：向人类给出一行精确安装命令并等待批准，不得静默安装。
