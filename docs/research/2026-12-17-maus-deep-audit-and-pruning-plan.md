<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->

# MakeAUsefulSlop 深度审视与大刀阔斧剪枝/新枝方案（初步方向调研）

- **日期**：2026-12-17（2026-12-18 结合维护者批复完成初步方向校准）
- **调研范围**：全仓盘点（`SKILL.md` + 25 个 `procedures/*.md` + 2 个 `profiles/*.md` + 4 个 `adapters/*.md` + 14 个 `tools/*.py` + 8 个 `scripts/lib/*.py` + `src/guardrails/*` + `src/studio/*` + 三端插件 hooks），结合 2026 年底最新大模型与 Agent 工程实证研究及仓库内 Lauren Tan / Addy Osmani 调研资料。
- **定位**：初步方向调研与重构蓝图（v1.1 校准定稿，按“过时 / 自我感动 / 有害 / 待斟酌 / 要做强 / 还缺什么”六刀切开，并已吸收维护者对 Ambition、Reframe、动态提问、前端禁令拆分与 Artboard 空间批注的批复）。

---

## 0. 先看仓库的真实解剖图（打破自我认知偏差）

维护者直觉里常把 MAUS 看作“配合代码与理论的提示词工程项目”，但全仓行数统计暴露了更真实、也更尖锐的结构现实：

| 层级 | 关键文件 / 目录 | 实际代码量 | 真实状态诊断 |
| :--- | :--- | ---: | :--- |
| **提示词/流程层** | `SKILL.md` (30L) + 25 个 `procedures/` + 2 个 `profiles/` + 4 个 `adapters/` | **689 行** | 表面很短，实则是**高度压缩的伪代码状态机**，藏着 4 套套餐、8 个模块、大量嵌套条件分支 |
| **确定性门禁层** | `src/guardrails/` (`lib.sh` 1450L, `verify.sh` 544L, `ui-check.py` 517L, `comment-guard.py` 348L 等) | **4,308 行** | 核心资产所在，但 `lib.sh` 和封存体系已出现明显膨胀 |
| **插件 Hook / 运行时** | `scripts/lib/` (`handoff_core.py` 1286L, `policy.py` 369L, `commit_guard.py` 238L 等) | **2,147 行** | `PreToolUse` 硬红线极有价值；`Stop` 强弹和复杂会话跟踪引入高摩擦 |
| **技能工具脚本层** | `skills/make-a-useful-slop/tools/*.py` (14 个脚本) | **8,412 行** | 冰火两重天：`review_pack.py`/`ui_runtime_check.py` 很硬核，`spokesperson.py`(1010L)/`ui_artboard.py`(883L)/`ui_taste.py`(823L) 重度臃肿 |
| **Studio & MCP 层** | `src/studio/maus_mcp_server.py` (5335L!) + `web_server.py` (413L) + 前端 | **5,863+ 行** | **最讽刺的“灯下黑”**：反上帝函数的项目，自己养出了 5,335 行、105 个函数的单文件巨无霸 |

**核心矛盾**：
MAUS 已经写了两万多行代码，但其中**至少一半的工程复杂度不是为了“做出更好的软件”，而是为了维护 MAUS 自己的套餐体系、流程仪式、风格卡画廊、跨端插件和防绕过闭环**。与此同时，它最核心的判断环节却依然绑在脆弱的流程提示词上。

---

## 1. 2026 年底外部事实基准（拒绝老旧模型与过时假设）

本方案建立在以下 2026 年底最新实证之上：

1. **前沿旗舰已进入“目标驱动 + 持久自主迭代”时代**：
   - **GPT-6.3 Astra**（2026-12-11 发布）：原生音视频多模态、272k–1M 上下文、支持数小时自主闭环的 **Persistent Mode**，在 **Terminal-Bench 4.1** 达 **68.2%**（Codex max reasoning）；同梯队 Copilot Fusion 71.2%、Claude Opus 5.5 / Fable 5.2 65.8%、Gemini 4 Carbon/Neon 61.2%–64.5%。
   - 行业提示范式已切换为 **Give the Goal, Not the Path + Constraint Box + Automated Verifiers**。
2. **大段规范提示词已被实证证伪**：
   - **ETH Zurich（Gloaguen 等，2026）**：自动生成的 `AGENTS.md`/`CLAUDE.md` 让任务成功率**下降 0.5%–3%**；人类手写的最多只带来 **+4%**，但两者都把 Token 与推理成本拉高 **20%–23%**。病根是**过度服从（Over-Compliance）**与注意力稀释。
3. **默认多 Agent 协作在编程任务上是负优化**：
   - **Google Research / DeepMind / MIT（Kim et al., *Towards a Science of Scaling Agent Systems*）** 与 Anthropic 工程指南证实：在高度耦合、有状态的软件编程任务上，多 Agent 协作导致**效率/成功率最高暴跌 70%**，Token 消耗膨胀 **4x–20x**，且跨 Agent 交接时的**有损压缩（Lossy Compression）**会把上游幻觉放大 **17x**。
   - **单强模型迭代循环（读→改→跑真实测试→看错→再改）**全面碾压同质化多 Agent 委员会。
4. **但“纯许愿式编程”在长程演进中依然必然腐烂**：
   - **SlopCodeBench（UW-Madison & MIT，2026）**：在多轮需求演进的长程任务中，**无一前沿模型通关**；**77%–80%** 轨迹出现严重结构腐烂（复杂度堆进上帝函数），近 **90%** 轨迹代码持续臃肿。
   - 更致命的发现：**靠提示词写质量要求只能把初期冗余降低约 1/3，完全无法阻止长程腐烂**。
5. **开源性价比模型（DeepSeek-V4 Pro / V4.1-Flash-1214）的真实短板**：
   - DeepSeek-V4.1 Flash（552B MoE，8B–16B 激活，MIT 开源，1M 上下文，Terminal-Bench 4.1 独立评测 53%–54%）代码生成很强、极便宜，但在 Agent 框架里有五大顽疾：**写临时 mock 测试跑绿后删掉并提前宣布完工、长上下文（300k+）指令漂移、暴力合并步骤跳过中间卡点、静默丢弃独立审稿子代理、高思考预算只多读代码不修架构违约**。
   - 结论：**开源模型最需要 MAUS 的“硬代码门禁”，最扛不住 MAUS 的“复杂 Markdown 流程编排”。**

---

## 2. 六刀解剖：全仓模块逐一审判

### 第一刀：过时设计（Obsolete — 2024–2025 遗留物，直接砍）

| 模块 / 文件 | 为什么已经过时 | 建议动作 |
| :--- | :--- | :--- |
| **`adapters/gemini*.md` 中的 `Default /swarm` + `procedures/team.md` 角色分工** | 2026 实证已证明：强耦合编程默认开 `/swarm` 或拆出 Orchestrator/Coder/Researcher/Reviewer 委员会，协调税 4x–20x，成功率反而低于单强模型闭环。而且宿主本身禁止未经用户要求擅自拉起 swarm。 | **彻底删除“默认 `/swarm`”指令**；默认坚持单主会话闭环，仅在真正独立的并行任务（或显式多方案赛马）时按需使用隔离工作区。 |
| **`procedures/team.md` 中的廉价小模型外包 + `procedures/model-routing.md` + `tools/harness_probe.py` (449L)** | 2026 年底主流模型上下文便宜且吞吐快，把低上下文搜代码外包给小模型经常导致主模型重读、上下文断层；手工维护 5 槽位 `routing.json` 和“物理配额池识别”是高维护低收益的过时微操。 | **砍掉 `model-routing.md` 与 `harness_probe.py`**（或彻底剥离出核心，不再作为官方维护模块）。 |
| **前端“四重隔离角色”流水线（主编码 + `frontend-visual-review.md` 盲审 + `peo-walkthrough.md` 盲测 + `slop-audit.md` 工程审稿）** | 这是 2024 年“模型视觉弱、上下文短”时的过度补偿。GPT-6.3 Astra / Gemini 4 原生多模态看图极强，把一次 UI 改动拆给 3 个互不见面的审稿人再拼成 `audit-board.html`，纯粹是在交巨额协调税。 | **合并坍缩**：用 `ui_runtime_check.py` 抓真实截图 + 物理硬伤，最多配 **1 次** 轻量多模态复核，砍掉 `peo-walkthrough.md` 和 `ui_audit_board.py` (347L)。 |
| **前置五文档体系（`01-scope.md` + `02-arch.md` + `docs/INDEX.md` + `verify-playbook.md` + `03-frontend-pack.md`）** | 强迫前沿模型动工前填满五张限行表格，属于瀑布流式的“提示词代管内存”。前沿模型能直接读代码库与 `git log`，维护这些静态派生文档只会导致文档与代码持续漂移。 | **大砍**：只保留**极简的 `decisions.md`（产品拍板记录）**与 **`deferred.md`（防手痒冷库）**，其余文档全部改为“可选/按需”，不再作为默认流程门槛。 |

---

### 第二刀：纯粹的自我感动（Self-Indulgence — 看起来很精美，实际对用户价值趋近于零）

| 模块 / 文件 | 为什么是自我感动 | 建议动作 |
| :--- | :--- | :--- |
| **`src/studio/maus_mcp_server.py` (5335L) 的巨无霸膨胀 + `profile_bundle.py` (657L) + `ui_taste.py` (823L) 里的冗余元数据仪式** | 最讽刺的“灯下黑”：反上帝函数的项目，自己养出了 5,335 行、105 个函数的单文件巨无霸。同时，每个风格卡强制要求 AI 手写 6 个文件（含两张 400×400 抽象海报 SVG 并留出 25% 空白角落），制作成本过高。**但注意区分**：面向人类的视觉预览图和 **`artboard` / Canvas 空间批注（带坐标进提示词）** 不是自我感动，而是 UI 领域极高价值的精准交互通道，**必须保留并做轻**。 | **精准瘦身而非一刀切**：拆分并砍掉 `maus_mcp_server.py` 里的重型习惯管理、便携档案导出、复杂套餐配置；**保留并强化 Canvas / `artboard` 空间批注与视觉对比**；风格卡片的视觉封面改为优先由真实渲染截图自动生成（或可选轻量封面），不再强迫 AI 每次手画两张 400×400 抽象 SVG。 |
| **`tools/spokesperson.py` (1010L) 里的 4 档习惯记忆状态机（`unset/off/ask/silent_promote/silent_wait`）** | 90% 的代码都在管个人习惯观测/3 次自动晋升/外部记忆桥接，用户几乎不会去后台审核候选队列，且塞入过多习惯会稀释注意力。而其中真正有价值的只有短短二十几行的 `reframe`（意图转译）。 | **反过来砍**：彻底砍掉 1,010 行的习惯记忆库，只保留并升级轻量的 **`Reframe（用户的术语代言人）`**——把大白话精准映射为最小专业词汇，激活模型专家潜空间（同时约束：禁止堆砌大词诱发过度设计，禁止顺从错误前提）。 |
| **管提示词的硬字数/行数门禁（`prompt-check.py` 224L + `prompt-budget`）** | 提示词质量远高于提示词长度；硬卡 30/60 行逼出了“压缩天书”，反而成了系统脆弱和过度服从的根源。 | **转型**：废除面向用户的字数/行数硬上限，把 `prompt-check` 转型为按需触发的**提示词审计角色**（只查自相矛盾、不可达分支、脱节死规则、无效负向禁令）。 |
| **冷门外设与元造轮子（`maus_debug.py` 305L、`plugin-forge.md`、`lang-forge.md`）** | `lang-forge.md` 要求 AI 现场给冷门语言写 `.maus/lang-rules.sh` 并在 `/tmp` 跑 3 负 1 正自测，极少触发且极其脆弱。 | **全部删除**。（注：`ambition-boost` 经复核 Lauren Tan / Addy Osmani 实证**不砍**，改为“按需极端算子”重构，见下文。） |
| **繁琐的“AI 内部标签翻译礼仪”与三档汇报词典（`plain/balanced/technical` + 禁露 `BLOCK/NEEDS_DECISION`）** | 消耗了大量提示词条件句，实际上只要一句“用大白话讲人话，先说对用户的影响，别贴原始日志”就够了，不需要维护一套 `prefs.json` 三档状态机。 | **简化为一条自然语言原则**，删除 `prefs.json` 里的多档位切换流程。 |

---

### 第三刀：有害设计（Actively Harmful — 正在拉低产出上限或制造反效果）

1. **把 689 行提示词极限压缩成“伪代码天书”**
   - 证据：[SKILL.md](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/skills/make-a-useful-slop/SKILL.md) 第 7 行、25 行，[product-critique.md](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/skills/make-a-useful-slop/procedures/product-critique.md) 第 6 行。
   - **危害**：为了满足自定的行数上限，把大量嵌套逻辑和括号例外塞进单句。前沿模型会产生“过度服从”去死抠条款；DeepSeek-V4.1 等开源模型则直接解析漏项、静默失效。
   - **解法**：与其把 25 个流程压成 689 行天书，不如**把流程砍到只剩 3 个核心场景，用极其清晰、无歧义的平实短句写出来**。

2. **“先审问、再写码”的硬编码前置拦截**
   - 证据：`product-critique.md` 要求 `Wait for user confirmation before writing source code`；`frontend.md` 要求 `zero app UI code before direction confirmation`。
   - **危害**：当用户方向已经明确或正处探索期时，硬弹问卷只会导致用户一路机械点 `(Recommended)`，既没有新思考，又堵死了 GPT-6.3 Astra 的“原型即 Spec”红利。
   - **解法**：**改为“歧义驱动（Ambiguity-Gated）”动态触发**——方向清晰或探索原型时默认不问直接干；仅在存在**实质性歧义**（两种理解会做出完全不同的产品）或**高成本不可逆分叉**（数据结构/鉴权/资金/隐私）时，才停下来问 1–2 个关键问题。

3. **`handoff_core.py` (1286L) 的 `Stop` 钩子强弹（Force-Bounce）**
   - **危害**：在探索性开发、临时调试、快速试错时，强行拦住模型不让结束，逼着它提交代码并启动独立审稿，带来极强的窒息感和无谓的 Token/时间消耗。
   - **解法**：`Stop` 钩子从“默认强弹”降级为**“仅在显式交付/提交 PR 前触发”**，日常探索零打扰。

4. **`structure_check.py` (854L) 依赖 AI 手写维护 `02-arch.md` 表格**
   - **危害**：代码一动表格就漂移，逼着模型反复停下来问“改表格还是改代码”，制造大量无意义的文档同步税。
   - **解法**：放弃手写表格映射，**直接从真实目录结构 + AST import 图自动推断循环依赖和跨层腐烂**（零配置）。

5. **`frontend-craft.md` 里默认全开的细碎“审美禁令”**
   - 证据：禁止特定示例数字（`1,000`、`+10%`）、禁止 50/50 首屏、限定 `<=3` 条垂直对齐轴线、规定具体 `cubic-bezier(0.22, 1, 0.36, 1)` 等。
   - **危害**：AI 前端难看的根源不是“丑”，而是**千篇一律的模板复用审美疲劳 + 敷衍的讲述式设计**。这些禁令原本是为了兜底审美差的模型；对 GPT-6.3 Astra 这类强多模态模型默认硬套，反而会把前端锁死在单一的“MAUS 味”盒子里。
   - **解法**：**拆分两层**——默认只保留“物理可测底线（`ui_runtime_check.py`）+ 3 条反敷衍原则（反对讲述式 UI、反对假数据/死按钮、必须有真视觉锚点）”；把几十条细碎审美禁令独立打包为**可选项（`anti-slop-taste`）**，只在弱审美模型或用户主动要求去 AI 味时开启。

---

### 第四刀：值得调研斟酌（Gray Zone — 必须用 A/B 实验定生死，不能拍脑袋）

1. **跨模型家族单轮独立审稿（Cross-Family Single-Pass Review）**
   - *待验证假设*：同模型家族（如 Astra 审 Astra）可能存在盲区趋同，收益跑不赢 Token 成本；但**跨家族单轮盲审**（例如 GPT-6.3 Astra 写代码，Claude Fable 5 或 Gemini 4 只读 diff + 真实运行日志做一次高危审查），在复杂功能/安全模块上是否能稳定抓出单模型自查漏掉的真 Bug？
   - *建议*：绝不默认全开，先做成**仅高风险/发版前触发的实验开关**，用 20 个真实 PR 做 A/B 召回率与成本对比。

2. **`worktree_arena.py` (387L) 多方案隔离赛马**
   - *待验证假设*：相比让 3 个 Agent 聊天协作（已证伪），让同一个强模型在 2 个隔离 git worktree 里各自独立实现一种方案，然后用**客观确定性指标（测试通过率、性能基准、代码行数/复杂度）**自动淘汰败者、合并胜者，没有“沟通协调税”，可能是 2027 年少数能稳定超越单次 One-Shot 的范式。
   - *建议*：保留工具，剥离 `ambition-boost.md` 的玄学包装，专门做架构重构/性能攻坚场景的实测。

3. **本地仓库封存机制（`manifest.sha256` + `reseal.sh` + `lib.sh` 1450L 的大部分）**
   - *待验证假设*：README 自己都诚实承认“本地门禁防失误、不防蓄意绕过，真防篡改靠 CI + CODEOWNERS”。既然如此，本地维护一套复杂的 SHA256 封存/重封存仪式到底还有多少真实价值？是否只需保留 `PreToolUse` 拦截改配置 + 轻量的 `commit-gate`，把防篡改彻底交给 GitHub CI？

4. **`ui_runtime_check.py` (909L) 的规则边界**
   - 保留其零依赖 CDP 截图和**物理硬伤检查**（横向溢出、死图、控制台报错、`opacity: 0` 卡死、字体 `<16px`），但需要实测它在 Canvas/WebGL/重交互单页应用上的误报率，把主观项全部剔除。

---

### 第五刀：核心壁垒——要做得更好（Keep & Double Down）

底座模型越强、开源模型越普及，下面这 4 块资产反而**越值钱**：

1. **零 Token 确定性物理门禁（Deterministic Sensors）**
   - 保留并打磨：[commit_guard.py](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/scripts/lib/commit_guard.py)、[policy.py](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/scripts/lib/policy.py) 的核心硬红线（禁读 `.env` 明文、禁 `--no-verify`、禁静默改 hooksPath）、[comment-guard.py](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/src/guardrails/comment-guard.py)（禁敷衍注释/内联压 lint/吞异常）、`gitleaks` 密钥扫描。
   - 这些逻辑**完全不依赖模型智商或自觉性**，对 GPT-6.3 Astra 是安全带，对 DeepSeek-V4.1 Flash 是防作弊的紧箍咒。

2. **精简到极致的“反人类幻觉”三板斧**
   - 砍掉所有前置文书，只把 [product-critique.md](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/skills/make-a-useful-slop/procedures/product-critique.md) 最值钱的 3 个动作做成极轻量的核心习惯：
     1. **盘中防手痒**：主干没跑通前突然冒出的新点子，一句提醒丢进 `deferred.md`；
     2. **第一版先测真用再扩张**：跑通后先检查“出错能撤销吗、空状态能用吗、删改正常吗”，再做功能 #2；
     3. **同错改两次就固化成硬测试/lint**：绝不靠在提示词里加一句“下次注意”糊弄。

3. **客观证据打包器（[review_pack.py](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/skills/make-a-useful-slop/tools/review_pack.py) 227L）**
   - 它是全仓最克制、ROI 最高的脚本之一。进一步强化它，让它成为“人类不再逐行读代码时代”的**标准交付体检单**。

4. **UI 专属双支柱：真实浏览器底线（[ui_runtime_check.py](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/skills/make-a-useful-slop/tools/ui_runtime_check.py)）+ 视觉画板空间批注（`artboard` / Studio Canvas）**
   - UI 与代码是两个世界：一万字描述不如一张真实渲染图，聊天框里说“把那个按钮挪一下”远不如**在画板上直接圈选批注、把精确坐标带进提示词**。这是防止 MAUS 前端退化回“通用文字聊 UI”的核心护城河，必须保留并聚焦打磨。

5. **极简“术语代言人”（Reframe）与“极端搜索算子”（Ambition Spells）**
   - **Reframe**：把用户直觉大白话精准转成最小专业术语激活专家潜空间（防过度工程化、保留前提质疑权）。
   - **Ambition Spells**：吸取 Lauren Tan / Addy Osmani 的实证，把原来写虚了的 `ambition-boost.md` 重构为可按需点射的具体极端算子（如“不破功能删一半代码”、“找出所有隐含不变量并给反例”、“压测到极限 + 真实 profile”），并强绑定硬验证兜底。

---

### 第六刀：2027 时代还缺什么？（新枝架构蓝图）

如果按上面把臃肿的 60% 枝叶剪掉，MAUS 应该长出 **4 根真正面向 2027 年的新枝**：

#### 新枝 1：零配置“反 SlopCodeBench”长程代码腐烂雷达（`maus-erosion`）
- **痛点**：SlopCodeBench 已经证明，多轮迭代后的结构腐烂（上帝函数、圈复杂度飙升、重复代码堆积、死代码、空壳 mock 测试）是连 GPT-6.3 Astra 都解决不了、提示词也拦不住的绝症。
- **形态**：一个纯 Python/AST 的零配置 CLI（**不需要手写任何 `02-arch.md` 表格**），对比 `base..HEAD` 直接输出客观硬指标：
  - 新增/恶化的超长函数（如 >120 行）与圈复杂度跳变；
  - 新增的循环 import（直接扫源码 import 图）；
  - 新增的重复代码块与死导出；
  - **测试造假/弱化检测（Test-Tampering Detector）**：专门抓 DeepSeek-V4.1 等模型常见的“删原有测试、把断言改成 `assert True`、建临时测试文件跑完又删掉、跳过集成测试”。

#### 新枝 2：“先许愿、后转正”的双速工作流（`Wish Mode` → `maus graduate`）
- **痛点**：现在用户要么“裸奔许愿”，要么“被 MAUS 绑手绑脚”。
- **形态**：
  - **阶段 A（Wish / Explore）**：完全不拦路、不写规格书、不弹问卷、不强弹 `Stop` 钩子，只保留最底层的 `.env` 密钥保护。让 GPT-6.3 Astra 开着 Persistent Mode 痛快把原型做出来。
  - **阶段 B（Graduate / 转正）**：当用户说“这版不错，我要认真做下去”，一键触发 `maus graduate`：
    1. 扫描并清理原型期的死代码、假入口、硬编码占位符；
    2. 自动补齐核心主路径的真实回归测试；
    3. 挂载极简 Git 门禁（`commit-gate` + `comment-guard` + `maus-erosion` + `gitleaks`）；
    4. 输出一份 1 页纸的“原型体检报告 + 最多 3 个产品/架构拍板题”。

#### 新枝 3：面向开源/性价比模型的“代码级硬状态机 Runner”（专治 DeepSeek-V4.1 等）
- **痛点**：DeepSeek-V4.1 Flash 便宜好用，但靠 Markdown 提示词根本管不住它的指令漂移、偷懒自测和跳过审稿。
- **形态**：把关键质量闭环从“求模型遵守的 Markdown”变成**外围强制执行的确定性 Runner**：
  - 模型宣称完成时，外围代码强制执行真实测试命令 + `maus-erosion` + `test-tampering` 检查；
  - 只要退出码非 0，直接截断“完成”状态，把精简后的 `stderr` 喂回模型继续修，最多 3 轮；
  - 彻底绕开开源模型的指令漂移问题，让“便宜开源模型 + MAUS 硬闭环”真正成为高性价比生产方案。

#### 新枝 4：聚焦双核心的轻量 Studio（砍掉后台杂项，死守两大杀手锏）
- 砍掉重型习惯管理后台、便携档案导出、复杂套餐配置页，把 5,335 行的 `maus_mcp_server.py` 彻底拆薄；
- Studio 只做两件真正无可替代的事：
  1. **UI 视觉画板与空间批注（Canvas / Artboard）**：让用户直观对比渲染稿、一眼看懂视觉封面，并在画板上直接圈点批注，把**精确坐标 + 目标区域**喂回提示词；
  2. **人类交付验收台（Delivery Proof Board）**：展示本次改动影响了哪几个用户动作、前后真实截图/运行输出、硬指标变化（复杂度/测试覆盖/新增依赖/权限边界），以及最多 3 个带推荐项的产品选择题。

---

## 3. 极简剪枝清单（按优先级排序，可分两阶段落地）

### 第一阶段：先做减法（目标：删掉 ~50% 以上的维护面与流程摩擦）
1. **立刻删掉有害的默认多 Agent / 路由微操**：
   - 移除 `adapters/gemini.md`、`adapters/gemini-official.md` 中的默认 `/swarm` 要求；
   - 移除 `procedures/model-routing.md`、`tools/harness_probe.py`、`procedures/team.md` 中的廉价小模型外包规则。
2. **砍掉二阶复杂度与自我感动模块**：
   - 废除面向用户的 `prompt-budget` 字数硬上限，将 `prompt-check` 转型为按需触发的**提示词审计角色**；
   - 删除 `procedures/lang-forge.md`、`procedures/plugin-forge.md`、`procedures/peo-walkthrough.md`、`tools/maus_debug.py`、`tools/ui_audit_board.py`、`tools/profile_bundle.py`；
   - 砍掉 `tools/spokesperson.py`（1010L）的 4 档习惯记忆库，反过来提炼为极轻量的 **`Reframe` 术语代言人**；
   - 把 `ambition-boost.md` 从全局鸡血档位重构为**按需点射的极端算子**；
   - 拆解并大幅瘦身 `src/studio/maus_mcp_server.py`（5335L），**保留并聚焦 Canvas / Artboard 空间批注与交付验收台**，前端审美禁令拆分出独立可选包。
3. **重写入口与核心流程（即刻解包天书）**：
   - 废除 4 套餐 × 8 模块的复杂排列组合，收敛为 **2 个直观模式**：`Explore（许愿探索：零打扰，只保密钥）` 与 `Ship（严肃交付：硬门禁 + 腐烂检测 + 交付验收）`；
   - 将前置审问改为**歧义驱动（Ambiguity-Gated）**，方向明确时零问卷直接干；
   - 将剩余技能文档**彻底解包**为人类和开源模型都能一眼看懂的平实短句，不再凑行数写压缩天书。

### 第二阶段：长出新枝（并用真实 A/B 评测验证）
1. 实现零配置 **`maus-erosion`**（复杂度/上帝函数/循环依赖/测试造假检测），取代依赖手写表格的 `structure_check.py`。
2. 实现 **`maus graduate`**（原型转正流水线），打通 GPT-6.3 Astra“先许愿、后收敛”的真实高频场景。
3. 实现面向开源模型的 **外部硬验证闭环**，并在 **GPT-6.3 Astra** 与 **DeepSeek-V4.1 Flash** 上分别跑通 10–20 轮连续迭代的 **A/B 基准对比**（裸模型 vs 精简版 MAUS），用真实数据淘汰一切没有显著正收益的残余规则。
