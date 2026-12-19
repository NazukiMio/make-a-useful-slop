<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MAUS「跟着模型一起长」审视报告（2026-12-18）

> 范围：`refactor/v1.0-slim-harness` 分支现状（Batch 1–6 之后），对照 `docs/research/_external/101-percent-of-astra-6.3/`。
> 只记录与建议，未改任何代码。

## 0. 一句话结论

v1.0 剪掉的是「外围功能」，但 MAUS 的**内核还在替模型做判断**：用正则猜模型是不是说了“完成”、用正则猜用户是不是说了“允许”、用写死的语言规则猜怎么跑测试、用后台计数猜用户习惯。这些正是模型越强越多余、甚至越碍事的部分。
要真正跟着模型长，MAUS 的定位应该从「教模型怎么干活的流程框架」换成「**模型自己给不了的东西**的供应方」：确定性的真相、动作边界、跨会话记忆、人类信号，外加一套能让脚手架**自己到期退场**的机制。

> **v4 修订（同日，按本机实际记录）**：自动学习数周只产出 5 条生效记录，0 条与口味相关，1 条已过期且与计划冲突；改为停掉自动学习、只保留显式通道（§5.6）。
>
> **v2 修订（已被 v4 取代）**：个性化学习与意图转译不砍，改为合并成「个人语义层」（§5.6）。原因：基模对所有人都一样，个人偏好与个人口语是它永远拿不到的数据，属于 A 类；要改的是现有管线里的 C 类做法（正则猜用户话、热路径副任务、全量注入、命令句、静默转正）。

## 1. 判断标准：三类机制

| 类别 | 定义 | 模型变强后 | 处理 |
| :--- | :--- | :--- | :--- |
| **A. 外部供给** | 提供模型自己拿不到的东西：退出码等确定性真相、受保护路径等动作边界、跨会话记忆、人的品味与拍板 | 价值不变或上升 | 留下并加强 |
| **B. 补短板脚手架** | 弥补某代模型的毛病：提前收工、漏跑测试、写注释旁白、审美俗套 | 价值逐代下降，最终变成负担 | 每条都要挂上「为什么存在 + 一个能测出它有没有用的用例」，测不出收益就删 |
| **C. 替模型判断** | 用正则或固定阈值去猜模型或用户的意图，再强制改变流程 | 误判率不降反升（模型表达越自由，正则越跟不上） | 砍，或改成确定性信号 |

下面所有砍/改/加都按这张表来定。

## 2. 现状核查：计划与代码不一致（先记录）

1. **习惯学习与计划描述不一致**（v2：方向改为优化而非删除，见 §5.6；此条仅作为计划与代码不一致的记录）。计划 Batch 3 写的是“砍掉 4 档学习模式、3 次自动晋升与外部记忆桥接”，但：
   - `skills/make-a-useful-slop/tools/spokesperson.py` 仍有 1,009 行，`observe_candidate` / `promote_to_global` / `silent_promote` 都在；
   - `scripts/lib/handoff_core.py:1185` `detect_human_edits`、`:1239` `learning_turn_cue` 仍挂在 Claude 的 UserPromptSubmit 钩子上（`scripts/claude-plugin/hooks/maus_hook.py:193`）；
   - `scripts/skill_eval.py` 头注释仍是 “nightly habit-candidate proposer”；
   - Studio 仍暴露 `record_engineering_habit` / `set_learning_mode` / `app_promote_project_habit` 等 6 个习惯相关工具。
   - 本次会话启动时实际收到的注入里还有“学习模式=静默+升级，同类满 3 次自动转正”。
2. **本机装的运行时是旧版。** `~/.local/share/maus/runtime/VERSION` 是 `0.8.0-beta`，里面还有仓库已删掉的 `record_maus_debug`。也就是说你日常用的 MAUS 不是你在改的这版，v1.0 的体感收益你自己还没吃到，任何“用起来感觉”的判断都会失真。
3. **`structure_check.py`（853 行）还在。** 计划 Batch 5 写“降级/取代”，实际文件、测试 `tests/guardrail-selftest/structure-check.py`、Studio 工具 `app_run_structure` 都还在。
4. **杂项**：`skills/make-a-useful-slop/resources 2/`、`resources 3/` 两个空目录（未入 git，疑似 Finder 复制残留）；`benchmarks/v5-evidence/` 335 个文件、5.8 MB，全是旧 `.guardrails` 布局的 v0.5 证据，已不代表现在的 MAUS。

## 3. 砍（C 类优先，按收益排序）

### 3.1 Stop 钩子的「读心」逻辑（C 类，最该砍）
- 位置：`scripts/lib/handoff_core.py:14` `WAITING_STATE`、`:27` `DELIVERY`、`:304` `EXPLORE_TURN`、`:328` `FEATURE_LINES = 150`、`:330` `REVIEW_BOUNCE` 及 `reviewer_seen()`。
- 问题：用中英文正则判断模型最后一段话是不是“交付声明”，再决定要不要弹回；用正则判断用户这句是不是“探索”；用“子代理调用参数里有没有 `maus-reviewer` / `slop-audit` 字样”判断审过没有。模型换个说法、换个语言、换个审稿工具（Codex 的 `/review`、Claude 的 code-review 技能）就误判。
- 改成：只看确定性状态。**本轮改了代码 && `artifacts/verify-report.json` 不对应当前 HEAD** → 提示（不强弹）。审稿证据改成文件（审稿结果写进 verify-report 或 `artifacts/review.json`），谁审的、用什么工具审的都行，只要有文件、对得上 HEAD。

### 3.2 用正则解析用户授权（C 类）
- 位置：`scripts/lib/policy.py:21` `GRANT_PATTERNS`（“允许…改…门禁”“允许读 deferred”“allow … reseal” 等十几条正则 + 否定词 + 撤销词 + 24 小时 TTL）。
- 问题：这是在自己造一套权限系统，而且是靠猜自然语言。各家 harness 已经有原生的“问人”通道：Claude Code 的 PreToolUse 可以返回 `permissionDecision: "ask"`，直接弹系统确认框；Codex 有 approval 策略。
- 改成：受保护路径的 PreToolUse 直接返回“问人”（支持的 harness）或“拒绝 + 告诉模型请人跑 `maus-gate grant <kind>`”（不支持的 harness）。授权来自人的点击或人敲的命令，不来自对一句话的正则匹配。符合你的隐私偏好：确定性代码把关，不靠模型自律，也不靠正则猜。

### 3.3 习惯学习管线里的 C 类做法（v2：只砍做法，功能保留并升级，见 §5.6）
- 砍：`handoff_core.py:1066` `detect_learning_signal` 及 `LEARNING_*` 正则（猜用户哪句话是“长期偏好”）；`:737` 每轮注入的“静默留意习惯并调用工具”指令；`silent_promote` 的静默自动转正。
- 留：`detect_human_edits`（用户手改了 AI 刚写的文件，确定性高质量信号）、`skill_eval.py` 的 `nightly_propose`（异步提炼、从不自动启用，方向正确）、风格卡、外接记忆桥。
- 原 v1 说“各家都有原生记忆所以多余”是错的：原生记忆各家一套、互不相通，MAUS 的偏好跟人走、跨 Claude / Codex / Antigravity，这正是它的差异点。

### 3.4 写死的语言测试探测（B 类，已经在拖后腿）
- 位置：`src/guardrails/lib.sh:676–1447`（`py_unittest_probe`、`js_pm`、`ts_project_checks`、`swallow_hits`、`suppression_hits`、linter 例外校验……约 770 行，`resources/` 下还有一份同步副本）。
- 问题：只认 py/js/ts/sh/go 的几种常见布局，碰到 Rust、Swift、monorepo、Bazel 就要么误报要么放空。而“这个仓库怎么跑测试”恰恰是当代模型读一遍仓库就能答对的问题。
- 改成：见 §5.2「模型写检查，门禁只执行」。

### 3.5 风格类静态扫描（B 类）
- `src/guardrails/comment-guard.py`（347 行，正则抓“修复了/按要求/as requested”式注释旁白）
- `src/guardrails/ui-check.py`（516 行，抓裸 hex 色值等）
- Astra 6.3 指南原话就是建议逐组删掉“格式、代码风格、前端设计”类指令，把格式和 lint 留给 CI。建议：两者都改成默认关闭的可选项，或直接删；保留 `ui_runtime_check.py`（真实浏览器的物理检查，A 类）。

### 3.6 提示词里与新模型冲突的条款（B 类）
- `procedures/product-critique.md:35` 检查点 1「第一个可用版本后、做第二个功能前先停下打磨」——这正是 OpenAI 博客点名的反模式：“要求第一次实现后停下来审，会把模型拉向更早的收工点”。改成交付报告里附 1–3 条体验改进建议，不停工。
- `SKILL.md:14`「会话开始先读 `.maus/profile`、`decisions.md`、`prefs.json`」——Astra 列为旧模型唠叨（每次开工先读一堆文档）。改成由 SessionStart 钩子把**一行**状态摘要注入，模型需要时再读。
- `BLOCK / NEEDS_DECISION / PASS / [KEEP] / [CUT_CANDIDATE]` 这套内部标签，以及与之配套的“对人要翻译这些标签”的多条规则：标签是 MAUS 自己发明的，去掉标签，翻译规则也一起没了。审稿输出直接要求「问题 + 复现命令 + 期望 vs 实际」。
- `prefs.json` 的旋钮：`report` 三档、`ask` 两档、`ambition` 三档、`reframe` 的 when/depth/show、`branch_policy`、`auto_commit_non_main`——每轮被拼成一大段中文注入（`handoff_core.py:150–200`）。模型能从对话里自己读出用户语气。建议只留：语言、分支习惯（这是确定性行为，钩子能执行）。`report` / `ask` / `ambition` 的选择本身是个人偏好，并入 §5.6 的偏好表按需注入，不再每轮整段拼接；`reframe` 的 when/depth/show 三个旋钮随 §5.6 重做。

### 3.7 其他可直接删
- ~~`tools/structure_check.py` + 对应测试 + `app_run_structure` + `02-arch.md` 的模块路径表~~（2026-12-19 更正：保留。它是 Studio「MIT 独立公理」评分与城市视图的数据来源，给用户看、服务可维护性，属于 A 类人类信号，`maus_erosion.py` 不能取代。§2.3 同理作废。）
- `benchmarks/v5-evidence/` 移出仓库（打成 release 附件或进 `docs/archive/`）。
- 两个空的 `resources 2/3` 目录。
- 前端 5 个 procedure（共 155 行）+ `ui_taste.py`(822) + `ui_brief.py`(612) + `ui_ref_measure.py`(379)：和你另外装的 oil-ui-pro / award-ui-design 等前端技能大面积重叠。MAUS 只需保留「真实浏览器物理检查 + Artboard 落针批注 + 风格卡数据」三件。

## 4. 改（A 类，留下但换形态）

### 4.1 封存（seal）机制：从「防模型改门禁」转成「冻结验证器」
- 现状：`gate2.sha`、`manifest.sha256`、`reseal.sh`、`lib.sh` 里的 manifest 校验，主要防模型绕过门禁。
- 这个担忧是真实的（Astra 6.3 系统卡：需要授权时更可能不问就做），但更有价值的用法是 Karpathy autoresearch 的那条：**评估器必须是 agent 改不了的**。长时间无人值守运行（Codex Persistent mode / `/goal`、Claude 的 `/loop`、你的 metric-loop）里，最大的风险就是模型改测试让数字变好看。
- 改成：`maus-gate freeze <verifier-paths>` 在长跑开始前封存验证器与测试文件，跑完由人解封。现有 manifest 代码大部分可复用，`maus_erosion.py` 的测试造假检测正好接在这里。

### 4.2 Profile/模块系统：从「订阅」改成「按风险触发」
- 现状：`light/medium/heavy/custom` × `critique/review/security:light|full/delivery/structure/ui/prompt` + `manual=` 列表，`lib.sh` 里 `parse_profile` 一百多行。
- 改成：只有 Explore / Ship 两档，Ship 下用一份**声明式策略**（例如 `.maus/policy.toml`）：`protected`（问人才能动的路径）、`high_risk`（改到就要求安全检查证据的路径）、`verify`（见 §5.2）。“Strict”不再是一档，而是 `high_risk` 列表非空。

### 4.3 独立审稿：从「强制派 maus-reviewer」改成「要审稿证据」
- 保留 `slop-audit.md` 的 5 项可用性检查作为评审标准（这是产品品味，A 类偏向）。
- 不再规定谁来审、怎么派；只规定交付证据里要有一份对得上 HEAD 的审稿结果。各 harness 用原生审稿能力即可，`adapters/` 里写各家怎么调。

### 4.4 `prompt-check`：改造成 MAUS 自己的「换模型调优」
- 直接采用 `astra-tune-instructions` 的方法：分组删（格式 / 代码风格 / 前端设计 / 旧唠叨），每删一组跑同样 3–5 个真实任务对比，变差就放回。
- 先拿 MAUS 自己的 `SKILL.md` + procedures 吃一遍（dogfood），`scripts/skill_eval.py` 已有二元用例框架可以接。

## 5. 加（让 MAUS 能跟着模型长的部分）

### 5.1 脚手架到期机制（最核心的新东西）
- 每条 B 类规则/钩子/procedure 都登记三项：**补的是哪个毛病**、**一个能测出它的用例**、**最后一次证明有用的模型与日期**。登记表可以就是一个 `docs/spec/scaffolds.md` 或 JSON。
- 新命令 `maus model-upgrade`（换模型那天跑一次）：
  1. 重测 `docs/spec/impossible.md` 里 `open` 的任务（这个档案你已经有了，方向完全对，只是还没被用起来）；
  2. 对每组脚手架做消融：开/关各跑一遍对应用例，没有差异的列成“建议退场”清单给人拍板；
  3. 把结果写回登记表。
- 效果：模型越强，MAUS 越薄，而且是**有证据地**变薄，不靠维护者凭感觉剪枝。这也是你 profile 里「通用机制、不靠逐个分析」那条习惯的直接落地。

### 5.2 「模型写检查，门禁只执行」
- 把 Astra task-brief 的 **Done when + Proof command** 从提示词变成数据：非小改动开工前，模型把目标、Done when、proof 命令写进 `artifacts/brief.json`（或 `.maus/policy.toml` 的 `verify` 段作为仓库默认）。
- `maus-gate verify` 不再自己猜语言，只做三件事：跑声明的命令、记退出码和 HEAD、跑语言无关的通用检查（gitleaks 密钥、`maus_erosion` 测试造假、受保护路径）。
- 模型越强，写出的检查越好；门禁本身一行都不用改。这一条可以替掉 §3.4 的约 770 行。

### 5.3 长跑契约（对接 Persistent mode / `/goal` / `/loop`）
- 一份 goal 契约：目标、能失败的验证器（jxnl ultragoal 的要点）、时间预算、范围、冻结的验证器路径（§4.1）。
- `tools/hard_verify_runner.py` 正好升级成这个契约的外部裁判：每轮跑验证器、记结果、回喂报错。
- Stop 钩子在长跑模式下只记录、不弹回，避免和原生长跑机制打架。

### 5.4 Studio 收敛到「人类信号通道」
- 模型最拿不到的就是人的判断。Studio 只做三件事：
  1. **交付验收台**：模型声称做了什么 → 证据（截图、verify-report、没覆盖的范围）→ 人点通过/打回；
  2. **Artboard 落针批注**带坐标发回对话；
  3. **风格卡**（人的品味数据）。
- 其余页面（习惯后台、结构检查、提示词审计、便携档案细节管理）收进设置或删除。

### 5.5 跨 harness 的技能命名
- Codex 0.176 起默认只给模型看技能**名字和位置**，不给描述。`make-a-useful-slop` 这个名字在 Codex 里模型看不出是干什么的，只能靠用户点名。
- 建议在 Codex 适配层把可点名的入口按动作命名（例如 `maus-brief`、`maus-verify`、`maus-retro`、`maus-model-upgrade`），主技能保持一个。

### 5.6 个性化：先看实际数据（v4，取代下方 v2/v3 设计）

**本机实际记录（2026-12-18 读取，学习模式 `silent_promote` 已开启数周，登记 4 个项目）**：共 5 条生效 + 1 条候选。

| # | 来源 | 内容（概括） | 实际性质 | 应有的归宿 |
| :--- | :--- | :--- | :--- | :--- |
| 1 | 全局 · `auto_promoted` | 审计发现问题先记录、等用户拍板再修 | 个人工作原则（真偏好） | 全局 CLAUDE.md / AGENTS.md 一行 |
| 2 | 全局 · `promoted_from_project` | 产品行为做成通用数据驱动机制，不逐案打补丁 | 个人工程理念（真偏好，但模型本来也大体这么做） | 同上 |
| 3 | MAUS 项目 | Studio 便携档案导出入口放总览页独立弹层 | **一次性产品需求**，且已与 v1.0 计划（砍便携档案导出）**矛盾**，仍在每次会话注入 | 删除 |
| 4 | MAUS 项目 | 隐私防护放在确定性代码里，不靠模型自己剔除 | 项目架构规则 | 本仓 AGENTS.md / `decisions.md` |
| 5 | ValiseMemo 项目 | 先满功率测核心能力，再在单一咽喉点加护栏 | 项目架构决策 | ValiseMemo 的 `decisions.md` |
| 候选 | 全局 | 变异测试只在副本里跑 | 一次性踩坑经验 | 项目 wiki 的 gotchas |

**结论**
- 和“口味”有关的：**0 条**。
- 一半是放错地方的项目决策，仓库文档本来就有它们的位置，而且仓库文件天然跨 harness。
- 1 条已过期并与现行计划冲突，却仍被每次会话注入。
- 真正属于“个人”的只有 2 条，一行文字就能写进全局指令文件，用不着一套学习管线。
- 反观**真正起作用**的个性化，全部来自用户的**显式动作**：`lang=zh`（每次回复都在用）、`save_style_pack` 存下的风格卡 `maus-studio-style`（具体的颜色、圆角、截图）、用户亲口说的原则。

**为什么自动学习学不到口味**（结构性原因，换个算法也解决不了）
1. **信号错了**：抓的是“以后都…/记住…”这类显式句式和纠错，这类话天然是抽象原则；口味体现在对产出的接受、打回和手改里，很少被说成一句规则。
2. **形式错了**：口味是**例子**，不是**规则**。风格卡管用，是因为它是具体样本；一句“界面要简洁”什么也约束不了。
3. **地方错了**：项目级的东西进了个人偏好库，和仓库文档重复，还会过期。
4. **增量为零**：通用好习惯模型本来就会，写成规则只是多占上下文。

**建议（v4）**
- **停掉自动学习**：删 `detect_learning_signal`、学习模式注入、`observe_candidate` / 自动转正 / 候选池、Studio 的习惯候选与晋升页面、`nightly_propose`。理由不再是“理论上多余”，而是**数周实测产出 ≈ 0、还有 1 条有害**。
- **保留显式通道**（已证明有用、成本极低）：
  - 语言和汇报口味（`prefs.json` 两三个字段）；
  - 风格卡（具体样本式口味，A 类）；
  - 用户说“记住”时，**路由而不是存储**：个人原则写进全局 CLAUDE.md / AGENTS.md（或接了 ValiseMemo 就写进去），项目规则写进本仓 `AGENTS.md` / `decisions.md`，踩坑写进 wiki。MAUS 不再维护自己的偏好库。
- **意图转译**：只保留方案 B，即 SKILL.md 里一行“非小任务开头用精准术语写一行目标”，不存储、不学习。方案 C（个人术语表）目前只是假设，**先用零基建实验验证再说**：挑 10 条你过去的真实口语需求，分别直接发、加上手写术语后发，对比结果；看不出差异就不建。
- **个性化下次再加的门槛**：必须是“例子式”而非“规则式”，且先在一个真实项目上用手工方式做出可见差异（例如验收台打回时存下的“改前/改后”对照），证明有效再写代码。
- **迁移现有 6 条**（按记录先修的习惯，待你拍板后执行）：#3 删除；#4 进本仓 `AGENTS.md`；#5 进 ValiseMemo 的 `decisions.md`；候选进 wiki gotchas；#1、#2 进你的全局指令文件。

> 下方 v2/v3 设计（个人语义层、两端架构）**搁置留档**：在上面的门槛被满足之前不施工。v3 的六条约束仍可作为将来接 ValiseMemo 时的边界参考。

#### （搁置）5.6-v2/v3 个人语义层：学习 + 意图转译合并

**定位**：两张表、一条管线。
- **偏好表**（怎么做）：工程习惯、汇报口味、审美（风格卡）。
- **术语表**（指什么）：这个用户的口语 → 精准术语，例如「别重复扣钱」→ 幂等键（idempotency key）。

基模对所有用户一样，这两张表是它永远拿不到的；模型越强，通用的术语映射越不需要，但**个人口语映射和个人偏好一直需要**。

**为什么意图转译要放在输入端，且由谁来译**

现象认同：同一意图用口语和用术语表达，模型被激活的模式不同；模型也会镜像用户的语域。问题在“谁来译”：

| 方案 | 做法 | 判断 |
| :--- | :--- | :--- |
| A. 钩子里用小模型改写用户原话 | 发给主模型前先翻译 | 不采用：弱模型给强模型翻译会丢信息、加延迟；且 Claude Code 的 UserPromptSubmit 只能追加上下文、不能改原话 |
| B. 主模型开头先写一行转译 | 把任务简报的 Goal 用精准术语写出来，写出的 token 会影响后续生成 | 采用，零额外成本；负责**通用**领域术语。局限：模型对口语的理解本身已被口语激活，它“不知道自己没想到” |
| C. 个人术语表 + 确定性匹配注入 | UserPromptSubmit 钩子用关键词/同义词匹配用户这句话，命中的条目作为附加上下文注入：「用户说的 X = Y（过去 N 次都指这个）」 | 采用，作为主力；负责**个人**口语。零延迟、确定性、越用越准 |

原话永远保留，转译只做补充，不替换。现在的“回复末尾教用户术语”（输出端）改为可选、默认关；`show=confirm`（先停下等确认）只在真有歧义时用，与歧义驱动原则一致。

**v3 收窄：MAUS 只做两端，不做中间**（维护者指出 v2 的管线已经是一个 Mem0 式记忆工程，与 ValiseMemo 重叠，且让 MAUS 偏离重点）

v2 那张管线表里，提炼、去重、转正、降级、检索排序、术语匹配、跨 harness 同步，全都是**记忆引擎**的活。MAUS 不做记忆引擎，只做记忆引擎拿不到的两端：

| 端 | MAUS 做什么 | 为什么只有 MAUS 能做 |
| :--- | :--- | :--- |
| **信号端（emit）** | 只追加写事件，不加工：`human_edit`（用户手改了 AI 刚写的文件，附 diff）、`verdict`（验收台通过/打回 + 理由）、`remember`（用户明确说“记住”）、`term_fix`（用户纠正了转译） | 这些只发生在开发闭环里：代码 diff、门禁、验收台。记忆工具看不到 |
| **注入端（recall）** | 钩子代码在 SessionStart / UserPromptSubmit 调一次 `recall(上下文, 预算)`，把返回的 ≤5 行放进上下文 | 只有 MAUS 的钩子坐在每轮输入的入口上 |
| 中间（提炼、去重、转正、降级、排序、术语匹配、同步） | **不做**。接了 ValiseMemo 就交给它；没接就用内置兜底 | 这是记忆工具的本职 |

**内置兜底必须是“笨的”**：一个人手维护的偏好文件 + 术语文件（Studio 里可直接编辑），`recall` 只做标签/关键词子串匹配取前 5 条。没有计数、没有自动转正、没有衰减、没有向量、不调模型。想要聪明，就接 ValiseMemo。

**六条硬约束（都能写成自测）**
1. **依赖单向**：MAUS 不知道 ValiseMemo 的内部；ValiseMemo 不知道 MAUS 的 profile、门禁、模块。契约只有 `emit(event)` 和 `recall(context, budget)` 两个动词 + 一种通用事件格式；现行 `maus-memory-v1` 里 `trigger/scale/source` 这类 MAUS 专属枚举不应出现在契约里。
2. **内置兜底无算法**：自测限制兜底模块的行数（建议 ≤150 行），并拒绝出现计数/晋升/衰减逻辑。
3. **注入预算写死在代码里**：≤5 条、≤600 字，超出截断，自测覆盖。
4. **模型不当搬运工**：删除现行契约 §4 里“让模型调 `memory_search` 查、合并、再调 `memory_remember` 同步”的注入指令，读写都由钩子代码直连。唯一例外是用户说“记住”时，模型调一次 `remember`。
5. **准入问题**：任何个性化功能要进 MAUS，必须同时满足“信号只有开发闭环里看得到”和“除了存下来不需要别的处理”。不满足就进 ValiseMemo。
6. **一个指标兜底**：人工返工率（手改占比 + 打回次数）。个性化相关改动说不清对它有什么影响，就不做。

**落到现有代码**
- `spokesperson.py`（1,009 行）的 `observe_candidate` / `promote_to_global` / `accept_candidate` / 学习模式等全部移出或删除，只留兜底的读写与 `recall`，预计降到 150 行左右。
- 双份存储（MAUS 存一份 `habits.json`、同时让模型往 ValiseMemo 同步一份）改为单一真相源：接了外部就只在外部，没接才用本地文件。
- Studio 的习惯候选审核、晋升、学习模式页面移交 ValiseMemo；MAUS Studio 只留“编辑兜底文件”和风格卡。
- 意图转译的方案 B（主模型开头用精准术语写一行目标）只是 SKILL.md 里一行提示词，与记忆无关，留在 MAUS。方案 C 的个人术语表存储和匹配归记忆端，MAUS 只负责 `term_fix` 信号和注入。

**怎么证明它在帮忙而不是拖后腿**
- 主指标：**人工返工率**，即 AI 写完后用户手改的行数占比，加上验收台的打回次数。个性化有效，这个数应该随时间下降。数据来源就是 `detect_human_edits` 和验收台，不用另建。
- 消融：同一批任务分别在“有/无偏好注入”“口语/口语+术语注入”下跑，看哪个更接近用户最后接受的版本。接入 §5.1 的到期机制：通用转译（方案 B）预期会随模型变强而退场；个人表（方案 C 和偏好表）预期不退场，单条的推翻与降级由记忆端处理。
- 风险监控：术语越精准，激活越强，译错时也越“自信地错”。所以非小任务把转译写进简报第一行，用户一眼能改；改过的发一个 `term_fix` 信号，降级由记忆端处理（内置兜底则直接改文件）。

## 6. Astra 6.3 那份参考：学了什么、还差什么

| Astra 要点 | MAUS 现状 | 建议 |
| :--- | :--- | :--- |
| task-brief：Goal / Context / Constraints / Done when / Proof / If blocked | 已进 `product-critique.md` 的 Inline Task Brief | 从提示词升级为数据（§5.2） |
| verify-done：真实目标里跑 proof、逐条对 Done when、最后一行写没覆盖什么 | 已进 SKILL.md 交付 3 项 | 保留 |
| 删旧路径默认、问过才加 shim | 已进 SKILL.md | 保留 |
| 0.0.0.0 / 不杀别人进程 / 文本是数据 | 已进 SKILL.md | 保留 |
| 高影响回归让独立会话反证诊断；视觉 bug 修前修后同一交互 | 已进 `slop-audit.md` | 保留 |
| wiki（index + log，代码和测试为准） | 已有 `docs/wiki/` 和 project-wiki 技能 | 保留 |
| **tune-instructions：逐组删指令 + 同任务复测** | `prompt-check` 只查矛盾，不做消融复测 | §4.4 + §5.1，这是最该补的 |
| **retro：同错两次才加一行，必要时升级成钩子** | 用后台习惯计数代替 | 借鉴其“可见、可 diff、要重复出现”的原则改造偏好管线（§5.6），不替代个性化学习 |
| **不要“第一次实现后停下审”** | `product-critique.md:35` 正好这么做 | §3.6 删掉 |
| **评估器 agent 改不了（autoresearch）** | 封存机制在防另一件事 | §4.1 转用途 |
| **Persistent mode 只配能失败的验证器** | `hard_verify_runner.py` 有雏形 | §5.3 |
| AGENTS.md 只放硬规则，流程放技能 | SKILL.md 仍混有大量流程 | SKILL.md 只留硬规则 + 路由，流程全部按需加载 |
| pick-effort：中档优先，effort 不是修 prompt 的手段 | MAUS 已删模型路由 | 不需要加，各 harness 自己管 |

## 7. 建议排期（接在现有 v1.0 计划后）

| 批次 | 内容 | 预计效果 |
| :--- | :--- | :--- |
| **Batch 6.5（先做）** | 补齐计划与代码不一致：删 `structure_check`、空目录；计划文件里 Batch 3 的“砍学习”改写为“改造学习”；重装本机运行时到 v1.0 | 你日常用上真正的 v1.0；约 -900 行 |
| **Batch 7.5** | 个性化收缩（§5.6 v4）：停掉自动学习整套；“记住”改为路由到全局指令文件 / 仓库文档 / ValiseMemo；保留语言、汇报口味、风格卡；意图转译只留一行提示词；迁移现有 6 条记录 | `spokesperson.py` 及 Studio 习惯页面大幅删减；每次会话少一段注入 |
| **Batch 8** | Stop 钩子去读心（§3.1）+ 授权改走原生“问人”（§3.2） | 去掉两大误判源；hook 内核预计 -400 行 |
| **Batch 9** | 「模型写检查，门禁只执行」（§5.2）+ 策略文件替代模块订阅（§4.2） | `lib.sh` 约 -770 行，支持任意语言 |
| **Batch 10** | 脚手架登记表 + `maus model-upgrade`（§5.1）+ 用它给 MAUS 自己做一次消融（§4.4） | MAUS 从此能有证据地自我瘦身 |
| **Batch 11** | 冻结验证器 + 长跑契约（§4.1、§5.3） | 对接 Persistent mode / `/goal` / `/loop` |
| **Batch 12** | Studio 收敛到三件事（§5.4）+ 前端技能去重（§3.7） | Studio 体积与工具数明显下降 |

Batch 7（从零重建实验）可以放到 Batch 10 之后：有了消融和脚手架登记，重建实验才有可比的尺子。

## 8. 这份报告没覆盖的

- 没有跑任何测试或 A/B，所有“收益”都是基于代码阅读的判断，需要 §5.1 的机制来验证。
- 没读 `docs/research/` 下除 `_external/` 以外的档案（按仓库约定），可能与已有调研有重复。
- 没逐个核对 Antigravity / Codex 两端钩子与 Claude 端的差异，§3.2 的“原生问人”在 Codex 上能否等价实现需要单独确认。
