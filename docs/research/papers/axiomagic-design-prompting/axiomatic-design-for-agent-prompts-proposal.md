<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 研究开题报告：面向 Agent-in-the-Loop 提示词与技能工程的扩展 MIT 公理化设计（New MIT Axiomatic Design for Prompt & Agent Engineering）

> **文档用途**：供人类研究者与专用学术 AI 协作开展文献核验、形式化建模、实证实验设计与论文撰写。  
> **编制日期**：2026-12-13  
> **配套工程项目**：MakeAUsefulSlop (MAUS) —— 现成的真实多 Skill / Hook / Guardrail 实验平台与自指（self-hosting）研究样本。  
> **工程实测补充**：见同目录 [axiomatic-design-for-agent-prompts-addendum-2026-12-15.md](./axiomatic-design-for-agent-prompts-addendum-2026-12-15.md)（2026-12-15 基于原型实跑与可视化体验补充）。

---

## 1. 拟定题目（中英文备选）

- **中文备选**：
  1. 《面向智能体在环软件工程的扩展公理化设计：基于依赖拓扑与传递上下文复杂度的提示词架构审计》
  2. 《从代码耦合到指令纠缠：Agent-in-the-Loop 提示词与技能仓库的公理化结构度量与优化》
- **英文备选**：
  1. *Extending Axiomatic Design to Agent-in-the-Loop Software Engineering: Structural Coupling and Transitive Context Complexity in Prompt & Skill Repositories*
  2. *New MIT Axiomatic Design for Promptware: Measuring Functional Coupling and Context Bloat in Multi-Skill Agent Systems*

---

## 2. 研究背景与核心问题（Problem Statement）

### 2.1 工程范式迁移：从纯代码系统到「代码 + 自然语言控制面」混合系统
在传统的软件工程中，系统架构质量（可维护性、可演化性、故障隔离）主要由源码模块间的静态依赖（`import` / 调用图）决定。Nam P. Suh 提出的 **MIT 公理化设计（Axiomatic Design, AD）** 通过**独立公理（Independence Axiom）**与**信息公理（Information Axiom）**，为系统是否“解耦、简洁、高成功率”提供了经典的工程判准。

然而在 **Agent-in-the-Loop（智能体在环）** 开发范式中，决定系统行为的不再只有代码本身，还包括一层快速膨胀的**自然语言控制面（Natural-Language Control Plane）**——典型形态包括：
- 多文件 `SKILL.md` / `procedures/*.md` / `profiles/*.md` / `adapters/*.md`；
- 宿主规则文件（如项目指令、系统提示词、Hooks 注入上下文）；
- 子智能体（Subagent）角色定义与跨 Agent 编排协议。

### 2.2 真实工程痛点（被传统静态分析完全忽视）
在当前 AI 辅助开发实践中，大量项目“写乱、改不动、AI 越改越错”的根因不再是传统代码循环依赖，而是提示词层的三类退化：
1. **指令纠缠与路由循环（Instruction Entanglement & Cyclic Routing）**：Skill/Procedure 之间互相跳转引用形成环路，或同一条业务规则分散在多个自然语言文件中互相覆盖、打架。
2. **传递上下文膨胀（Transitive Context Bloat）**：单个提示词文件看起来只有 30–50 行，但遵循引用图展开后，实际注入模型上下文窗口的传递 Token 呈指数/滚雪球式暴涨，挤占有效推理带宽并诱发“Lost in the Middle”效应。
3. **静态度量错配**：传统代码审计以**物理代码行数（LOC）**衡量体量，对自然语言控制面既抓不到真正决定 LLM 注意力成本的 **Token 负载**，也看不到隐性的规则耦合。

---

## 3. 前人研究综述与研究缺口（Related Work & Research Gap）

> ⚠️ **致学术 AI 的核查要求**：以下文献脉络基于 2026 年 12 月前的公开检索摘要梳理，正式成文前请对每篇论文逐一检索核对完整作者列表、发表年份、会议/期刊卷期页码与 BibTeX，不得未核实直接引用细节。

| 研究脉络 | 代表工作（待逐篇核验 BibTeX） | 已有贡献 | 盲区与局限（本研究切入点） |
| :--- | :--- | :--- | :--- |
| **经典公理化设计** | Nam P. Suh (1990, 2001) *Axiomatic Design*；软工/系统架构 DSM 映射研究 | 确立 CA/FR/DP/PV 四域映射、独立公理（Design Matrix $A$）与信息公理（$I = -\log_2 P$） | 面向物理制造与确定性软件模块；**未定义自然语言指令的模糊耦合与上下文窗口概率退化模型** |
| **Prompt Smells（提示词坏味道）** | Ronanki, Cabrero-Daniel & Berger (*IEEE/ACM CAIN*), *"Prompt Smells: An Omen for Undesirable Generative AI Outputs"* 等 | 将 Martin Fowler 代码坏味道迁移到单条提示词（歧义、格式冲突、相关性退化等） | 聚焦**单条孤立 Prompt** 的文本缺陷；**缺乏仓库级跨文件依赖拓扑与耦合矩阵视角** |
| **Prompt Graph Engineering** | Sandeco Macedo (*arXiv*), *"What makes prompts a graph: necessary and sufficient conditions for prompt graph engineering"*；基于依赖图的变更影响分析 | 形式化多步 LLM 编排图（结构与内容分离、可执行语义、一等工程制品） | 偏重运行时工作流编排（LangGraph/DSPy）；**未与 Suh 的独立/信息公理及静态 Token 预算审计结合** |
| **AD + LLM / Multi-Agent** | *"Intelligent Design 4.0"* (*arXiv*)；*"Using an LLM to generate a Design Structure Matrix"* (*arXiv*)；ADMARMS 等 | 讨论用 LLM 生成 DSM 矩阵，或将 AD 理念概念性用于智能体工作流分工 | 多停留在用 LLM 服务传统制造 DSM 或宏观框架倡议；**缺少面向真实多 Skill/Prompt 仓库的可计算静态分析器与实证基准** |
| **Context Engineering** | 2025–2026 Context Engineering 相关方法论论文 | 将上下文窗口类比为 OS 内存管理，强调结构化上下文编排与抑制 prompt bloat | 偏工程经验与架构模式总结；**缺一套可复现的公理化数学度量体系与自动化审计工具** |

**研究缺口总结（Research Gap）**：  
目前尚无工作将 **MIT Axiomatic Design（独立公理 + 信息公理）**、**Prompt Dependency Graph** 与 **Token 级传递上下文负载** 统一起来，构建面向“多文件提示词/技能工程仓库”的形式化度量模型、静态-语义双层审计器以及真实仓库实证评估。

---

## 4. 核心理论框架设计（Proposed Theoretical Framework）

### 4.1 面向 Agent 提示词工程的四域映射（Domain Mapping）
将 Suh 的经典四域迁移到 Agent-in-the-Loop 工程系统：
- **顾客域（Customer Attributes, CAs）**：人类用户的产品目标、协作偏好（如汇报粒度、风险偏好、交互预算）。
- **功能域（Functional Requirements, FRs）**：智能体必须在交互周期中独立满足的行为不变量（如：范围批判、安全密钥拦截、交付前真实测试验证、视觉风格一致性）。
- **物理/设计域（Design Parameters, DPs）**：具体的控制面模块（独立的 Skill 文件、Procedure 文档、Hook 脚本、确定性检查器、Subagent 角色契约）。
- **过程域（Process Variables, PVs）**：实际运行时注入模型的上下文载荷、工具调用序列、Token 预算与模型路由策略。

### 4.2 独立公理的扩展定义：双层耦合模型（Dual-Layer Coupling Model）
仅靠静态 `import`/引用解析无法捕捉自然语言的隐性冲突，因此提出**显式结构耦合 + 隐式语义耦合**双层设计矩阵：

1. **静态显式设计矩阵 $A_{\text{struct}}$**（静态分析器直接精确计算）：
   - 节点集合 $V = V_{\text{skill}} \cup V_{\text{proc}} \cup V_{\text{rule}} \cup V_{\text{agent}}$（含 Hook 注入文本）。
   - 有向边 $E = \{(u, v)\}$：显式读取指引、路由跳转表、Subagent 委托、Hook 条件触发引用。
   - **可计算耦合指标**：
     - 强连通分量与循环跳转（Tarjan SCC，检测规则死循环与互相甩锅）；
     - 扇出集中度与 God-Prompt 指数（单一入口直接/间接耦合过量 $FR$）；
     - 跨职责域共享全局规则污染（类似软件中“共享可变全局状态”，多 $FR$ 隐式争夺同一公共上下文段）。
2. **语义约束冲突矩阵 $A_{\text{sem}}$**（明确静态边界，需对抗审稿/LLM 判别补盲）：
   - 刻画“文件上互不引用，但指令约束互相打架”的隐性耦合（例如模块 A 要求“绝对极简输出”，模块 B 要求“逐条列举全量技术证据”）。
   - **理论诚实性声明**：静态图分析只能证明 $A_{\text{struct}}$ 的显式独立性，无法自动完备判定 $A_{\text{sem}}$；二者结合构成完整的独立公理审计。

### 4.3 信息公理的严谨区分（核心理论边界——严防学术硬伤）

> **⚠️ 关键立论规范（不可混淆）**：  
> 在 Nam P. Suh 的原理论中，信息量定义为 $I = -\log_2 P_{\text{success}}$，反映的是**系统满足 $FR$ 的成功概率（不确定性）**，而**不是物理长度或 Token 数量**。绝对不能在论文中直接宣称“Token 数 = 信息公理”。

本研究将**上下文 Token 指标**与**信息公理**做严格的因果建模分离：
1. **可静态测量的复杂度代理指标（Context Complexity Proxies）**：
   - **单节点 Token 负载** $T(v)$：取代传统代码 MIT 视图中的 LOC；
   - **传递上下文加载 Token（Transitive Context Footprint）** $T_{\text{eff}}(v)$：从入口节点 $v_0$ 出发，按最小必须加载闭包（或典型任务轨迹）沿引用边展开后的累计注入 Token 总量；
   - **冗余度与信息熵 proxy**：跨文件重复约束比率、未引用孤岛 Token（Dead Prompt Tokens）。
2. **信息公理实证量（Empirical Information Content）**：
   - 在受控任务集上实测智能体同时满足所有活跃 $FR$ 的概率 $\hat{P}_{\text{success}}$，计算实证信息量 $\hat{I} = -\log_2 \hat{P}_{\text{success}}$。
3. **待检验的核心科学假设（Testable Hypotheses）**：
   - **H1（耦合退化假设）**：当提示词拓扑存在结构耦合环（$A_{\text{struct}}$ 非对角/非三角）或语义冲突（$A_{\text{sem}}$ 冲突边）时，相同模型下的 $\hat{I}$ 显著升高（即任务遵循成功率显著下降）。
   - **H2（传递膨胀假设）**：相比单文件 Token $T(v)$，**传递上下文 Token $T_{\text{eff}}(v)$** 对复杂多步任务失败率（及幻觉/漏步率）具有显著更强的预测力。
   - **H3（结构化减负假设）**：将确定性路由判断下沉为脚本/Hook 摘要、并按独立公理拆分重构强耦合 Skill 图后，在不牺牲甚至降低总传递 Token 的前提下，可显著降低 $\hat{I}$（提升任务一次性通过率与稳定性）。

---

## 5. 研究方法、原型工程与实证实验设计

### 5.1 工程原型（基于 MakeAUsefulSlop 仓库增量构建，不干扰现有代码视图）
- **独立分析引擎**（计划对应开发路线 Batch 2.5）：构建面向 Markdown/Prompt/Hook 的静态解析器，抽取引用图、计算 Tarjan SCC、$T(v)$、$T_{\text{eff}}(v)$、死节点与扇出瓶颈。
- **独立前端审计视图**：在 MAUS Studio 中新增专属「提示词工程审计」独立页面（与现有代码行数 MIT 城市图隔离），以 **Token 数**为空间/面积计量，高亮展示“入口展开后的传递上下文爆炸路径”与耦合循环，并提供完整审计报告抽屉。

### 5.2 实证语料与实验设计
1. **语料构建**：
   - 样本 A：MakeAUsefulSlop (MAUS) 自身多版本演化快照（天然具备 `.maus/prompt-budget` 历史演化与自举对照）。
   - 样本 B：公开开源多 Skill / Agent 框架 / 规则仓库样本（覆盖 Claude Code Skills、Cursor Rules、MCP Agent 模板等，待学术 AI 设计抽样标准）。
2. **对照与消融实验（Ablation & Controlled Study）**：
   - **对照组 1（Baseline）**：原始自然语言多文件混写拓扑。
   - **对照组 2（仅压缩不解耦）**：保持耦合拓扑不变，仅压缩单文件文字长度。
   - **实验组（AD-Refactored）**：按独立公理拆解耦合并剥离确定性路由到结构化状态摘要。
   - 跨模型测试（旗舰模型 vs 轻量/快模型），测量：任务首次遵循率 $\hat{P}_{\text{success}}$、实证信息量 $\hat{I}$、实际总消耗 Token、以及漏步/越权违例率。
3. **效度威胁（Threats to Validity）**：
   - **构造效度**：Tokenization 差异（不同模型分词器差异）、静态引用未覆盖动态检索/隐式上下文注入。
   - **内部效度**：大模型随机性（需多次重复采样 + 温度控制 + 确定性判分器）。
   - **外部效度**：从开发工具链 Skill 仓库外推到通用领域 Agent 编排系统的边界。

---

## 6. 预期贡献与双轨交付物

1. **理论贡献**：提出面向 Agent-in-the-Loop 控制面的扩展 MIT 公理化设计模型，明确区分“静态/语义双层设计矩阵”与“传递 Token 代理 vs 实证信息量 $I = -\log_2 \hat{P}$”。
2. **工程交付物**：开源的跨文件提示词公理静态分析器 + MAUS Studio Token 级公理审计专页 + 可重现审计报告输出（与代码 MIT 视图分离）。
3. **学术交付物**：完整实证数据集、消融实验统计分析与学术论文初稿。

---

## 7. 给后续接手「专用学术 AI」的工作清单

1. **文献精准核验（第一优先级）**：对本文第 3 节列出的 CAIN *Prompt Smells*、arXiv *Prompt Graph Engineering*、*Intelligent Design 4.0*、*LLM-generated DSM*、以及 2025–2026 *Context Engineering* 文献逐一拉取原文摘要/PDF，补全精确 BibTeX 与引用细节，剔除不相关或未正式发表的弱引用。
2. **数学形式化收敛**：完善 $A_{\text{struct}}$ 与 $A_{\text{sem}}$ 的矩阵运算定义，给出 $T_{\text{eff}}(v)$ 在含环图（DAG 化或截断深度展开）下的严格收敛定义，以及信息公理耦合系统设计区间（Design Range vs System Range）的严谨映射。
3. **实验协议定稿**：确定开源 Prompt/Skill 仓库的纳入排除标准、基准测试任务集构造、统计显著性检验方法（如 McNemar's test / Wilcoxon 符号秩检验 / 效应量）与样本量估算。
4. **投稿目标定位**：评估最匹配的软件工程 / AI 工程顶会或期刊（如 *IEEE/ACM CAIN*、*ICSE*、*FSE*、*ASE*、*EMSE* 或 *ACM TOSEM*），按目标模板组织论文结构。
