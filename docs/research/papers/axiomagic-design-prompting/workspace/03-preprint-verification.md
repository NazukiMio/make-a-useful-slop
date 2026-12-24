# 阶段 3 前置产物：两篇 SKILL.md 预印本的原文级核查与可行性冷水

> **核查日期**：2026-12-17
> **核查方式**：arXiv 元数据检索 + 两篇 PDF 全文通读（各 12 页，逐表核对）
> **证据级**：两篇均为 `[PRE]`（arXiv v1 预印本，未见正式录用记录）
> **本文件用途**：替换 `01-literature-matrix.md` 中 L12 / L13 的"待原文精读"状态，并给出可行性研究的风险清单

---

## 一、存在性与元数据（已核验）

| 项 | 论文 A | 论文 B |
| :--- | :--- | :--- |
| 标题 | From Anatomy to Smells: An Empirical Study of SKILL.md in Agent Skills | Agent Skills Can Be Harmful: An Empirical Study of Skill-Induced Failures in LLM Agents |
| arXiv | `2607.01456` [cs.SE]，v1 提交 2026-07-01 | `2608.11888` [cs.AI]，v1 提交 2026-08-12 |
| 作者 | David Boram Hong, Aaron Imani, Iftekhar Ahmed | Gen Dong, Yanjie Gao, Liqun Li, Tianyin Xu, Yu Hua, Fan Yang |
| 单位 | University of California, Irvine | 华中科技大学 / Microsoft Research / Microsoft / UIUC |
| 发表状态 | 预印本；IEEE 会议模板排版（含 Index Terms），未见录用声明 | 预印本；未见录用声明 |
| 全文 | https://arxiv.org/abs/2607.01456 | https://arxiv.org/abs/2608.11888 |

**注意**：`01-literature-matrix.md` 中把 A 记为 "Hong, Imani & Ahmed (2026)"、B 记为 "Dong, Gao, Li, Xu, Hua & Yang (2026)" —— 作者与顺序均正确，无需修正。两篇均为单轮 v1，引用时须注明 `arXiv:xxxx.xxxxx v1 (2026)`。

---

## 二、论文 A 的 skill smells 查的是什么粒度（原文级结论）

**结论：100% 是单文件内部（intra-file）的自我检查，完全不涉及跨文件引用、扇出或共享配置文件。**

证据：

1. **数据单元是单文件，且抽样是"每仓库只留一个技能"**。完整漏斗（原文逐句核对）：
   - 起点：skills.sh 的公开 dump，**133,149 个技能，来自 8,808 个发布者、跨 13,460 个仓库**（平均约 9.9 个技能/仓库）；
   - 去非英文（fast-text / langdetect，与既有工作一致）→ **123,319** 个；
   - 周下载量 ≥10 → **58,311** 个；
   - **按仓库 star 数取前 10%，对应仓库 star ≥ 8,000**（注意：阈值作用在**仓库**的 star 上，不是技能本身）→ **5,410** 个；
   - 按技能名去重（同名保留 star 最高者）→ **4,061** 个；
   - **按 repository + owner 分组，每个仓库随机抽 1 个技能** → **241** 个（原文理由是"1 是各仓库中技能数的最小值，抽更多会让部分仓库代表性不足"）；
   - 3 个因命名不符 / 非默认分支 / 已删除而无法取回 → 最终 **238** 个 `SKILL.md`。

   也就是说：**约 13,460 个仓库被压缩成 238 个文件，仓库内多文件的全部关系在抽样阶段就被丢弃**。这一压缩是"跨文件治理仍属空档"这一判断的经验基础，引用时必须带上 8,808 / 13,460 这组分母，否则会高估可复用的跨仓库规模、低估多样性的损失。
2. **分类法单元是 H2 小节**。13 大类 / 44 小类语义成分（Table I），来自 224 个文件的 1,615 个 H2 小节。
3. **26 个 smell 全部指向单文件内容**（Table III）。示例：Stepless Workflow（整段散文未分步）、Option Buffet（给了多个方案不指定默认）、No Validation Step、Rationalization Loophole（94% 命中）、Buried Gotchas、Undelegated Detail、Lengthy Skill Body（>5,000 词）、Backslash Path、XML Included Description 等。
4. **最接近"跨文件"的只有 1 条，且方向相反**：`UD (Undelegated Detail)` 惩罚的是"**没有**把细节下沉到 reference 文档/脚本"，即它鼓励拆分，但检测仍只看被检查的那一个文件里有没有塞细节。它不检查拆分后多个文件之间是否成环、扇出是否过大、是否共享同一状态文件。
5. **跨技能成分在分类法里存在，但没有对应 smell**。Table I 含 `Related Skills (8.0%)` 与 `Skill in a Skill (1.7%)` 两个跨技能成分；但 Table II 显示 29 份最佳实践只覆盖 13 大类中的 7 类，`Other`（含 Skill in a Skill）覆盖数为 0。**跨文件治理恰好是这篇论文的空档**。
6. **检测器是单文件进、单文件出**。5 个静态 smell（词数/字符类）+ 21 个语义 smell（Qwen3.6-27B 4-bit AWQ，加权 F1 = 0.78 / P = 0.79 / R = 0.78，人工标注 53 个文件作 ground truth）。

**可直接引用的量级**：>99% 文件至少 1 个 smell；26 个中 11 个出现在超过一半文件；平均 10.5 个/文件；142 个多 commit 文件 × 1,199 次 commit 的纵向分析显示 smell 一旦引入极少被修复。

**两处需在引用前修正的口径问题**：
- Table IV 表头写 "Entire Sample (**228** Skills)"，而全文其余处口径为 **238**。引用 "94%"、"10.5 个/文件" 等数字时须注明这一不一致，或直接向作者确认。
- 代码/数据/复现材料指向**匿名仓库** `anonymous.4open.science/r/skill-smells/`（审稿期匿名链接），不是稳定公开数据集。想复用 238 文件语料需自行从 skills.sh dump 按同样协议重抽。

**最关键的空白（论文自述）**：Discussion 明确写 "The direct impact of individual skill smells on agent performance remains an open question"，其危害论述依赖对既有多长上下文/干扰文献的**类比推理**，没有做因果测量。这正是"实证信息量"路线可以补的位置。

---

## 三、论文 B 的基准、数据与开源情况（原文级结论）

**方法骨架**：差分测试（differential testing）——固定任务、verifier、仓库/容器状态、agent 框架、模型，只变技能配置；用 no-skill 或"语义匹配技能"跑作伪预言机（pseudo-oracle）。仅在参照跑通过（或更便宜）时，才把失败/成本回退归因给技能。

| 项 | 内容 |
| :--- | :--- |
| 基准 1 | **SkillsBench**：原文按 **84** 个任务 / 11 领域使用（SkillsBench 最新版自述 87 任务，属版本差异） |
| 基准 2 | **SWE-Skills-Bench**：**490** 个仓库型 SWE 任务实例（v1 口径为 49 技能 / ~565 实例） |
| 扩充手段 | 从 smithery.ai、skillsmp.com 抓公开技能；all-MiniLM-L6-v2 嵌入，余弦 ≥0.7，取 top-5，每任务至多 6 个技能变体 |
| 运行环境 | OpenCode 1.15.1 + Claude Opus 4.6；确定性程序化 verifier |
| 候选规模 | 成对比较空间 826 → **20,664**（约 25× 扩充）；实跑得 665 个候选标签 → 精炼后 **307 例**（125 功能失败 + 182 效率回退） |
| 效率回退阈值 | T = 2.0：token 比与耗时比均 > 1.0，且最大者 > 2.0 |
| 归因工具 | SKILLTRIAGE（GPT-5.5，3 次采样 2-of-3 多数票）；功能失败 exact 88.8% / 大类 93.6%；效率回退 exact 72.5% / 大类 79.7% |

**失败分类（125 例功能失败）**：Applicability Mismatch 2（1.6%）、Environment Mismatch 13（BDR 5 + ESM 8）、**Task-Implementation Fault 86（68.8%；IRF 46 + RRO 36 + OWG 4）**、Artifact Misplacement 24（19.2%）。

**成本分类（182 例效率回退）**：**Context Bloat 46（25.3%；SBCB 43 + SMB 3）**、**Excessive Procedure 114（62.6%；EE 17 + HIP 30 + EV 67）**、Dependency Resolution 22（12.1%）。

**开源情况（需分清三层，并注意"未查到"≠"未公开"）**：
1. **本文自身：逐节核对后，"未查到"任何代码 / 数据 / artifact 的公开入口。** 核对范围与结果：
   - 正文 **VII. Discussion** 两个小节（A. Future Research Directions、B. Threats to Validity）通读，仅讨论未来方向与效度威胁，**无可用性声明**；Threats to Validity 里提到的是"task specifications, verifier outputs, skill files, generated artifacts, and agent trajectories"这类**内部分析材料**，不是对外发布物。
   - 结论（IX）与参考文献（36 条）中同样**无 release / artifact / repository 链接**。
   - arXiv 元数据页亦**无 Comments 字段**、无作者声明的代码链接；页面上的 "Code, Data and Media" 面板只挂第三方检索服务入口（alphaXiv、CatalyzeX、DagsHub、GotitPub、Hugging Face），**不代表作者已发布**。
   - **限定**：以上只说明"论文与 arXiv 元数据未给出公开入口"，**不等于作者从未在其他渠道发布**。307 例数据集与 SKILLTRIAGE 的可得性应标为**待确认**（可直接向通讯作者 Yanjie Gao 询问）。因此下文关于"自建成本"的建议按**最坏情况**（无法直接复用）预留，而非断言其不存在。
2. **SWE-Skills-Bench**：v2 摘要明确 "Our code is available at https://github.com/ControllableModel/SWE-Skills-Bench"（v1 摘要给的是 `https://github.com/GeniusHTX/SWE-Skills-Bench`，两次版本 URL 不同，取用时先确认哪个是主仓）。
3. **SkillsBench**：仅查到 arXiv 预印本与第三方排行榜镜像，**未确认官方代码仓库**；标"待确认"。

---

## 四、是否已有人把 MIT 公理化设计用于提示词 / Agent 技能

**核查结论：未查到。** 以下检索式均未命中"AD 用于提示词/技能架构分析"的工作：
`axiomatic design + prompt engineering + LLM`、`Suh independence axiom + prompt`、`design axioms + agent skill architecture`、`information axiom + prompt reliability`、`applying design matrix to prompt`。

检索到的三类相邻工作（方向均不同）：

| 工作 | 关系 | 与你的差别 |
| :--- | :--- | :--- |
| Akay & Kim (2021), *Artificial Intelligence Tools for Better Use of Axiomatic Design*, IOP CSME, DOI `10.1088/1757-899x/1174/1/012005` | **AI 服务 AD**：用 NLP/词嵌入自动抽取 FR、做功能耦合分析 | 方向相反；对象是工程设计文档，不是提示词仓库 |
| *When to Stop Decomposing: LLM-Assisted Quality Gates for Functional Requirements*（IEEE，仅见检索摘要） | 直接引用 Suh 独立公理，判定 LLM 辅助 FR 分解的停止时机 | 对象是需求分解流程；**未读原文，标"待确认"** |
| Joshi et al. (2026) SSRN `10.2139/ssrn.7341198`；Homay et al. (2026) INDIN `10.1109/indin68935.2026.11802473` | AD / 独立公理用于企业 AI 战略框架、工业自动化软件架构 | 系统架构层，非自然语言控制面 |

提示词结构侧的同领域工作（都不用 AD 框架）：Prompt Smells（Ronanki et al., CAIN 2024）、Prompt Graph 充要条件（Macedo, 2026）、SkillReducer、以及本文件核查的两篇。

**含义**：这个映射确实是空位，但空位也意味着**没人替你验证过映射合法性**，举证责任全在你身上。

---

## 五、可行性冷水（按杀伤力排序）

### 冷水 1：信息公理在你的用法里可能只是单调变换
Suh 的信息公理定义在"设计参数的实际概率分布落在设计区间内的概率"上。你的 $\hat I_{\text{comply}} = -\log_2 \hat P_{\text{comply}}$ 实质就是"护栏遵循失败率"的 $-log_2$ 变换——**单调变换不改变任何排序**。审稿人一定会问：把"公理化"三个字删掉，你的结论会变吗？如果不变，公理化只是修辞外壳，不是方法贡献。

### 冷水 2：独立公理的三个分类，软件工程里有几十年替代品
设计矩阵 / 解耦 / 耦合三态 ≈ DSM 聚类、SCC 缩点、CK 度量、fan-in/fan-out。你必须证明 AD 三分类能给出常规图度量**给不出**的预测力（例如在控制 token 总量后，含环组的通过率显著更差），否则就是重新发明轮子。

### 冷水 3：论文 B 的实证直接顶掉你两条假设中的一条半
- **"Token 膨胀 → 更容易犯错"站不住**：182 例效率回退里，Context Bloat 只占 25.3%，且常驻正文（SBCB）43 例是主因；**62.6% 是 Excessive Procedure**，其中"过度验证"单项 67 例（36.8%）、重实现流水线 30 例。伤害主要来自"技能把可选动作变成必做流程"，**不是字多**。论文原话：效率回退 "are not explained by prompt length alone"。
- **"循环引用/扇出乱 → 犯错"没有支撑**：功能失败 68.8% 是 Task-Implementation Fault，即**看似相关的技能让 agent 把必做元素做错（IRF 46）或漏做（RRO 36）**，只有 1.6% 是"技能不相关"。这个机制更像**约束冲突/默认值覆盖**，支持你的 $A_{\text{sem}}$ 语义冲突层，但**不支持** $A_{\text{struct}}$ 拓扑层。
- **地板效应风险**：SWE-Skills-Bench v2 报告 **92/98 个技能无统计显著效果**，平均通过率仅 76.6% → 76.9%。在这种信噪比下，你要测的"结构变乱导致 P 下降"很可能测不出可检出的信号。

### 冷水 4：跨文件语料你得自己造
论文 A 的抽样是"每仓库一个技能"，这是 marketplace 数据结构决定的，不是疏忽（13,460 个仓库 → 238 个文件）。要研究仓库级控制面，你基本必须自建"整仓多文件"语料（论文 A 全文没做，论文 B 也不做——它只归因现象，不改结构）。这既是你的机会，也是你最大的工作量与最大被拒风险（语料自造 → 外部效度质疑）。**注意**：论文 B 的 307 例数据集是否可索取尚属"待确认"，若能拿到可省掉归因部分的重建成本，但不改变"跨文件语料需自建"这一结论。

### 冷水 5：同类结构微调的效应量可能小到测不出来
SkillsBench 控制实验（Xu & Wu, 2026, `arXiv:2605.31408`，30 任务 × 2 模型 × 6 条件 × 5 次重复 = 1,800 行）发现：低抽象 vs 高抽象提示的差异为 **+0.7 / −6.7 个百分点，95% bootstrap CI 均跨零**；加一个示例为 +0.7 / +1.3 个百分点。提示：呈现粒度类改动效应量在**个位数百分点甚至零**。你的实验必须按"效应量 1–3 pp、每格 ≥5–10 次重复、任务为单位做配对检验"来估算成本，否则极易得出全零结论并误判"公理化无用"。

---

## 六、仍然值得测的三个实在点（按性价比排序）

### R1（最高优先）跨文件静态审计 + 配对消融
- 对象：自建 20–40 个真实多文件技能/控制面仓库（含 `SKILL.md` + `procedures/` + `references/` + `hooks/`）。
- 干预：同一技能包做两版——**原始拓扑** vs **解耦后拓扑**（打破跨文件循环、削减超阈值扇出、多写者共享状态改为单一写入者），并**对齐总 token**（关键：否则无法把效应归给拓扑）。
- 度量：确定性 verifier 的通过率（配对）、token、步数。
- 为什么站得住：这正是论文 A 亲口留下的未来工作（"quantify the causal impact of individual skill smells on agent performance"），而论文 B 只做归因不做改造。**token 对齐**这一步是审稿人最买账的设计。
- 主要风险：可能测出零效应（见冷水 3/5）→ 那就诚实报告"拓扑在 token 对齐后无显著效应"，本身是对该领域有用的负结果。

### R2 把主因从"token 膨胀"改成"程序性负担"
- 依据：论文 B 的 Excessive Procedure 62.6%（过度验证 67 例）。
- 干预：把"强制校验清单/重流水线"改为**条件触发**（按任务不确定性、改动规模决定验证深度）。
- 度量：同通过率下 token / 耗时下降幅度；并检验是否出现"漏检 ↑"的代价。
- 优势：这个假设有论文 B 的 67 例直接支撑，比"字数膨胀"论点硬得多；且与你的 $\mathcal{O}_2/\mathcal{O}_3$ 算子天然重合。

### R3 语义冲突（$A_{\text{sem}}$）的小规模可控实验
- 依据：论文 B 的 IRF（46 例）+ RRO（36 例）= 覆盖/漏做，正是"两个来源对同一要素给出互斥默认值"的表现（论文里的百分比 vs 比率、`langchain` vs `langchain_classic` 路径）。
- 设计：单机可控——两个技能文件对同一必做要素给出不同默认（单位、包名、输出格式），测 agent 的冲突检出率、消解正确率、以及"显式声明优先级"能否修复。
- 优势：不需要大基准、成本低、结论清晰；直接对应 Suh 的耦合概念（同一 FR 被两个 DP 影响 → 耦合）。

---

## 七、写作层面建议

1. **不要把 AD 当作因果解释**，把它降级为"组织术语 + 三分类视角"；主贡献放在可测的静态审计、配对消融、效应量报告上。
2. 论文 A/B 必须**正面对比**而不是回避：A 给你"单文件坏味道已饱和"的证据，B 给你"危害机制不是长度"的证据。把这两点写进 Motivation，反而证明你的角度（跨文件 + 程序性负担 + 语义冲突）是剩下的真空白。
3. 引用 A 的 "99%"、"10.5 个/文件" 时注明 228 vs 238 的口径不一致；引用 B 的 SkillsBench 任务数时注明 84 vs 87 的版本差异。
4. 事先写好否决条件：若"token 对齐后拓扑效应不显著"且"程序性负担改写效应 <2 pp"，则本课题应转为**工具/经验报告**而非理论框架论文。

---

## 八、检索与核查留痕

- 检索工具：托管学术检索（arxiv / crossref / sciverse）+ 网页检索；共 4 轮，命中 51 条候选。
- 全文来源：`refs/hong2026-skillmd-smells.pdf`（2,438,116 B，sha256 `69395a9f…4025e`）、`refs/dong2026-skill-harmful.pdf`（345,514 B，sha256 `98455114…e883`），均下载自 arxiv.org；另取 `refs/dong2026-abs.html`（43,498 B，sha256 `816c6c90…de6b`，arXiv 元数据页）用于核对 Comments 字段与"Code, Data and Media"面板内容。
- 未完成项：`When to Stop Decomposing`（IEEE）全文未获取，仅据检索摘要，已在正文标注"待确认"；SkillsBench 官方代码仓库未确认；论文 B 的 307 例数据集与 SKILLTRIAGE 可得性未确认（论文与元数据页均无入口，需向作者询问）。
