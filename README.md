<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MakeAUsefulSlop v3.1

给 AI 编码代理用的确定性工程骨架：客户端中立的核心流程（`.allcodeisslop/`）+ 按端隔离的能力路由（`.harness/`）+ 真实可运行的物理护栏（`.guardrails/`）。**母仓根目录保持中立**，不存放任何单端入口或单端隐藏配置。本文件只给人读，代理不应加载。

> **立即接入目标项目**：请直接阅读总启动页 [START.md](START.md)，或直达 [Gemini / Antigravity 启动指南](.harness/gemini/START.md)、[Codex 启动指南](.harness/codex/START.md)、[Claude Code 启动指南](.harness/claude/START.md)。

## 目录结构

```text
AllCodeIsSlop/
├── README.md                                 # [HUMAN-ONLY] 架构总览与边界说明
├── START.md                                  # [HUMAN-ONLY] 人类快速启动总导航
├── .allcodeisslop/                           # [AI 共享核心] 唯一真源，客户端中立
│   ├── ORCHESTRATOR.md                       # v3.1 状态机与 Tier 0–3 门禁（≤45 行）
│   └── skills/                               # 4 个核心技能，按阶段按需读取（各 ≤35 行）
│       ├── market-product-gate/SKILL.md      # Phase 1：剥离测试，产出 01-scope / 02-arch
│       ├── guardrail-forger/SKILL.md         # Phase 2：Go/Py/TS 护栏铸造、/tmp 红队、封存；Mode B 演进
│       ├── lang-guardrail-forge/SKILL.md     # 其他语言的护栏按需铸造
│       └── evidence-audit/SKILL.md           # Phase 4：基于 verify-report.json 的独立审计
├── .harness/                                 # [客户端适配包] 各自收拢，互不污染
│   ├── gemini/
│   │   ├── START.md                          # [HUMAN-ONLY] Gemini / Antigravity 启动手册
│   │   ├── TIERS.md                          # 能力档位、实时物理池识别与安全路由（≤35 行）
│   │   └── mount/                            # 挂载到目标项目根的入口与发现配置
│   │       ├── GEMINI.md                     # 3 行薄入口 -> .harness/gemini/TIERS.md
│   │       ├── .agents/skills.json           # Antigravity 原生零复制技能桥接 -> .allcodeisslop/skills
│   │       ├── .gemini/settings.json         # 仅 Gemini CLI 生效的上下文配置
│   │       └── .geminiignore                 # 仅 Gemini CLI 生效的忽略规则
│   ├── codex/
│   │   ├── START.md                          # [HUMAN-ONLY] Codex 启动手册（与目标仓 AGENTS.md 共存）
│   │   └── TIERS.md                          # 能力档位、原生子代理与降级披露（≤35 行）
│   └── claude/
│       ├── START.md                          # [HUMAN-ONLY] Claude Code 启动手册
│       ├── TIERS.md                          # 能力档位、原生只读审计子代理与降级披露（≤35 行）
│       └── mount/
│           └── CLAUDE.md                     # 3 行薄入口 -> .harness/claude/TIERS.md（仅挂载到目标仓）
├── .guardrails/                              # 确定性脚本，可直接执行（Error-Driven 报错直指 .allcodeisslop/）
│   ├── pre-commit                            # 调用 commit-gate.sh
│   ├── commit-gate.sh                        # 提交门禁：密钥、抑制注释、注释守卫、分语言 lint 与测试；--doctor 查工具
│   ├── verify.sh                             # 全量验证，写 artifacts/verify-report.json（含 .allcodeisslop/ 与 .harness/ 防篡改）
│   ├── comment-guard.py                      # 词法级注释扫描（py/go/ts/js/c/cpp/rs/java/swift/sh）
│   └── lib.sh                                # 共用函数与基础设施路径豁免
├── templates/                                # 仅 guardrail-forger 读取：gitleaks、golangci v2、ruff、eslint 基础配置
├── tests/guardrail-selftest/run.sh           # 在 /tmp 沙盒里验证行为、根目录中立性与隔离规则
├── .github/workflows/verify.yml              # CI 里重跑 verify.sh
└── docs/                                     # [HUMAN-ONLY] 调研、审计、学习路线与历史归档
```

## 自测

```bash
tests/guardrail-selftest/run.sh
```

脚本在 `mktemp -d` 的沙盒里建临时仓库，覆盖：纯文档放行、干净 Go/Py/TS 放行（含中文业务字符串）、假密钥拦截且脱敏、对话式注释拦截、三种语言的越界 import、多语言与中日韩/空格文件名、`--no-verify` 加 6 个填充提交及 `.allcodeisslop/` / `.harness/` 篡改检查、Bash heredoc 跳过、历史抑制符跨重封检出，以及 `shellcheck`、`golangci-lint` 配置校验、`ruff`、AI 文件行数预算与**母仓根目录零单端文件**检查。缺少的工具对应用例会输出 `SKIP`，不会静默通过。TS 用例需要已装好依赖的目录（`typescript` 需 ≤6）：`TS_DEPS_DIR=/path/with/node_modules tests/guardrail-selftest/run.sh`。

## 已知边界

- `.agents/skills.json` 仅用于 Antigravity 原生发现 `.allcodeisslop/skills`；`.gemini/settings.json` 与 `.geminiignore` 仅作用于 Gemini CLI，Antigravity 不读取它们。
- 本地钩子可被 `git commit --no-verify` 跳过，所以它只是快速反馈；硬门禁是 `verify.sh` 与 CI。
- `verify.sh` 对仓库内的篡改是「留痕」，不是「防写」：能同时改 `gate2.sha` 与 `manifest.sha256` 的写入者可以重新封存。真正的隔离需要 CI 从受保护分支读取封存值，或把封存提交交给人类。
- `lint`/类型检查之外的缺陷（越权、竞态、状态绕过）只能靠契约测试与 `evidence-audit`。
