<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 科研计划工程实测补充（Addendum）：面向提示词 MIT 公理的原型反馈与方法论修正

> **关联主开题报告**：[axiomatic-design-for-agent-prompts-proposal.md](./axiomatic-design-for-agent-prompts-proposal.md)  
> **文档用途**：汇总 MakeAUsefulSlop (MAUS) 自指原型落地静态审计器、落地共享运行时约束、以及复用到原版 MIT 等轴测建筑群 UI 后的真实工程发现，供学术 AI 与研究者修订形式化模型、实验协议与论文评价维度。  
> **编制日期**：2026-12-15

---

## 1. 必经边 vs 条件路由边：静态全闭包 $T_{\text{eff}}(v)$ 的系统性高估与 AND/OR 图修正

### 1.1 真实工程观察
在原开题报告第 4.3 节中，$T_{\text{eff}}(v)$ 沿静态引用边做传递闭包求和（所有可达节点去重叠加）。但在 MAUS 仓库自身（`skills/make-a-useful-slop/SKILL.md`）实跑后，静态分析立刻暴露出一个显著偏差：
- `SKILL.md` 本身体积仅 `T = 1,396` tokens，出度 `out = 22`（略超 20 阈值），但沿可达闭包展开后的 `T_eff = 24,095` tokens，占全仓总 Token（`27,159`）的 **88.7%**，从而在静态规则下直接触发 `bloated` 判定。
- 然而在实际运行时，`SKILL.md` 承担的是**“入口路由目录”**职责（按用户意图或项目档位条件跳转至 `onboarding.md`、`frontend.md`、`slop-audit.md` 等单一分支），单轮任务真实进入上下文窗口的是“入口 + 命中的 1~2 条分支”，并非 22 条分支同时展开。

### 1.2 对理论框架的补充修正（建议写入第 4.2 / 4.3 节及第 7 节数学收敛）
建议将静态提示词依赖图从简单有向图 $G=(V, E)$ 升级为**条件与必经二元标注图（AND/OR Prompt Dependency Graph）** $G=(V, E_{\text{must}} \cup E_{\text{cond}})$：
1. **静态上界（Worst-Case Transitive Upper Bound）** $T_{\text{eff}}^{\text{all}}(v)$：当前原型的全闭包算法，适合检测“如果助手被诱导全量预加载或发生失控级联读取”的最坏上下文压力；
2. **条件单路最重负荷（Heaviest-Branch Footprint）** $T_{\text{eff}}^{\text{branch}}(v)$：经过所有 $E_{\text{must}}$ 必读边后，在每个条件路由节点仅选取最大单条出边 $e \in E_{\text{cond}}$ 展开；
3. **任务条件期望负荷（Task-Conditioned Expected Context）** $\mathbb{E}_{\tau}[T_{\text{eff}}(v \mid \tau)]$：按典型任务分布统计实际触发分支的概率加权 Token 消耗。

**新增实证对比项（加强假设 H2）**：在基准测试中同时检验 $T(v)$、$T_{\text{eff}}^{\text{all}}(v)$ 与 $T_{\text{eff}}^{\text{branch}}(v)$ 对多步任务失败率 $\hat{I}$ 的解释方差（$R^2$ / AUC），避免审稿人质疑“路由分发树被静态分析误判为上下文爆炸”。

---

## 2. 第三层耦合：共享可变状态总线矩阵 $A_{\text{state}}$（Blackboard / Common Coupling）

### 2.1 真实工程观察
原开题报告在 4.2 节以 $A_{\text{struct}}$（引用边耦合）和 $A_{\text{sem}}$（隐式语义冲突）为主体，仅在说明中略提“跨职责域共享全局规则污染”。在 MAUS 自身实测中呈现出一个极具代表性的结构现象：
- **显式结构环 = 0**（Tarjan SCC 为空，引用拓扑完全 DAG 化）；
- 但同时存在 **5 个高扇入共享文件/状态令牌**被多个无直接依赖关系的规程交叉读写：
  - `docs/spec/decisions.md` 被 **10 份**提示词与子代理引用；
  - `prefs.json` 被 **9 份**规程读取或写入；
  - `.maus/profile` 被 **8 份**规程读取；
  - `docs/spec/deferred.md`（5 份）、`habits.json`（2 份）。

换言之，现代多 Skill Agent 系统即使实现了引用图无环（$A_{\text{struct}}$ 为严格下三角），仍会通过**共享持久化账本 / Blackboard 文件**发生典型软件工程中的**公共耦合（Common / Blackboard Coupling）**：一个规程顺手改写 `prefs.json` 或 `decisions.md`，另一个毫无调用关系的规程在下一轮读入后行为突变或相互覆盖。

### 2.2 对理论框架与假设的补充
1. 正式将**双层耦合**扩展为**三元独立公理模型** $(A_{\text{struct}}, A_{\text{state}}, A_{\text{sem}})$：
   - 定义“提示词节点 $\times$ 共享持久化状态工件”二部图 $B \in \{0,1\}^{|V| \times |S|}$（进一步区分读 `R` 与写 `W`）；
   - 通过 $A_{\text{state}} = B_{\text{write}} B^{\top}$ 投影得到隐式状态写-读竞争矩阵。
2. **建议增补子假设 H1b（隐式状态总线退化假设）**：在控制显式引用环为 0（$A_{\text{struct}}$ 完全解耦）且总 Token $T_{\text{eff}}$ 相近的条件下，共享状态写竞争度（多写者-多读者节点数）更高的 Skill 仓库，在长程多轮交互中的历史偏好漂移率与账本覆盖冲突率显著高于单一写入者隔离（Single-Writer Isolation）架构。

---

## 3. 控制面 vs 人类文档的边界污染与语料预处理协议（Construct Validity）

### 3.1 真实工程观察
原开题报告 5.2 节提出“构建开源多 Skill / Agent 框架 / 规则仓库语料库”，但在 MAUS 工程实装（Stage A）中我们真实踩中了两个直接威胁**构造效度（Construct Validity）**的静态扫描噪声：
1. **单文件 / 人类文档混入污染（Document Leakage）**：
   - 很多普通代码仓库仅包含一份人类阅读的 `README.md` 或一份简短 `CLAUDE.md`，并不存在真正意义上的“多文件提示词控制系统”；
   - 若将 `README.md`、`CHANGELOG.md`、架构说明等人类文档纳入静态分析，既会虚高节点数 $T(v)$，又会在 `README` 提及规程路径时凭空制造伪耦合边与孤立节点报警。
2. **负面禁令引发的幽灵依赖边（Negation-Induced Phantom Edges）**：
   - 提示词中常见防御指令（如 `must not read docs/audit/`、`never pass X.md`、`skip Y.md`）。朴素 Markdown 正则若不剔除代码块与否定行，会把“禁止读取某文件”反向解析成一条强依赖边，从而误报循环跳转环（False-Positive SCC）并虚高 $T_{\text{eff}}$。

### 3.2 对第 5.2 节开源语料基准的直接改进
建议在论文研究方法部分确立**控制面资产准入与清洗协议（Control-Plane Inclusion & Hygiene Protocol）**作为开源数据集构建标准：
- **仓库级准入判准**：排除仅含单份项目说明（如单一 `CLAUDE.md` + `README.md`）的普通应用仓，仅纳入满足多资产结构特征的仓库（独立技能入口文件、预算契约、或 $\ge 2$ 个独立提示词控制文件）。
- **文件级三层过滤**：
  1. 默认排除标准人类阅读文档（`README*`、`INSTALL*`、`CHANGELOG*`、用户指南/规范目录）及带人工隔离标记的文件；
  2. 支持仓库声明式排除表（如 `.maus/promptignore`）；
  3. 引用抽取前先剥离围栏代码块与否定排除句，仅保留正向可执行的加载/跳转引用。

这组工程规则不仅让 MAUS 在非提示词仓库自动隐身，也使“静态解析噪声控制”本身成为论文方法论可复现性（Reproducibility）的重要贡献点。

---

## 4. 过度约束惩罚（Over-Constraint Ceiling）与自明性：信息公理的非单调张力

### 4.1 真实工程观察
MAUS 在演进到 v0.8–v0.9 阶段时反复出现一个重要经验现象：
- 传统软件工程里，$A_{\text{struct}}$ 解耦几乎总是单调有益；但在 Agent-in-the-Loop 中，**为了补齐功能需求（FR）而堆砌的防御性条文（尤其面对能力不断跃升的前沿模型时），会产生“过度约束上限压制（Over-Constraint Ceiling）”**——提示词把实现路径卡得过死，虽然违规率降低了，但模型的方案创造力与一次重构彻底度反而低于适度放权（Ambition / Boost 模式）的对照表现。
- 另一方面，即使用户要求“用大白话表达规则”，若规则缺少**自明性（Self-Evidence）**（即一句指令需依赖读者脑补隐含前提或跨去读另一份文档才能理解），不同家族模型（尤其较轻量模型）在规则对齐阶段会迅速产生歧义退化。

### 4.2 对论文实验设计的建议（跨模型交互效应）
在原计划第 5.2 节跨模型实验中（旗舰模型 vs 轻量模型），建议避免只用单一二元通过率 $\hat{P}_{\text{success}}$ 评估，而是引入**双轴响应面（Guardrail Compliance vs Solution Ceiling）**：
- 测量维度 1：**护栏遵循成功率** $\hat{P}_{\text{comply}}$ 与信息量 $\hat{I}_{\text{comply}} = -\log_2 \hat{P}_{\text{comply}}$；
- 测量维度 2：**架构/工程解法上限质量**（独立盲审评分、边界覆盖深度、重构彻底性）；
- 检验在**结构解耦 + 自明性表述**后，是否能在不压低前沿模型解法上限（甚至允许按模型能力分层放松指令约束）的同时，稳定压低轻量模型的违规信息量 $\hat{I}$。

---

## 5. H3 的可操作重构算子分类（Refactoring Taxonomy）

原开题报告假设 H3 提出“拆分重构强耦合 Skill 图后可降低 $\hat{I}$”，结合 MAUS 从 v0.5 到 v0.9 Stage B 的实际演化轨迹，建议将 H3 的实验组重构操作精确固化为以下 **4 个正交重构算子**，便于消融实验逐项归因：

| 重构算子 | 解决的公理退化 | MAUS 工程原型实例 |
| :--- | :--- | :--- |
| **O1 · Dead-Edge & Orphan Pruning** | 清除无上游入口的孤岛节点与冗余说明跳转 | 合并冗余的独立审计视图与弹窗提示，剔除重复说明段落 |
| **O2 · Conditional Lazy-Loading** | 缓解入口扇出过载与传递 $T_{\text{eff}}^{\text{all}}$ 膨胀 | 将长规程保留按需读取入口，仅在命中触发条件时再加载细节文档 |
| **O3 · Deterministic Routing & Summary Offloading** | 将 LLM 容易犯错的概率型分支判断转化为确定性过程变量（PV） | 将“任务路由表”“范围防膨胀检测”“版本/分支校验”下沉到脚本与 Hook（如 `handoff_core.py`、`harness_probe.py`），**关闭时 0 Token 开销，开启时仅注入 1 行紧凑状态摘要** |
| **O4 · State Bus Isolation** | 压缩 $A_{\text{state}}$ 写入竞争面 | 将仓库级配置与个人偏好隔离，敏感步骤只读不改写全局配置，明确单一写入入口 |

在论文实证中，可以单独比较“仅压缩文字长度（Baseline 2）” vs “应用 O2+O3（将路由确定性下沉为 1 行 Hook 摘要）”对信息量 $\hat{I}$ 的下降幅度——**O3（Deterministic Offloading）很可能是带来最大收益的单一机制**。

---

## 6. 同构等轴测可视化（Isomorphic Metaphor）与工具人因评估

### 6.1 从“独立文本专页”到“同构建筑群”的设计演进
原开题报告第 5.1 节最初设想“在 MAUS Studio 中新增专属「提示词工程审计」独立页面，与现有代码行数 MIT 城市图隔离”。
在真实界面体验过程中，我们发现单独另起一页表格/卡片清单反而带来了**认知割裂与功能膨胀**：用户本就已经学会用原版 **MIT 独立公理 2.5D 等轴测建筑群**（`city.js` + `city-page.js`）看懂“楼房 = 文件、街区 = 模块、红楼/虚线箭 = 循环隐患”。

因此原型已将提示词公理直接**同构复用**进原版 MIT 建筑群容器（通过顶部切换标签共存于同一心智模型下）：
- **空间同构映射**：最多 6 个固定职责街区（入口引导 / 档位规则 / 流程规程 / 宿主适配 / 子代理 / 提示词），完全遵守原版网格槽位上限（$\le 7$）；
- **视觉编码迁移**：楼高从代码 LOC 无缝切换为单文件 Token $T(v)$；珊瑚红高亮自动从“循环文件”扩展为“Tarjan SCC 循环跳转节点 $\cup$ 扇出过载节点”；弧线光点与右侧排行支持从 `$T_{\text{eff}}$ Top 榜` 一键飞入对应街区高亮建筑。

### 6.2 建议增加工具可用性评估（Human-Centered Tool Evaluation）
如果论文投向 *ICSE / FSE / ASE* 或 *IEEE/ACM CAIN*，除了离线静态指标与 Agent 跑分，**同构可视化 vs 平面 Markdown/JSON 审计报告的人因对照（User Study / Think-Aloud）**会是一个非常亮眼的加分章节：
- 任务示例：让 8–12 名真实开发者在盲测仓库中定位“哪条指令引起循环跳转 / 哪个入口导致上下文爆炸”，比较两组（平面清单报告 vs MIT 同构建筑群视图）的**定位耗时、定位准确率与一次改对率**。

---

## 7. 2026-12-15 工程原型现状与 Case Study 0 基线快照

供学术 AI 在生成实验脚本与案例分析章节时直接引用当前真实代码状态：

### 7.1 已落地原型文件映射
- **静态提示词公理引擎**：[skills/make-a-useful-slop/tools/prompt_structure_check.py](../../skills/make-a-useful-slop/tools/prompt_structure_check.py)（零外部依赖 Python，支持 `--repo` 与 `--markdown` 输出，内置 Tarjan SCC、$T(v)$ / $T_{\text{eff}}(v)$、孤立节点、扇出阈值检测、共享状态耦合扫描、默认人类文档排除与 `.maus/promptignore` 加载）。
- **人类可读默认过滤模板**：[templates/promptignore.default](../../templates/promptignore.default)。
- **同构前端可视化实现**：[src/studio/ui-src/kits/workshop/city.js](../../src/studio/ui-src/kits/workshop/city.js) 与 [src/studio/ui-src/kits/workshop/city-page.js](../../src/studio/ui-src/kits/workshop/city-page.js)（`promptAuditToCity` 数据适配器，作为 MIT 独立公理详情弹窗的 `Beta` 标签页按需触发）。

### 7.2 自指样本（MAUS 本仓 `v0.8.0-beta / v0.9-stage-b`）实测基线（2026-12-15）
直接运行 `python3 skills/make-a-useful-slop/tools/prompt_structure_check.py --repo .` 的真实审计快照：

| 静态指标 | 2026-12-15 实测值 | 对论文分析的意义 |
| :--- | :--- | :--- |
| 审计结论 `verdict` / 评分 | `bloated` / `8.0 / 10` | 触发点恰恰是 `SKILL.md` 全闭包 $T_{\text{eff}}$ 越界，直观支撑第 1 节“AND/OR 边区分”动机 |
| 纳入节点数 `file_count` / 边数 | `34` 份控制面文件 / `77` 条有向引用边 | 已自动剔除人类文档（`ignored_count = 1`，另含仓库默认跳过目录与 `<!-- HUMAN-ONLY` 隔离） |
| 显式循环 `cycles` / 孤立节点 | `0` 组 / `0` 份 | 说明 MAUS 经过早期规整，显式引用网已保持无环且无悬空死节点 |
| 扇出过载 `fanout_overload` | `SKILL.md`（`out_degree = 22 > limit 20`） | 典型的单入口总线扇出特征 |
| 总负载 $\sum T(v)$ / 最大全闭包 $T_{\text{eff}}$ | `27,159` tokens / `24,095` tokens | `SKILL.md`（1,396）、`profiles/strict.md`（20,404）、`profiles/standard.md`（20,054）居传递前列 |
| 共享状态耦合 `shared_state_coupling` | `decisions.md`（10）、`prefs.json`（9）、`.maus/profile`（8）、`deferred.md`（5）、`habits.json`（2） | 直接实证了第 2 节提出的“无环但高共享状态耦合”现象 |

---

## 8. 附给专用学术 AI 的增补行动项（接续主提案第 7 节）

1. **形式化增补**：在主设计矩阵方程中同时纳入 $A_{\text{state}}$，并把 $T_{\text{eff}}(v)$ 细化为 $T_{\text{eff}}^{\text{all}}$ 与 $T_{\text{eff}}^{\text{branch}}$。
2. **数据清洗统一**：在抓取开源 Claude Skills / Cursor Rules / Agent 仓库语料时，使用并验证第 3 节的控制面准入规则与否定句过滤规则，报告过滤前后的分布差异（可用作论文中的数据质量审计小节）。
3. **重跑自举纵向对比**：利用 MAUS 的 Git 历史快照（可回溯早期未拆解 `SKILL.md` 前的版本 vs 当前 `HEAD`），在可控任务集上先做一轮纵向前实验（Longitudinal Case Study），观察 O2 + O3 算子前后的 $\hat{P}_{\text{success}}$ 与实际耗时变化。
