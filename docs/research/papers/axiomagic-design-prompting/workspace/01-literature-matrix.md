<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 阶段 1 产物：核心文献核验与证据矩阵（Literature Matrix & Gap Analysis）

> **编制日期**：2026-12-15  
> **目标投稿定位**：软件工程 / AI 工程顶会（IEEE/ACM CAIN、ASE、FSE、ICSE）  
> **证据分级纪律（遵循 Playbook §2.0）**：
> - `[PE]` 同行评审已发表论文（会议/期刊/权威专著）
> - `[PRE]` 预印本（arXiv 等，尚未完成或待核实最终同行评审状态）
> - `[IND]` 行业报告/演讲/工程博客
> - `[LOC]` 本课题自测观测（MAUS 仓库）
> - **核验状态说明**：`已核验元数据` = 已通过公开检索核实准确标题、作者、年份及 arXiv ID/DOI；`待原文精读` = 正式引用具体实验数值、图表号或页码前，须拉取原文 PDF（或经端砚 Sciverse / 引文核验）逐项复核。

---

## 一、核心文献证据矩阵（按 6 大脉络归类）

| 编号 | 脉络 | 文献（作者, 年份） | 证据级 | 标识（DOI / arXiv） | 核心研究对象与方法 | 与本课题的关系（支撑 / 竞品） | 盲区与局限（我们的切入点） | 核验状态 |
| :--- | :--- | :--- | :---: | :--- | :--- | :--- | :--- | :--- |
| **L1** | 经典公理化设计 | Suh (1990) *The Principles of Design*; Suh (2001) *Axiomatic Design: Advances and Applications* | `[PE]` | Oxford Univ. Press | 确立 CA/FR/DP/PV 四域映射、独立公理（设计矩阵 $A$）与信息公理（$I = -\log_2 P$） | **理论基石** | 面向物理制造与确定性系统；未定义自然语言控制面的模糊耦合、共享状态总线与上下文窗口概率退化 | 经典专著，待补精确 ISBN/页码 |
| **L2** | 上下文退化机理 | Liu et al. (2024) *Lost in the Middle: How Language Models Use Long Contexts* | `[PE]` | TACL 2024 / `arXiv:2307.03172` | 实证 LLM 对长上下文中段信息的检索与利用显著退化（U 型曲线） | **核心机理支撑**（支持 H2） | 聚焦单次长文本 QA/KV 检索，未建模多文件 Prompt 依赖图展开后的传递上下文膨胀 $T_{\text{eff}}$ | 已核验元数据，待补 TACL 卷期页码 |
| **L3** | Prompt Smells | Ronanki, Cabrero-Daniel & Berger (2024) *Prompt Smells: An Omen for Undesirable Generative AI Outputs* | `[PE]` | CAIN 2024 Poster / DOI `10.1145/3644815.3644982` / `arXiv:2401.12611` | 将 Martin Fowler 代码坏味道迁移至单条提示词，定义输出“可取性（Desirability）” | **同领域前驱**（CAIN 顶会） | 仅关注**单条孤立提示词**的文本/语义缺陷，无跨文件依赖拓扑与耦合矩阵视角 | 已核验元数据，待原文精读 |
| **L4** | Promptware 工程化 | Liang, Lin, Rao & Myers (2024/FSE) *Prompts Are Programs Too! Understanding How Developers Build Software Containing Prompts* | `[PE]` | `arXiv:2409.12447` (ACM FSE) | 扎根理论研究开发者如何把 Prompt 当作程序构件开发与调试 | **范式支撑** | 侧重开发者心智模型与交互过程，缺乏仓库级架构耦合度量与重构算子 | 已核验元数据，待核 FSE 最终年份页码 |
| **L5** | Promptware 工程化 | Chen, Wang, Sun, Liu, Zhang & Liu (2025) *Promptware Engineering: Software Engineering for Prompt-Enabled Systems* | `[PRE]` | `arXiv:2503.02400` | 提出 Promptware 全生命周期软件工程路线图（需求、设计、测试、演化） | **顶层框架呼应** | 偏宏观路线图与生命周期综述，缺少可计算的静态结构分析器与公理化实验验证 | 已核验元数据，待原文精读 |
| **L6** | Prompt Graph | Macedo (2026) *What makes prompts a graph: necessary and sufficient conditions for prompt graph engineering* | `[PRE]` | `arXiv:2607.27578` | 提出 Prompt Graph 的四条充要条件（$G_1$ 显式结构、$G_2$ 结构内容分离、$G_3$ 可执行语义、$G_4$ 一等工程制品），评估 LangGraph/DSPy/Claude Code subagents 等 | **强相关理论邻域** | 侧重**运行时编排引擎**的准入定义，未与 Suh 公理、静态 Token 传递预算审计或共享文件状态耦合结合 | 已核验元数据，待原文精读 |
| **L7** | AD + LLM / DSM | Koh (2023) *Using a Large Language Model to generate a Design Structure Matrix*; Jiang et al. (2025) *Intelligent Design 4.0* | `[PRE]` | `arXiv:2312.04134`; `arXiv:2506.09755` | 用 LLM 自动生成/优化传统工程 DSM；综述 Agentic AI 时代智能设计演化（回顾 AD/TRIZ） | **跨学科背景** | 均是**用 LLM 服务传统物理/工程设计 DSM**；相反，本研究是**用 AD 反向审计 LLM 自身的提示词控制面** | 已核验元数据（可精简作 1 句背景引文） |
| **L8** | Context Engineering | Mei et al. (2025) *A Survey of Context Engineering for Large Language Models* | `[PRE]` | `arXiv:2507.13334` | 综述 1,400+ 篇论文，形式化上下文组装 $C = \mathcal{A}(c_1 \dots c_n)$ 及理解-生成不对称瓶颈 | **宏观领域定位** | 宏观综述与分类法，缺乏面向多 Skill 仓库的静态可计算耦合指标与重构消融基准 | 已核验元数据，待原文精读 |
| **L9** | 上下文配置文件实证 | Jiang & Nam (2025) *Beyond the Prompt: An Empirical Study of Cursor Rules* | `[PRE]` | `arXiv:2512.18925` (MSR) | 分析 401 个开源仓库的 `.cursorrules`，建立 5 大类上下文分类法 | **直接邻域实证** | 仅做单文件 `.cursorrules` 内容分类，无跨文件路由图与状态耦合分析 | 已核验元数据，待核最终发表状态 |
| **L10** | 上下文配置文件实证 | Galster et al. (2026) *Configuring Agentic AI Coding Tools: An Exploratory Study* | `[PRE]` | `arXiv:2602.14690` (AIware) | 调研近 3,000 个 GitHub 仓库的 `AGENTS.md` / `CLAUDE.md` / `.cursorrules` 配置机制 | **语料库设计参考** | 宏观生态采纳调研，未剖析多文件控制面的拓扑退化与信息公理效应 | 已核验元数据，待原文精读 |
| **L11** | 上下文配置文件效率 | Lulla et al. (2026) *On the Impact of AGENTS.md Files on the Efficiency of AI Coding Agents* | `[PRE]` | `arXiv:2601.20404` | 在 10 仓库 / 124 PR 上对照有无 `AGENTS.md`，观测中位耗时降 28.64%、输出 Token 降 16.58%（待原文复核口径） | **重要实证参照** | 仅比较“有 vs 无”单份 `AGENTS.md`，未研究多文件 Skill 膨胀后的负收益拐点与重构算子 | 已核验元数据，待原文核验数值 |
| **L12** | **最强直接竞品 1** | Hong, Imani & Ahmed (2026) *From Anatomy to Smells: An Empirical Study of SKILL.md in Agent Skills* | `[PRE]` | `arXiv:2607.01456` | 分析 238 个真实 Agent Skills，建 13 大类 / 44 小类结构分类法，提出 **skill smells**（报告 >99% 含至少一种 smell） | **头号竞品（必须正面对比）** | 聚焦**单个 `SKILL.md` 内部解剖与编写规范坏味道**；未建模**仓库级多文件 AND/OR 依赖图、传递闭包膨胀 $T_{\text{eff}}$ 与共享状态总线耦合 $A_{\text{state}}$** | 已核验元数据，**第一优先精读原文** |
| **L13** | **最强直接竞品 2** | Dong, Gao, Li, Xu, Hua & Yang (2026) *Agent Skills Can Be Harmful: An Empirical Study of Skill-Induced Failures in LLM Agents* | `[PRE]` | `arXiv:2608.11888` | 实证低质量/范围不当的模块化 Skills 如何导致 Token 膨胀、指令冲突并在基准上拉低成功率 | **问题动机强佐证 + 竞品** | 发现并归因了“Skills 有害”的现象，但未提出**基于公理化设计的静态审计框架**与**系统化正交重构算子（O1–O4）** | 已核验元数据，**第一优先精读原文** |
| **L14** | **最强直接竞品 3** | Gao, Ji, Ma, Wang & Yuan (2026) *SkillReducer: Optimizing LLM Agent Skills for Token Efficiency* | `[PRE]` | `arXiv:2603.29919` | 面向 Token 效率自动优化/压缩 Agent Skills | **直接基线对手（对应 Baseline 2）** | 聚焦**文本/Token 压缩优化**；正好对应我们的对照组假设——**只压缩字数不解耦拓扑/不下沉确定性路由，能否替代公理化重构？** | 已核验元数据，**第一优先精读原文** |
| **L15** | 确定性边界实证 | Yan (2026) *When "Do Not" Is Not Deny: Security Rules in CLAUDE.md vs Built-In Controls* | `[PRE]` | `arXiv:2608.23550` | 对比 `CLAUDE.md` 中的自然语言安全禁令与内置确定性控制机制的执行可靠性 | **直接支撑算子 O3** | 聚焦安全拒绝规则；我们的 O3 将这一洞察推广至通用控制面路由/状态校验下沉，并用信息公理量化收益 | 已核验元数据，待原文精读 |

---

## 二、核心结论：文献核验后锐化的研究空白（Research Gap）

经过本轮检索，**原开题报告（2026-12-13）中的“空白表述”必须升级**——因为 2026 年已经出现了针对单个 `SKILL.md` 坏味道（L12）、Skill 失败模式（L13）和 Skill Token 压缩（L14）的直接工作。如果论文还按“没人研究过 Skill 坏味道和 Token 膨胀”来写，一定会被顶会审稿人拒稿。

**升级后的不可替代研究空白（3 个精准切入点）**：

1. **从“单文件坏味道”升级为“仓库级三元架构耦合”**（区别于 L3、L12）：
   - 现有工作（L3 *Prompt Smells*、L12 *SKILL.md Smells*）停留在**单文件内部（intra-file）**的文本与结构检查。
   - 本研究首次将多文件 Agent 控制面（`SKILL.md` + `procedures/` + `profiles/` + `hooks/` + `subagents/`）建模为 **AND/OR 条件依赖图**，提出**三元独立公理耦合矩阵** $(A_{\text{struct}}, A_{\text{state}}, A_{\text{sem}})$，并首次揭示现代无环 Skill 仓库中隐蔽的**共享持久化状态总线公共耦合（$A_{\text{state}}$ / Blackboard Coupling）**。
2. **从“朴素 Token 压缩”升级为“公理化传递复杂度与实证信息量双轨评估”**（区别于 L11、L14）：
   - 现有工作（L14 *SkillReducer*）以缩短 Token 为直接目标，隐含假设“越短越好”；但实际工程观测（`[LOC]`）表明，单文件 Token 很小也可能导致传递展开爆炸（$T_{\text{eff}}^{\text{all}}$ vs $T_{\text{eff}}^{\text{branch}}$），且过度约束会压低前沿模型解法上限。
   - 本研究严格区分**静态复杂度代理**与 **Suh 实证信息量** $\hat{I}_{\text{comply}} = -\log_2 \hat{P}_{\text{comply}}$，并在受控消融中正面对比 **“仅压缩字数（类 L14 Baseline 2）” vs “公理化结构重构 + 确定性路由下沉（O1–O4）”**，同时引入**护栏遵循率 vs 解法上限**双轴评估。
3. **开源控制面静态分析的方法论严谨性与可复现清洗协议**（区别于 L9、L10）：
   - 针对真实开源仓库中普遍存在的“人类文档混入（Document Leakage）”与“否定禁令引发的幽灵依赖边（Negation-Induced Phantom Edges）”，提出可复现的**控制面准入与三层清洗协议**，并提供零外部依赖的开源静态审计器与同构可视化原型。

---

## 三、人工核验与端砚精读待办清单（按优先级）

> 以下 3 篇为**最危险的直接竞品**，建议在进入阶段 3 实验定稿前，用书生·端砚（双栏精读 / Sciverse）核查其原文实验设置、开源数据集和具体指标口径，确保我们的实验设计与对比基线无硬伤：

1. **[P0] L12 · Hong et al. (2026) `arXiv:2607.01456`**（*From Anatomy to Smells: SKILL.md*）
   - **必查问题**：238 个 Agent Skills 的数据集是否公开？其 44 个小类 smell 里有没有涉及“跨文件引用”或“共享状态文件”？
2. **[P0] L13 · Dong et al. (2026) `arXiv:2608.11888`**（*Agent Skills Can Be Harmful*）
   - **必查问题**：他们用的什么 Benchmark（SWE-bench 哪个子集）？失败分类里“指令冲突 / Token 膨胀”的占比与测量口径是什么？
3. **[P0] L14 · Gao et al. (2026) `arXiv:2603.29919`**（*SkillReducer*）
   - **必查问题**：它的压缩方法具体怎么做（LLM 改写还是规则裁剪）？代码是否开源，能否直接作为我们阶段 4 的强基线（Baseline 2）？
4. **[P1] L6 · Macedo (2026) `arXiv:2607.27578`**（*What makes prompts a graph*）与 **L15 · Yan (2026) `arXiv:2608.23550`**（*When "Do Not" Is Not Deny*）
   - **必查问题**：确认 L6 对 Claude Code subagents 的归类边界；确认 L15 的实验任务与失败率口径。

---

## 四、限制与下一步

- **当前限制**：上述 `arXiv` 2025–2026 文献目前均基于公开检索摘要核验了标题、作者与 ID，尚未逐篇通读 PDF 原文确认实验细节与最新录用状态（部分预印本可能已在 2026 下半年被顶会正式录用，交稿前须过引文核验关）。
- **下一步（阶段 2）**：基于这份文献矩阵锁定的差异化切入点，进入 **阶段 2：理论模型收敛与数学形式化**，把三元耦合矩阵 $(A_{\text{struct}}, A_{\text{state}}, A_{\text{sem}})$、AND/OR 图与 $T_{\text{eff}}^{\text{all}} / T_{\text{eff}}^{\text{branch}}$、信息公理双轴评估与 H1/H1b/H2/H3 写成严谨可证伪的形式化定义文档 `02-formal-model.md`。
