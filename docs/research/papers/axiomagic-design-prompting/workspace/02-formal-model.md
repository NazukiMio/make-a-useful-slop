<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 阶段 2 产物：扩展 MIT 公理化设计的形式化模型（Formal Model & Hypotheses）

> **编制日期**：2026-12-15  
> **前置依赖**：[01-literature-matrix.md](./01-literature-matrix.md)（已确立与 L12 *SKILL.md Smells*、L13 *Harmful Skills*、L14 *SkillReducer* 的差异化边界）  
> **用途**：合并主开题报告与 12-15 工程补充稿，固化为可直接进入顶会论文 **Section 3 (Formal Framework)** 的无歧义数学定义、可证伪假设与审稿人预演防线。

---

## 1. 四域映射与自然语言控制面定义

### 1.1 Agent-in-the-Loop 四域映射
将 Nam P. Suh 的经典公理化设计四域（$CA \to FR \to DP \to PV$）映射至多文件提示词/技能工程系统：

| 公理化设计域 | 符号 | Agent-in-the-Loop 控制面定义 | 工程实例（MAUS 等多 Skill 仓库） |
| :--- | :---: | :--- | :--- |
| **顾客域** | $CA$ | 人类开发者的协作目标、风险偏好与交互预算 | 汇报粒度、安全合规底线、交付验收期望 |
| **功能域** | $FR$ | 智能体在任务周期内须独立满足的行为不变量向量 $\mathbf{FR} = [FR_1, \dots, FR_m]^{\top}$ | 范围防膨胀、密钥拦截、真实运行验证、风格一致 |
| **设计域** | $DP$ | 仓库级控制面制品集合 $V$（及持久化共享状态工件 $S$） | `SKILL.md`、`procedures/*.md`、`profiles/*.md`、Hooks、Subagent 契约 |
| **过程域** | $PV$ | 运行时注入模型的上下文载荷、工具/Hook 调度与模型路由策略 | 实际加载的 Token 序列、确定性脚本摘要注入、模型档位选择 |

### 1.2 控制面资产集合与清洗算子 $\Phi_{\text{clean}}$
设目标代码仓库中的所有 Markdown 及控制面文档全集为 $V_{\text{raw}}$。为防止普通人类文档与否定禁令污染静态图（构造效度威胁），定义**三层确定性清洗算子** $\Phi_{\text{clean}}$：
1. **资产过滤**：$V = V_{\text{raw}} \setminus (V_{\text{human}} \cup V_{\text{ignore}} \cup V_{\text{human-only}})$，剔除标准人类阅读文档（`README*`、`CHANGELOG*`、用户指南）、声明式忽略表（如 `.maus/promptignore`）及带人工隔离标记的文件。
2. **节点类型划分**：将 $V$ 划分为互不相交的 6 类角色节点：
   $$V = V_{\text{entry}} \cup V_{\text{proc}} \cup V_{\text{prof}} \cup V_{\text{adap}} \cup V_{\text{agent}} \cup V_{\text{prompt}}$$
3. **边文本净化**：在抽取节点 $u \in V$ 的显式引用前，先剥离所有围栏代码块（fenced code blocks）与否定排除句（如 `must not read`、`never pass`、`skip X.md`），仅对正向可执行加载/跳转语句解析引用边，消除**否定句引发的幽灵依赖边（Negation-Induced Phantom Edges）**。

---

## 2. AND/OR 条件提示词依赖图

将多文件控制面建模为带权重与双类边的有向图：
$$G = (V,\; E_{\text{must}},\; E_{\text{cond}},\; T)$$
其中：
- $T: V \to \mathbb{N}^+$ 为单节点 Token 负载函数（离线确定性分词估算器或目标模型精确 Tokenizer；阶段 3 实验协议将校准二者相关性）。
- $E_{\text{must}} \subseteq V \times V$ 为**必经加载边（AND 边）**：一旦进入源节点 $u$，无论任务分支如何都必须加载目标节点 $v$（如前置必读规范、无条件注入 Hook）。
- $E_{\text{cond}} \subseteq V \times V$ 为**条件路由边（OR 边）**：源节点 $u$ 作为路由目录，仅在满足特定意图/档位条件时按需加载目标节点 $v$（如 `SKILL.md` 按任务类型跳转至单一 `procedures/*.md`）。
- 令总边集 $E = E_{\text{must}} \cup E_{\text{cond}}$（默认 $E_{\text{must}} \cap E_{\text{cond}} = \emptyset$；若静态解析无法区分某条边的条件性，保守归入 $E_{\text{must}}$ 或记为待标注边界）。

---

## 3. 扩展独立公理：三元耦合矩阵模型

在传统确定性系统中，独立公理仅由单一设计矩阵 $A$（$\mathbf{FR} = A\,\mathbf{DP}$）刻画。但在多文件 Agent 控制面中，耦合沿**显式引用、共享状态与隐式语义**三条独立通道发生。因此提出**三元独立公理模型** $(A_{\text{struct}}, A_{\text{state}}, A_{\text{sem}})$：

### 3.1 层 1：显式结构耦合矩阵 $A_{\text{struct}}$（静态精确可计算）
定义 $A_{\text{struct}} \in \{0,1\}^{|V|\times|V|}$ 为图 $G=(V, E)$ 的邻接矩阵（$(A_{\text{struct}})_{uv} = 1 \iff (u,v) \in E$）。通过 **Tarjan 强连通分量（SCC）** 将拓扑严格划分为 Suh 的三类设计态：
- **Uncoupled（独立）**：$E = \emptyset$，各控制文件完全独立加载；
- **Decoupled（解耦 / 有序 DAG）**：$E \neq \emptyset$ 且所有 SCC 满足 $|C| = 1$，存在节点置换矩阵 $P$ 使 $P A_{\text{struct}} P^{\top}$ 为严格下三角矩阵；
- **Coupled（纠缠 / 含环）**：存在至少一个非平凡 SCC（$|C| \ge 2$），即存在跨文件循环跳转或互相委托。

辅助静态结构异常指标：
- **孤岛节点（Orphans）**：$\mathcal{O} = \{v \in V \setminus (V_{\text{entry}} \cup V_{\text{adap}} \cup V_{\text{agent}}) \mid d^-(v) = 0\}$；
- **扇出过载（Fan-out Overload）**：$\mathcal{F} = \{v \in V \mid d^+(v) > \theta_{\text{kind}(v)}\}$（原型基线：入口 $\theta_{\text{entry}} = 20$，非入口 $\theta_{\text{other}} = 8$）。

### 3.2 层 2：共享状态总线耦合矩阵 $A_{\text{state}}$（Blackboard / Common Coupling）
设仓库中存在持久化共享状态工件集合 $S$（如 `decisions.md`、`prefs.json`、`.maus/profile`、`deferred.md`、`habits.json` 等）。
定义提示词节点与状态工件之间的**读二部图矩阵** $B_R \in \{0,1\}^{|V|\times|S|}$ 与**写二部图矩阵** $B_W \in \{0,1\}^{|V|\times|S|}$：
- $(B_R)_{v,s} = 1$ 当且仅当节点 $v$ 指令要求读取状态工件 $s$；
- $(B_W)_{v,s} = 1$ 当且仅当节点 $v$ 指令允许或要求写入/修改状态工件 $s$。

由此投影得到**共享状态写-读与写-写竞争矩阵** $A_{\text{state}} \in \mathbb{N}^{|V|\times|V|}$：
$$A_{\text{state}} = B_W (B_R + B_W)^{\top} - \operatorname{diag}\!\Big(B_W (B_R + B_W)^{\top}\Big)$$
其中 $(A_{\text{state}})_{uv}$ 表示节点 $u$ 的写操作可能影响节点 $v$ 后续读取或与其产生并发覆写冲突的共享工件数。定义**状态总线竞争指数（State Contention Index, SCI）**：
$$\text{SCI}(G, S) = \sum_{s \in S} \mathbb{I}\!\left[\sum_{v \in V} (B_W)_{v,s} \ge 2\right] \cdot \left(\sum_{v \in V} (B_W)_{v,s} + \sum_{v \in V} (B_R)_{v,s}\right)$$

> **命题 1（黑板隐性耦合退化）**：即使显式引用图无环（$A_{\text{struct}}$ 可置换为严格下三角），只要存在共享状态工件 $s \in S$ 满足多写者或双向写-读（即 $A_{\text{state}}$ 存在对称非零对 $(A_{\text{state}})_{uv} > 0 \land (A_{\text{state}})_{vu} > 0$），则复合依赖矩阵 $A_{\text{eff}} = \mathbb{I}[A_{\text{struct}} + A_{\text{state}} > 0]$ 必然包含非平凡强连通分量，系统在长程多轮交互中退化为**实质耦合设计（Coupled Design）**。

*(注：在现有原型 `prompt_structure_check.py` 中已实现粗粒度共享出现统计 $B = B_R \lor B_W$；阶段 3 将升级为 $B_R / B_W$ 读写分离解析。)*

### 3.3 层 3：隐式语义约束冲突矩阵 $A_{\text{sem}}$（静态边界声明）
定义 $A_{\text{sem}} \in [0,1]^{|V|\times|V|}$ 刻画节点 $u$ 与 $v$ 虽无显式引用或共享文件，但在自然语言行为约束上存在互斥或张力的程度（如节点 $u$ 要求极简输出，节点 $v$ 要求全量逐条证据）。
- **理论诚实性声明**：$A_{\text{sem}}$ 在一般情况下静态不可完备判定；静态分析器仅负责精确输出 $A_{\text{struct}}$ 与 $A_{\text{state}}$，而 $A_{\text{sem}}$ 通过独立 LLM 审稿判别器（或人工双盲标注）按需补盲。

---

## 4. 传递上下文复杂度代理（含环收敛定义）

为解决“单文件 Token 很小但展开后爆炸”以及“静态全闭包高估路由入口”两个问题，给出三个良定义且**在含环图下保证有限步收敛**的静态/运行代理指标：

### 4.1 节点体积与最坏全闭包上界 $T_{\text{eff}}^{\text{all}}(v)$
基于上下文窗口的**文件级去重缓存语义**（同一文件在单轮上下文中最多计入一次），设 $\mathcal{R}_G(v) \subseteq V$ 为从 $v$ 出发沿所有边 $E = E_{\text{must}} \cup E_{\text{cond}}$ 可达的节点集合（含 $v$ 本身）。定义最坏全闭包上界：
$$T_{\text{eff}}^{\text{all}}(v) = \sum_{u \in \mathcal{R}_G(v)} T(u)$$
**收敛性**：因为 $V$ 有限且 $\mathcal{R}_G(v)$ 按集合去重（BFS/DFS 访问标记），即使 $G$ 含环，计算也在 $O(|V|+|E|)$ 时间内严格收敛。

### 4.2 条件最重单路负荷 $T_{\text{eff}}^{\text{branch}}(v)$（AND/OR 修正）
针对路由入口节点（如 `SKILL.md`），先对 $G$ 做 SCC 缩点得到无环缩点图 $G^{\text{SCC}} = (\mathcal{C}, \mathcal{E}^{\text{SCC}})$，其中每个超节点 $C \in \mathcal{C}$ 的权重 $W(C) = \sum_{x \in C} T(x)$（进入纠缠环中任一节点即视为整环被激活）。

对任意超节点 $C$ 及已加载超节点集合 $U \subseteq \mathcal{C}$，设 $\mathcal{M}(C)$ 为从 $C$ 出发仅沿必经边 $E_{\text{must}}$ 可达的必经闭包（含 $C$ 自身），令 $U' = U \cup \mathcal{M}(C)$，定义条件最重单路负荷：
$$T_{\text{eff}}^{\text{branch}}(C;\, U) = \sum_{X \in \mathcal{M}(C)\setminus U} W(X) + \begin{cases} 0, & \text{if } E_{\text{cond}}^{\text{out}}(\mathcal{M}(C), U') = \emptyset \\[6pt] \displaystyle \max_{Y \in E_{\text{cond}}^{\text{out}}(\mathcal{M}(C), U')} T_{\text{eff}}^{\text{branch}}(Y;\, U'), & \text{otherwise} \end{cases}$$
其中 $E_{\text{cond}}^{\text{out}}(\mathcal{M}(C), U')$ 表示从 $\mathcal{M}(C)$ 出发经一条条件边到达且不在 $U'$ 中的目标超节点集合。对原始节点 $v \in C_v$，定义 $T_{\text{eff}}^{\text{branch}}(v) \triangleq T_{\text{eff}}^{\text{branch}}(C_v;\, \emptyset)$。

**收敛性与紧致性**：每次递归调用均使 $|U'|$ 严格递增且 $|\mathcal{C}| \le |V|$ 有限，故必然在有限步终止（在实际路由树/浅 DAG 上可结合记忆化高效求解）。

### 4.3 任务条件期望负荷与三者序关系
设任务分布为 $\tau \sim \mathcal{D}$，实际单轮运行时加载的去重节点集为 $\mathcal{L}(v, \tau)$，则期望上下文负荷为：
$$\mathbb{E}_{\tau \sim \mathcal{D}}[T_{\text{eff}}(v \mid \tau)] = \sum_{\tau} P(\tau) \sum_{u \in \mathcal{L}(v, \tau)} T(u)$$
三者满足基础边界关系：
$$T(v) \;\le\; T_{\text{eff}}^{\text{branch}}(v) \;\le\; T_{\text{eff}}^{\text{all}}(v)$$
且当任务每轮至多触发路由树的一条主分支时，$\mathbb{E}_{\tau}[T_{\text{eff}}(v \mid \tau)] \le T_{\text{eff}}^{\text{branch}}(v) \ll T_{\text{eff}}^{\text{all}}(v)$。

---

## 5. 扩展信息公理与双轴响应面

> **立论红线（严防概念混淆）**：$T(v)$、$T_{\text{eff}}^{\text{all}}(v)$ 与 $T_{\text{eff}}^{\text{branch}}(v)$ 均为**静态复杂度代理**，**绝不等同于** Suh 的信息公理 $I = -\log_2 P$。信息公理必须通过受控任务集上的实证成功概率测量。

### 5.1 设计区间（$DR$）、系统区间（$SR$）与实证信息量 $\hat{I}_{\text{comply}}$
- **设计区间 $DR(\tau)$**：任务 $\tau$ 对应的活跃功能需求不变量集合 $\mathcal{F}_\tau = \{FR_1, \dots, FR_k\}$（由确定性校验脚本或双盲 Rubric 判定是否满足）。
- **系统区间 $SR(G, M, \tau)$**：在给定控制面配置 $G$ 与基础模型 $M$ 下，重复执行 $N$ 次独立采样所得到的输出轨迹分布。
- **护栏遵循成功率与平滑信息量**：设 $N$ 次独立运行中有 $k_{\text{pass}}$ 次同时满足全部活跃 $FR \in \mathcal{F}_\tau$，采用 Jeffreys 先验平滑（$\alpha = 0.5$，防止 $k_{\text{pass}}=0$ 时 $-\log_2 0 = +\infty$ 导致统计发散）：
  $$\hat{P}_{\text{comply}}(G, M) = \frac{k_{\text{pass}} + 0.5}{N + 1}, \qquad \hat{I}_{\text{comply}}(G, M) = -\log_2 \hat{P}_{\text{comply}}(G, M)$$

### 5.2 双轴响应面（捕捉过度约束上限压制）
针对工程中观测到的 **Over-Constraint Ceiling** 现象，拒绝用单一二元通过率评价控制面优劣，定义二维响应向量：
$$\mathcal{Q}(G, M) = \Big(\hat{I}_{\text{comply}}(G, M),\;\; \bar{S}_{\text{ceiling}}(G, M)\Big)$$
- 轴 1（越低越好）：**护栏遵循信息量** $\hat{I}_{\text{comply}}$（衡量规则遵守的确定性与稳定性）；
- 轴 2（越高越好）：**工程解法上限质量** $\bar{S}_{\text{ceiling}} \in [0, 10]$（由独立盲审/测试覆盖深度/重构彻底性评分衡量）。

理想的公理化重构应推动系统向 **Pareto 前沿**移动（降低 $\hat{I}_{\text{comply}}$ 的同时不压低甚至提升 $\bar{S}_{\text{ceiling}}$），而非以牺牲前沿模型创造力为代价换取低违规率。

---

## 6. 正交重构算子与可证伪科学假设

### 6.1 四个正交重构算子（Refactoring Taxonomy）
将控制面重构操作形式化为作用于 $(G, S, PV)$ 的 4 个正交算子，以便阶段 4 消融归因：
- **$\mathcal{O}_1$（Dead-Edge & Orphan Pruning）**：删除无上游入口孤岛 $\mathcal{O}$ 与冗余重复说明边，压缩 $\sum T(v)$ 而不改变活跃 $FR$。
- **$\mathcal{O}_2$（Conditional Lazy-Loading）**：将入口必经边拆解并降级为条件边 $E_{\text{must}} \to E_{\text{cond}}$，使 $T_{\text{eff}}^{\text{branch}}(v)$ 显著下降。
- **$\mathcal{O}_3$（Deterministic Routing & Summary Offloading）**：将概率型自然语言判断（路由分流、范围防膨胀校验、分支/状态检查）下沉为确定性脚本与 Hook（$DP_{\text{NL}} \to PV_{\text{det}}$），关闭时 0 Token 开销、开启时仅注入单行紧凑状态摘要。
- **$\mathcal{O}_4$（State Bus Isolation）**：对高扇入共享工件 $s \in S$ 实施单一写入者隔离（Single-Writer Isolation）或仓库/个人配置分离，直接压低 $\text{SCI}(G, S)$ 与 $A_{\text{state}}$ 写竞争对。

### 6.2 可证伪科学假设（含明确否决条件）
- **H1（结构与语义耦合退化）**：在控制总加载 Token 相近的条件下，存在显式引用环（$A_{\text{struct}}$ 含非平凡 SCC）或跨文件语义冲突（$A_{\text{sem}} > 0$）的控制面，其 $\hat{I}_{\text{comply}}$ 显著高于无环无冲突版本。
  - *否决条件*：在旗舰与轻量两档模型上，耦合组与无环组的 $\hat{I}_{\text{comply}}$ 差异不具统计显著性（$p \ge 0.05$ 或效应量可忽略）。
- **H1b（隐式状态总线退化）**：在控制 $A_{\text{struct}}$ 无环且 $T_{\text{eff}}$ 相近的条件下，高 $\text{SCI}$ 的多写者共享状态仓库在长程多轮交互中的偏好漂移与账本覆写冲突率显著高于应用 $\mathcal{O}_4$ 后的单一写入者隔离版本。
  - *否决条件*：多轮交互中两组状态漂移/覆写冲突率无显著差异。
- **H2（传递上下文预测力假设）**：在复杂多步任务上，传递代理指标 $T_{\text{eff}}^{\text{branch}}(v)$ 与 $T_{\text{eff}}^{\text{all}}(v)$ 对任务失败信息量 $\hat{I}_{\text{comply}}$ 的解释力（相关性 / AUC）显著强于单文件 Token $T(v)$；且对于路由型入口，$T_{\text{eff}}^{\text{branch}}(v)$ 比 $T_{\text{eff}}^{\text{all}}(v)$ 具有更低的误报率。
  - *否决条件*：$T(v)$ 的预测力不弱于传递指标，或 $T_{\text{eff}}^{\text{branch}}$ 未能改善路由入口的误报率。
- **H3（公理化重构优于纯文本压缩）**：相比“保持拓扑不变、仅压缩提示词文字长度（Baseline 2，对应 *SkillReducer* 路线）”，应用 $\mathcal{O}_1$–$\mathcal{O}_4$（特别是 $\mathcal{O}_2 + \mathcal{O}_3$ 确定性下沉）在相近或更低总消耗 Token 下，能显著降低 $\hat{I}_{\text{comply}}$，且在前沿模型上不显著压低解法上限 $\bar{S}_{\text{ceiling}}$。
  - *否决条件*：单纯文本压缩（Baseline 2）在 $\hat{I}_{\text{comply}}$ 与 $\bar{S}_{\text{ceiling}}$ 上追平或超过 $\mathcal{O}_2 + \mathcal{O}_3$。

---

## 7. 审稿人反向挑刺预演（Anticipated Reviewer Objections）

在进入阶段 3 实验定稿前，提前针对顶会审稿人最可能提出的 4 个理论质疑锁定防线：

| 审稿人可能质疑 | 理论与实验回应防线 |
| :--- | :--- |
| **Q1：为什么套用 MIT 公理化设计，而不是直接用传统软件耦合指标（CK Metrics / Fan-in / Fan-out）？** | 传统代码耦合指标只度量静态调用图，缺乏“功能需求满足概率”的统一公理视角；MIT AD 同时提供**独立公理（三元解耦）**与**信息公理（概率成功率 $\hat{I} = -\log_2 \hat{P}$）**，恰好统一刻画“控制面架构耦合”与“大模型概率遵循退化”之间的因果桥梁。 |
| **Q2：AND/OR 边（$E_{\text{must}}$ vs $E_{\text{cond}}$）靠静态规则能分准吗？** | 承认静态规则存在分类误差（写进 Threats to Validity）；在阶段 3 中采用“确定性启发式规则（条件关键词/路由表结构）+ 人工抽样验证准确率（报告 Precision/Recall）”双保障，并同时报告 $T_{\text{eff}}^{\text{all}}$ 与 $T_{\text{eff}}^{\text{branch}}$ 两个边界。 |
| **Q3：离线分词估算器 `estimate_tokens` 与真实模型 Tokenizer（tiktoken / Claude / Gemini）有偏差怎么办？** | 离线估算器仅用于零依赖静态工具快速运行；阶段 3 实验协议中会用 `tiktoken` 等真实分词器在语料库上做皮尔逊/斯皮尔曼相关性校准（报告 $r / \rho$ 与最大相对误差），证明排序与回归结论对分词器不敏感。 |
| **Q4：小样本重复测试下，Jeffreys 平滑是否会扭曲 $\hat{I}_{\text{comply}}$？** | 论文中**同时报告原始通过率 $k_{\text{pass}}/N$、Wilson 95% 置信区间以及平滑后的 $\hat{I}_{\text{comply}}$**，统计显著性检验（McNemar / Wilcoxon / Fisher exact）直接基于原始二元成败观测执行，不依赖平滑值。 |
