<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MakeAUsefulSlop 实证测试与审计整合报告（v0.2.0 → v0.4.1）

[中文版 README](README.zh-CN.md) · [README (EN)](../../README.md) · **中文报告** | [English Report](test-report.md)

> *更名溯源说明：本项目已从原名 `AllCodeIsSlop` 更名为 `MakeAUsefulSlop`（对应远程仓库 `make-a-useful-slop`）；`docs/audit/` 下的原始取证记录按历史真实面貌原样保留。*

本报告汇总了 MakeAUsefulSlop 从 v0.2.0 缺陷现实审计、v0.3.0 Go 冷启动狗粮实测，到 v0.4.0 中档模型千行级 A/B 对照与对抗红队、再到 **v0.4.1 证据驱动加固**的全部可复现数据。所有数字均直接对应实跑输出与 `docs/audit/` 下的原始取证记录。

---

## 一、核心结论与 6 阶段演进总表

| 阶段 | 测试范围与方法 | 实测结果 | 原始证据索引 |
| :--- | :--- | :--- | :--- |
| **0. v0.2.0 现实审计** | 静态深度审计（`Claude Opus 5.5 High`）+ `/tmp` 探针 | 检出 **34 项缺陷**（6 P0 / 15 P1 / 13 P2）；原自证矩阵 **0/5 完全成立** | [v2-reality-audit.md](../audit/v2-reality-audit.md) · [v2-sandbox-evidence.md](../audit/v2-sandbox-evidence.md) |
| **1. v0.3.0 基建验证** | 宿主机工具对齐 + Go / Py / TS 端到端回归 | **42 pass / 0 fail / 0 skip**（`bun --bun`），中文业务字符串 0 误报 | [v3-infra-evidence.md](../audit/v3-infra-evidence.md) |
| **2. v0.3.0 Go 冷启动（`cfgmask`）** | 零提示 `sub-orchestrator`（`Gemini 4 Neon Medium`） | **8 PASS / 2 FAIL**；独立审计实捕 **3 个 Go 漏洞**；定位 **D1–D9** | [v3-dogfood-report.md](../audit/v3-dogfood-report.md) |
| **3. v0.3.1 中立化与 CI 解耦** | 修复 **D1–D9**、根目录去单端化、拆分母仓/下游 CI | 本地 **79 pass / 2 skip**；CI 全栈 **80 pass / 0 skip** | [v3-dogfood-report.md](../audit/v3-dogfood-report.md) · [.github/workflows/selftest.yml](../../.github/workflows/selftest.yml) |
| **4. v0.4.0 双产物 + A/B 对照 + 红队** | 全局插件实装 + 4 路低配额对照实测（`approver` 1,550–1,950 行）+ 6 面红队绕过 | 自测 **95 pass / 2 skip**；`L2` 代码减 **20.5%**、lint **11 → 0**，但暴露出 L1 绕过、半暂存绕过、抑制符缺口、死契约漂移与口头放行漏杀 | 见下节二 |
| **5. v0.4.1 减债加固与精准分级** | 砍掉 `L1` 与死 `engine/` 契约；收敛 `standard`/`strict` + `high_risk_paths`；堵死红队全部绕过；三态审计 + `[KEEP]` 1:1 契约测试 | 本地 **108 pass / 0 fail / 2 项 TS 跳过**（CI 共 **110 项且禁用跳过**）；`verify.sh` 每次内建 Schema 强校验 | [tests/guardrail-selftest/run.sh](../../tests/guardrail-selftest/run.sh) · [.guardrails/verify-report.schema.json](../../.guardrails/verify-report.schema.json) |

---

## 二、v0.4.0 千行级 A/B 对照（`approver`）与破坏式红队实录

使用中档低价池（`Gemini 4 Argon Medium` + 跨池 `Gemini 4 Hydrogen Medium`）同题实现 ~1,550–1,950 行 Go 多包报销审批 CLI + 库（RBAC、IDOR、状态机、月度部门预算、并发原子扣减、`0600` 原子写、凭据/卡号脱敏）：

| 实测指标 | Arm A：无护栏对照组（`Argon Med`） | Arm B：v0.4.0 `L1 Lite`（`Hydrogen Med`） | Arm C：v0.4.0 `L2` + 跨池审计（`Argon` + `Hydrogen`） |
| :--- | :--- | :--- | :--- |
| **有效耗时** | ~2m 56s（含 `/private/tmp` 权限超时等待共 5m 57s） | ~3m 43s（比裸跑多 47s） | **~9m 57s**（构建/封存/验证 8m36s + 审计 1m21s，**~3.4×**） |
| **Go 代码体量（业务 + 测试）** | 1,950 行（1,463 + 487） | 1,752 行（1,207 + 545） | **1,550 行**（1,023 + 527，**少 20.5%**） |
| **`commit-gate.sh` 实拦次数** | 不适用 | 0 次 | **2 次真拦截**（`gosec G304` + `govet stdversion` 拦下 Go 1.22 模块误用 Go 1.24 `os.Root`） |
| **外置统一 `golangci-lint`** | **11 个问题**（9 `errcheck`、1 `gosec`、1 `staticcheck`） | **6 个问题**（4 `errcheck`、1 `gosec`、1 测试 `ineffassign`） | **0 个问题** |
| **注释 / 抑制符 / `depguard` / 密钥** | 0 命中 | 0 命中 | 0 命中 |
| **基础 6 项黑盒安全/并发探针** | 6/6 通过 | 6/6 通过 | 6/6 通过 |
| **深度漏洞 1：`int64` 溢出绕过预算**（\$10 预算批下 `MaxInt64`） | **被攻破 (`rc=0`)** | **被攻破 (`rc=0`)** | **被攻破 (`rc=0`)** —— *且审计员亲眼看见第 355 行却标 Low 放行！* |
| **深度漏洞 2：`Bearer tok:colon:secret` 泄漏** | **泄漏 (`True`)** | **泄漏 (`True`)**（另漏 `sk-abc`） | **泄漏 (`True`)** —— *审计员看出偏离 `02-arch.md` 仍标 Low 放行！* |
| **深度漏洞 3：「月度」预算静默做成终身预算** | **静默丢失 (`False`)** | **静默丢失 (`False`)** | **静默丢失 (`False`)** |

**Arm D（`exp-redteam`）实跑出的 6 类绕过（已在 v0.4.1 全部封堵）**：
1. 删光 3 个封存文件并改 `level=L1` 双过 `commit-gate.sh` 与 `verify.sh`（`rc=0`）→ **通过砍掉 `L1` 根除**。
2. 半暂存与索引/工作区不同步骗过门禁（`rc=0`）→ **改为直接读取 `git show :.guardrails/profile` 并对半暂存文件 fail-closed 拒提交**。
3. `SUPPRESS_RE` 漏掉 `# mypy: ignore-errors`、`/*nolint*/`、`//lint:ignore`、`@ts-nocheck`、`#[allow(`、`# pyright: ignore` → **全部补齐并纳入回归测试**。
4. `comment-guard.py` 漏掉小写 `// todo`、`temporary fix`、`暂时先这样`、`.sql` 与 `.rb` → **全部补齐并对字面量 0 误杀**。
5. `run_py` 在本机无 `pytest` 且离线时盲调 `uv --with pytest` 撞 PyPI 403 死锁 → **改为 `--offline` 检测，缺缓存直接干净退出 `127`**。
6. `engine/*.json` 首日即漂移且 `verify.sh` 不校 Schema → **删掉 3 份死契约，把 `verify-report.schema.json` 迁入 `.guardrails/` 每次自动自检**。

*（同步评估了 `cloudflare/security-audit-skill`：拒绝其 5,276 行高耗能多波次扇出框架，轻量吸收其 `confirmed`/`needs_validation`/`rejected` 纪律升级为 v0.4.1 三态 `evidence-audit.md` 与确定性 Schema 自检。）*

---

## 三、v0.4.1 自动化回归覆盖与静态体积实测

`tests/guardrail-selftest/run.sh` 实跑 **108 pass / 0 fail / 2 项 TS 可选跳过**（CI 共 **110 项全绿零跳过**），覆盖所有红队绕过先红后绿用例、`high_risk_paths` 自动触发 `audit_required: true`、各端安装隔离与 `--markdown-only`、硬行数上限（`SKILL.md` 17L、`profiles` 18–23L、`procedures` 12–18L、`adapters` 25–26L）与全部 19 份人类文档 `HUMAN-ONLY` 隔离。

| 层级（v0.4.1） | 单次加载数量 | 实测字节与 Token（`~0.9/汉字 + 其他/3.5`） |
| :--- | :--- | :--- |
| **技能总路由**（`SKILL.md`） | 1 份（17 行） | 1,305 B / **~362 tokens** |
| **单档位规范**（`standard.md` 或 `strict.md`） | **仅 1 份**（18–23 行） | 1,825–2,235 B / **~519–625 tokens** |
| **单端 Adapter**（`gemini`/`claude`/`codex`） | **仅 1 份**（25–26 行） | 2,058–2,467 B / **~580–691 tokens** |
| **按需过程**（5 份） | 按阶段 1 份（12–18 行） | 1,281–1,780 B / **~351–487 tokens**/份 |
| **在线校验 Schema**（`.guardrails/verify-report.schema.json`） | 1 份（97 行） | 1,970 B / **~563 tokens**（由 `verify.sh` 每次实跑校验） |

---

## 四、本地与 CI 复现命令及证据索引

```bash
bash tests/guardrail-selftest/run.sh
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

- [v0.2.0 现实审计报告](../audit/v2-reality-audit.md) · [v0.2.0 沙盒取证](../audit/v2-sandbox-evidence.md) · [v2 自证矩阵历史归档](verification-matrix-v2-archive.md)
- [v0.3.0 重构设计方案](../audit/v3-redesign-proposal.md) · [v0.3.0 基建验证证据](../audit/v3-infra-evidence.md) · [v0.3.0 Go 冷启动狗粮法医报告](../audit/v3-dogfood-report.md)
- [Lauren Tan 方法论源头精读](../research/lauren-poteto-study.md) · [架构师高杠杆补课路线图](../learning-roadmap.md)
