<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->

# Jev Engineering 评估与计划吸收参考（MakeAUsefulSlop）

> **来源**：[jev_engineering_for_coding_agents.md](./jev_engineering_for_coding_agents.md)（对齐自 [Jev-Engineering-for-Coding-Agents.pdf](./Jev-Engineering-for-Coding-Agents.pdf)）  
> **状态**：仅作计划吸收参考，**尚未落地**  
> **适用基线**：MakeAUsefulSlop v0.5.1

---

## 一、核心判断与架构边界

`Jev Engineering for Coding Agents` 面向的是**自研原生 Coding Agent 运行时（Harness）+ 专有决策模型（Jev）**；而 MakeAUsefulSlop 的定位是**运行在宿主客户端（Antigravity / Claude Code / Codex）之上的轻量 SOP、Skill、Hooks 与确定性 Git 门禁**。

原文第 I 节也明确指出：依赖每轮 Turn 底层上下文组装与 KV Cache 接管的能力，无法作为插件注入第三方 Agent。因此本项目的吸收原则是：

- **只吸收**能在现有 `procedures/` + `hooks` + `artifacts/` 形态下低成本落地、且直接补强已知短板的工程规律；
- **明确拒绝**需要自研底层运行时、引入重型外部工具链或违背反膨胀原则的设想。

---

## 二、Adopt / Adapt / Reject 决策矩阵

| 决策 | 原文章节与机制 | 对应本项目模块 | 核心理由 |
| :--- | :--- | :--- | :--- |
| **ADOPT** | **路由重算陷阱约束**（Sec. II.A, VI） | `skills/make-a-useful-slop/procedures/model-routing.md` | 证明「长会话直接卸载给便宜模型再回主模型复核」往往更贵（`3X+20Y+8Z` vs `25Y+5Z`）；卸载必须限定窄上下文与浓缩回传。 |
| **ADOPT** | **按数据敏感度路由**（Sec. IX, Table IV） | `skills/make-a-useful-slop/procedures/model-routing.md` + `.guardrails/profile` | 当前路由只看难度/成本，缺少「信任」维度；需与 `high_risk_paths` / `strict` 联动，禁止高敏代码走非可信低价中转。 |
| **ADOPT** | **只读任务共享一次检索**（Sec. III, X） | `skills/make-a-useful-slop/procedures/slop-audit.md` + `artifacts/` | 读/搜代码与命令输出占约 2/3 Token；由验证方产出一份只读变更检索包，供独立审稿与安全检查共享，消除重复扫库。 |
| **ADAPT** | **条件化指令与抗压缩重注入**（Sec. VIII） | `scripts/*/hooks/maus_hook.py` | 宿主长会话 Compaction 会压丢早期约束；可借现有 `PreToolUse` Hook 在触及 `high_risk_paths` 或目录 `GOTCHAS.md` 时按条件注入短提醒。 |
| **ADAPT** | **研究文档隔离防误读**（Sec. II.F, VII） | `docs/research/jev_engineering_for_coding_agents.md` | 补齐 `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->` 头注，防止 Agent 误读吃掉上下文。 |
| **ADAPT** | **可编程命令深检**（Sec. IV.A） | `scripts/*/hooks/maus_hook.py`（仅 `strict`） | 现有 Hook 已拦截 `--no-verify` 等绕过；仅在 `strict` 下可按需评估是否加极轻量高危脚本检查，严控误报，防止安全洁癖反噬。 |
| **REJECT** | **Jev 决策层 & 动态重组上下文 / Visibility Ladder**（Sec. I.A, V） | — | 宿主不开放底层消息数组与 KV Cache 控制，Skill/Plugin 层不可实现。 |
| **REJECT** | **工具路由器 & 社区工具全家桶**（Sec. IV.B, VII, XI：`headroom`/`rtk`/`ast-grep`/`fff`） | — | 强绑外部二进制会破坏零依赖跨端体验，且违背反膨胀原则。 |
| **REJECT** | **极端并发与共享状态锁**（Sec. VI.A） | — | 当前工作流为拐点线性推进 + 单只读审稿人，引入并发锁属于过度设计。 |
| **REJECT** | **递归语言模型（RLM）**（Sec. VIII.B） | — | 属于底层模型/运行时研究范式，超出 Skill 层边界。 |

---

## 三、分阶段计划吸收清单（落地时按需取用）

### P0：零代码风险、直接补强文档与规则（优先）
1. **给研究笔记补 `HUMAN-ONLY` 隔离标记**
   - 目标文件：`docs/research/jev_engineering_for_coding_agents.md`
   - 动作：首行添加 `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->`（与 `lauren-poteto-study.md` 对齐）。
2. **升级 `model-routing.md`（路由经济学 + 敏感度护栏）**
   - 目标文件：`skills/make-a-useful-slop/procedures/model-routing.md`
   - 吸收点：
     - **卸载前提**：明确禁止把完整长主会话直接交给 `Light`/`Standard` 再回 `Deep` 复核；仅对可独立切片、输入上下文小、回传结构化摘要的子任务启用卸载。
     - **信任与敏感度轴**：对接 `.guardrails/profile` 中的 `high_risk_paths` 与 `strict`，规定触及密钥/鉴权/资金/专有核心路径时，禁止路由至非信任中转或第三方低价开源端点。
   - 护栏：保持 `model-routing.md` 极短、低摩擦（不把 4 题短问卷膨胀成复杂表单）。

### P1：审稿提效（减少重复 Token 消耗）
3. **验证方与审稿人共享只读变更检索包**
   - 目标文件：`skills/make-a-useful-slop/procedures/slop-audit.md`（及 `verify-forge.md` 若需）
   - 吸收点：在构建验证方交接时，于 `artifacts/` 生成一次性只读摘要（`git diff --stat`、变更文件与关键入口清单、实跑证据路径），供 `slop-audit` 与按需触发的 `security-check` 共同复用，避免重复全文读库。
   - 护栏：仅作检索索引与证据汇总，**不得**替代审稿人对关键 Diff 与真实运行界面的独立核验。

### P2：Hooks 抗压缩增强（视长会话痛点按需推进）
4. **基于现有 `PreToolUse` Hook 实现轻量条件指令注入**
   - 目标文件：`scripts/antigravity-plugin/hooks/maus_hook.py`、`scripts/claude-plugin/hooks/maus_hook.py`（及对应自测）
   - 吸收点：当读写操作命中 `.guardrails/profile` 的 `high_risk_paths` 或目标目录存在 `GOTCHAS.md` 时，动态附带极短条件提示，避免宿主 Compaction 后规则静默失效。
   - 护栏：
     - 单次提示严格控字数，防噪音刷屏；
     - 同一会话同一路径去重，避免每步重复注入；
     - 不引入外部依赖，保持跨端同步与自测通过。

---

## 四、落地前验收提醒

实际启动上述任意一项改造时，须遵守项目自身纪律：
- 仅在有明确收益时按 `P0 → P1 → P2` 拆小步落地，**不要一次全改**；
- 任何触及 `skills/` 或 `scripts/*-plugin/` 的改动，须同步检查文件行数预算并跑通 `bash tests/guardrail-selftest/run.sh`。
