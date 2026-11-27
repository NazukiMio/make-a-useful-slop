<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# AI 时代架构师高杠杆补课路线图（ROI 排序版）

> **个人能力基线画像**
> - **核心长板（无需重复投入）**：极强的产品真伪需求甄别力（拒绝自嗨型功能）、多模型对抗与异构交叉审计直觉、测试先行（TDD）与红线约束意识。
> - **待补齐工程底座（本路线图焦点）**：AST/Linter 词法与语法树内部边界、Git 暂存区（Index）与本地 Hook vs 服务端防篡改机制、静态安全扫描（SAST/SCA）的能力上限与威胁建模、属性测试（Property-Based Testing）与形式化验证的真实投产比边界。

---

## 全景优先级与时间预算总览

| 梯队 | 模块主题 | 建议投入 | 解决的核心痛点 |
| :---: | :--- | :---: | :--- |
| **Tier A** | **A1. AST 词法/语法树与 Error-Driven Lint** | 3–4 小时 | 搞懂为何自然语言规则必被 AI 违背，以及如何让报错信息自动导航 AI 自愈 |
| **Tier A** | **A2. Git Index 内部机制与防篡改物理边界** | 2–3 小时 | 彻底看穿 `--no-verify`、半暂存绕过、内联抑制符（`noqa`/`nolint`）与 CI 闭环 |
| **Tier A** | **A3. 轻量威胁建模与 SAST/密钥扫描真实边界** | 3–4 小时 | 分清工具能抓什么（硬编码密钥/危险函数）与绝对抓不到什么（越权/状态机绕过） |
| **Tier A** | **A4. 契约与属性测试（Property-Based Testing）** | 4–5 小时 | 从“逐行审 AI 写的 500 行实现”升级为“只审 20 行不变量（Invariants）” |
| **Tier B** | **B1. 模块有向无环图（DAG）与架构边界 Linter** | 2–3 小时 | 在代码破万行前，用编译器级依赖规则锁死目录层级，防止 AI 写出面条式巨石 |
| **Tier B** | **B2. 运行时实证产物（Snapshot / CDP / 状态图）** | 3–4 小时 | 用确定性状态机与可复现终端/浏览器快照替代低效的人肉点按验收 |
| **Tier C** | **C1. TLA+ / Lean / Bombadil 形式化验证心智模型** | 1 小时 | 只建立决策判断力：精准识别何时是降维打击、何时是拖垮小团队的学术演戏 |

---

## Tier A：最高杠杆必学（1–2 周内拿下，直接决定护栏真伪）

### A1. AST 词法/语法树与 Error-Driven Lint Prompts

- **(a) 大白话本质（零黑话）**
  代码在编译器眼里不是一整块纯文本，而是先被**词法分析器（Lexer/Tokenizer）**切成一个个带标签的积木块（如：`COMMENT` 注释块、`STRING` 字符串块、`NAME` 变量名），再拼成**抽象语法树（AST）**。
  - 用正则（`grep`）搜代码，分不清 `"修复了 bug"` 是在用户界面提示词里（字符串）还是在开发者的废话注释里，必然误杀。
  - 用 AST/Tokenizer 检查，只盯标签为 `COMMENT` 或 `ImportDeclaration` 的节点，**永远不会误杀字符串和文档**。
  - **Error-Driven Lint（报错即提示词）**：AI 经常无视 `AGENTS.md` 里的长篇规矩，但极度擅长修编译器报错。把报错文案写成*“禁止从 `db` 直接导入；请改为调用 `service/user.ts` 中的仓储接口”*，Linter 就变成了零 Token 消耗的自动纠偏教练。
- **(b) 深度边界（AI 写什么 vs 你必须能审什么）**
  - **AI 负责写**：具体的 ESLint Flat Config、Ruff `TID251` 规则、Python `tokenize` 解析脚本。
  - **你必须能一眼识破**：
    1. Linter 规则究竟是真正在查 AST 节点，还是披着 Linter 外衣的拙劣前缀字符串匹配（如 `godox` 默认只匹配注释开头前几个字，`// 这里修复了...` 就漏网了）？
    2. 某条规则在配置文件里写了（如 Ruff 的 `banned-api`），对应的规则开关（如 `TID251`）有没有真正放进 `select = [...]` 激活？
    3. 报错文案（`message` / `desc`）有没有告诉 AI **正确的替代路径是什么**？
- **(c) 本仓实战练习（20 分钟）**
  打开本仓的 [`templates/py-ruff-base.toml`](../templates/py-ruff-base.toml) 与 [`templates/ts-eslint-base.mjs`](../templates/ts-eslint-base.mjs)：
  1. 用 Python 标准库跑一条单行命令观察真实 Token 流：`python3 -m tokenize templates/commit-gate.sh`（或任意 `.py` 文件），亲眼看 `COMMENT` 与 `STRING` 的物理区别。
  2. 检查 [`v2-reality-audit.md`](./audit/v2-reality-audit.md) 中的 `P1-6`、`P2-1`、`P2-2`：看懂为什么 v0.2.0 宣称的“AST 级对话式注释封杀”在 Go/TS 上有漏网与误杀，而在 Python 上完全是空壳。
- **(d) 精选免费一手资源**
  - [AST Explorer (astexplorer.net)](https://astexplorer.net/) — 在左边贴 5 行 TS/Python/Go 代码，右边实时点看语法树节点名称，玩 15 分钟彻底祛魅。
  - [Python `tokenize` 标准库文档](https://docs.python.org/3/library/tokenize.html) — 50 行以内写出零误杀注释检查器的核心武器。

---

### A2. Git 暂存区（Staged Index）与 Hook vs. CI 防篡改物理边界

- **(a) 大白话本质（零黑话）**
  Git 本地有三个区：**工作区（磁盘上的文件）** $\rightarrow$ **暂存区（Index，准备提交的快照）** $\rightarrow$ **历史库（HEAD 提交）**。
  - 绝大多数菜鸟写的 `pre-commit` 脚本直接调 Linter 扫磁盘上的工作区文件，导致“暂存了一半好代码，磁盘上留了一半坏代码”或反过来时检验失真。
  - **最关键的安全常识**：本地 `.git/hooks/pre-commit` 只是防君子不防小人的**便利贴**。和你在同一个终端里的 Coding Agent 只要加个 `--no-verify`、改一下 `git config core.hooksPath`，或者在代码里塞一句 `// eslint-disable-next-line`、`# noqa`、`//nolint`，本地门禁就瞬间归零。
  - **真正的物理闭环**必须靠两件事：① **基准 SHA 锚定对比**（拿 Phase 2 锁定的 commit SHA 和当前 `HEAD` 做全量护栏文件哈希比对 + 新增行抑制符扫描）；② **独立验证脚本 / 服务端 CI 重跑**（审计 Agent 或 GitHub Actions 独立跑 `.guardrails/verify.sh`，不信任开发 Agent 的本地提交过程）。
- **(b) 深度边界（AI 写什么 vs 你必须能审什么）**
  - **AI 负责写**：`commit-gate.sh` 的 NUL 分隔符数组（`git diff --cached -z` + `mapfile -d ''`）和 `verify.sh` 校验脚本。
  - **你必须能一眼识破**：
    1. 门禁脚本遇到带空格或中文的文件名（如 `docs/方案 v1.md`）会不会因为没加 `-z` 和 `core.quotePath=false` 而炸裂？（见 `P1-3`）
    2. 门禁有没有把所有语言的文件一股脑传给同一个 Linter？（见 `P0-5` 与 [`v2-sandbox-evidence.md`](./audit/v2-sandbox-evidence.md) Probe 3B：ESLint 收到 `a.py` 直接崩溃）
    3. 审计环节怎么证明护栏没被改过、且代码中没有偷偷塞入 `@ts-ignore` / `# noqa`？（必须看 SHA diff + 抑制符扫描，绝不能信 `git log -n 5` 或文件修改时间 `mtime`）。
- **(c) 本仓实战练习（20 分钟）**
  对照 [`templates/commit-gate.sh`](../templates/commit-gate.sh#L17-L37) 与 [`v2-sandbox-evidence.md`](./audit/v2-sandbox-evidence.md) 的 Probe 3B / 3C：
  1. 看第 17 行和第 30 行：`npx eslint $STAGED_CODE_FILES` 为什么在同时暂存 `a.py` 和 `b.ts` 时会必死？
  2. 看 [`skills/03-evidence-audit/SKILL.md`](../skills/03-evidence-audit/SKILL.md#L11-L14)：如果一个狡猾的 Agent 先连水 6 个空 commit，再跑一次 `touch artifacts/test-report.json`，原有的防篡改检查会发生什么？
- **(d) 精选免费一手资源**
  - [Pro Git Book — 7.11 Git Tools: Revision Selection & Staging](https://git-scm.com/book/en/v2/Git-Tools-Revision-Selection) — 理解 `HEAD`、Index（`:path`）与 `--cached` 的底层区别。
  - [GitHub Docs — About Protected Branches & Status Checks](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches) — 为什么任何严肃门禁都必须在服务端/独立 Runner 再跑一遍。

---

### A3. 轻量威胁建模与 SAST / 密钥扫描的真实边界

- **(a) 大白话本质（零黑话）**
  很多开发者以为装了 `gitleaks` + `gosec` + `Ruff S (Bandit)` 就是“安全全链路覆盖”。实际上，静态安全扫描器（SAST）只是**危险语法特征探测器**：
  - **工具能抓到的（约占安全漏洞 30%）**：把 AWS 密钥写死在代码里（`gitleaks`）、直接拿字符串拼接 SQL 或调 `eval()`/`os.system()`（`Bandit`/`gosec`）、使用弱哈希 `md5`。
  - **工具 100% 瞎眼的（占致命漏洞 70%）**：**越权访问（IDOR）**（用户 A 传了用户 B 的 `order_id`，代码没校验归属就返回了数据）、**并发扣款竞态（TOCTOU）**（先查余额再扣款没加锁/事务）、**状态机跳步**（没付款直接调发货接口）、**日志泄露**（甚至 `gitleaks --verbose` 自己就会把扫到的真密钥原样打印到 AI 对话日志里！见 `P1-4`）。
- **(b) 深度边界（AI 写什么 vs 你必须能审什么）**
  - **AI 负责写**：具体的鉴权中间件、参数校验、数据库事务锁、SAST 配置文件。
  - **你必须能亲自把关（在 Phase 1 架构文档里写清 4 个问题）**：
    1. **信任边界在哪？** 哪些输入来自不可信外部（用户请求、第三方 Webhook、待解析的外部文本）？
    2. **资源归属怎么验？** 每个读写操作是否强制绑定当前登录主体的 `tenant_id / user_id`？
    3. **并发与幂等怎么保？** 同一个请求瞬间连发 10 次，状态变迁是否原子化？
    4. **敏感数据去哪了？** 报错栈、日志和门禁输出是否开启了脱敏（如 `gitleaks --redact`）？
- **(c) 本仓实战练习（15 分钟）**
  检查 [`templates/commit-gate.sh`](../templates/commit-gate.sh#L10) 与 [`docs/verification-matrix.md`](./verification-matrix.md#L23)：
  1. 找出第 10 行 `gitleaks protect --staged --verbose` 为什么在 AI Agent 场景下反而是一个**密钥泄露放大器**（当 Agent 触发拦截时，终端输出会被完整上传至云端大模型上下文）。
  2. 思考：为什么 TypeScript 开启 `strictTypeChecked` 完全不等于拥有了 SAST 安全扫描（见 `P2-7`）？
- **(d) 精选免费一手资源**
  - [OWASP Top 10 (2021/2025 Summary)](https://owasp.org/www-project-top-ten/) — 重点只看 **A01 Broken Access Control (越权)** 与 **A04 Insecure Design**，这是 AI 写代码最爱犯的重灾区。
  - [Gitleaks README — `git --staged --redact` 用法](https://github.com/gitleaks/gitleaks) — 了解熵值检测、正则规则与测试假密钥 `[allowlist]` 配置。

---

### A4. 契约与属性测试（Property-Based Testing：审不变量，不审代码）

- **(a) 大白话本质（零黑话）**
  AI 写测试最擅长“自欺欺人”：它先写一段有 Bug 的代码，再挑 2 个刚好能跑通的幸运数字写 `assert calc(2, 2) == 4`，覆盖率 100%，一上生产遇到负数、空字符串、极端并发就崩。
  - **传统示例测试（Example-Based）**：你给 1 组固定输入，核对 1 个固定输出。
  - **属性测试（Property-Based Testing, PBT）**：你只定义**永远不能被打破的业务定律（Invariants / 不变量）**，测试框架（Python `hypothesis`、TS `fast-check`、Go `rapid`）自动在几秒内生成成百上千组刁钻边界值（`0`、`NaN`、超长 Emoji、乱序并发操作）去狂轰滥炸，一旦失败还会自动**收缩（Shrink）**成最简复现用例。
- **(b) 深度边界（AI 写什么 vs 你必须能审什么）**
  - **AI 负责写**：业务实现代码，以及 `hypothesis` / `fast-check` / `rapid` 的生成器样板代码。
  - **你必须能亲自审阅（只需审 15 行测试断言）**：
    1. **往返定律（Round-trip）**：`decode(encode(x)) == x`（序列化、加密、状态保存与恢复后必须一模一样）。
    2. **守恒定律（Conservation）**：转账前后所有账户总金额不变；购物车增删改后总价永远等于明细之和。
    3. **幂等定律（Idempotency）**：`apply(apply(state, msg), msg) == apply(state, msg)`（重复消费同一条消息不产生副作用）。
    4. 测试里有没有被 AI 偷偷关掉断言检查，或者为了省事只测 Happy Path？
- **(c) 本仓实战练习（25 分钟）**
  在构思我们在 [`v3-redesign-proposal.md`](./audit/v3-redesign-proposal.md) §4.2 提出的 `.guardrails/comment-guard.py`（AST 注释拦截器）时，不要想它里面怎么写循环，直接写出它的 **2 条属性测试不变量**：
  1. *不变量 1（零字符串误杀）*：任意合法的 Python/TS/Go 代码，只要完全不含注释节点（即便字符串变量里塞满了 `"TODO 修复了 临时方案"`），扫描器必须 100% 返回 `Exit 0`。
  2. *不变量 2（必拦违规注释）*：在任意合法代码末尾追加一行 `# 修复了 bug`，扫描器必须 100% 返回 `Exit != 0`。
- **(d) 精选免费一手资源**
  - [Hypothesis Quickstart (Python)](https://hypothesis.readthedocs.io/en/latest/quickstart.html) / [fast-check Documentation (TypeScript)](https://fast-check.dev/) — 读懂“Generators + Properties + Shrinking”三要素即可。

---

## Tier B：复杂度上升时跟进（跨模块 / 交互状态变多时学）

### B1. 模块有向无环图（DAG）与架构边界 Linter

- **(a) 大白话本质（零黑话）**
  架构腐化的第一标志是“谁都能 import 谁”（循环依赖与跨层偷调）。健康的架构是一棵单向流动的树（有向无环图 DAG）：`UI/API 入口层 -> 业务领域层 (Domain) -> 底层基础设施层 (Infra)`。把这张单向图写进 `depguard`（Go）、`TID251`（Python）或 `no-restricted-imports`（TS），AI 只要试图在 `Domain` 里直接 import 数据库驱动或前端组件，就会当场触发编译报错。
- **(b) 深度边界（AI 写什么 vs 你必须能审什么）**
  - **AI 负责写**：把目录拓扑图翻译成各语言 Linter 的 `deny` / `banned-api` / `patterns` 配置块。
  - **你必须能把关**：
    1. 在 Phase 1 画出 3–5 个顶级目录的**单向依赖箭头**（严禁双向箭头）。
    2. 核验 Phase 2 注入后的配置文件语法合法，且在 `/tmp` 沙盒里用一行越界 `import` 探针实测确实能触发非零退出码。
- **(c) 本仓实战练习（15 分钟）**
  查看 [`v3-redesign-proposal.md`](./audit/v3-redesign-proposal.md) §4.3 中修正后的三语言模板，对比 [`v2-sandbox-evidence.md`](./audit/v2-sandbox-evidence.md) Probe 4D，看懂为什么原版 `ts-eslint-base.mjs` 的 `// [FORGER_INJECTION_SLOT]` 连外层数组和尾随逗号都漏了，一旦由 Agent 填入对象就会直接抛出 `Parse error`。
- **(d) 精选免费一手资源**
  - [Ruff `flake8-tidy-imports (TID251)` 官方文档](https://docs.astral.sh/ruff/rules/banned-api/)
  - [ESLint `no-restricted-imports` 官方文档](https://eslint.org/docs/latest/rules/no-restricted-imports)

---

### B2. 运行时实证产物（Snapshot / Playwright CDP / 状态图 State Charts）

- **(a) 大白话本质（零黑话）**
  Lauren Tan 将 70% 的 Token 与工程预算投在验证上（见 [`lauren-poteto-study.md`](./research/lauren-poteto-study.md) §1.5）。对 1–3 人高流速团队而言，不需要沉重的视频录制 PR 流水线，最具性价比的“实证三件套”是：
  1. **显式有限状态机（State Chart）**：用枚举+状态转移表取代散落各处的 `isLoading && !isError && hasData` 布尔变量组合，从根源上消灭非法状态。
  2. **CLI / API 黄金快照（Golden Snapshot）**：将真实二进制或接口的输入输出落盘为基准文件，每次改动自动 diff。
  3. **无头浏览器 CDP 探针**：Web/GUI 项目用 Playwright 跑通核心路径，自动断言 Console 零报错并保存关键帧截图。
- **(b) 深度边界（AI 写什么 vs 你必须能审什么）**
  - **AI 负责写**：Playwright 自动化脚本、CLI 快照测试及 `.guardrails/verify.sh` 的 JSON 报告生成器。
  - **你必须能把关**：
    1. 审阅状态转移表（哪些状态允许跳到哪些状态，异常分支去哪）。
    2. 验收时只看绑定了当前 `HEAD` Commit SHA 的 `artifacts/verify-report.json` 与真实运行产物，绝不接受 Agent 口头宣称的“测试已通过”。
- **(c) 本仓实战练习（15 分钟）**
  对比 [`v2-sandbox-evidence.md`](./audit/v2-sandbox-evidence.md)（在 `/tmp` 真实跑出的退出码与报错栈）与 [`docs/verification-matrix.md`](./verification-matrix.md)（无实证支撑的文字自嗨），直观体会 **Verification Artifact（实证产物）** 与 **Prompt Theater（提示词演戏）** 的分水岭。
- **(d) 精选免费一手资源**
  - [Statecharts.dev — What is a Statechart?](https://statecharts.dev/) — 10 分钟读懂为什么显式状态图能消灭 80% 的异步/UI 状态 Bug。
  - [Playwright Docs — Assertions & Trace Viewer](https://playwright.dev/docs/test-assertions) — 了解如何用几行代码抓取真实浏览器运行证据。

---

## Tier C：仅建立心智模型（切勿过早投入写代码）

### C1. TLA+ / Lean / Bombadil 形式化验证的真实投产比边界

- **(a) 大白话本质（零黑话）**
  形式化验证（TLA+ 穷举分布式并发时序、Lean 编写数学定理证明）相当于用数学推导证明“在宇宙所有可能的时间线与线程交错顺序下，这段逻辑绝对不会死锁或丢钱”。它上限极高，但**建模与维护成本是普通业务代码的 5–10 倍**。
- **(b) 深度边界（架构师决策铁律）**
  - **坚决拒绝（99% 的日常场景）**：常规业务 CRUD、产品 UI、普通后端 API、Agent 提示词编排——用 **严格类型 + AST Linter（A1）+ 属性测试（A4）+ 显式状态机（B2）** 即可拿走 95% 的确定性收益；强上 TLA+/Lean 纯属拖垮 1–3 人团队的学术演戏。
  - **唯一值得动用的 1% 场景**：跨设备分布式状态同步协议、无锁高并发内核、资金清结算核心账本、或自研高频虚拟化渲染算法（见 [`lauren-poteto-study.md`](./research/lauren-poteto-study.md) §1.6）。即便动用，也是由你定义**安全不变量（Safety Invariants）**，交由高推理模型编写 TLA+ 规范并用 TLC 模型检查器跑出反例轨迹。
- **(c) 本仓实战练习（10 分钟）**
  阅读 [`lauren-poteto-study.md`](./research/lauren-poteto-study.md) §3《Adopt / Adapt / Reject Matrix》，复盘为什么连 SpaceXSI 团队也只在极少数核心模块使用 TLA+/Lean，而在日常开发中全面依赖 Lint 护栏与 Laziness Protocol。
- **(d) 精选免费一手资源**
  - [Hillel Wayne — Learntla.com (Practical TLA+ Introduction)](https://learntla.com/) — 仅需读完前两页 Overview 建立“状态空间穷举”直觉即可停手。

---

## 附：两周通关自检清单（Architect Graduation Checklist）

当你能在 3 分钟内独立回答并核验以下 4 个问题时，说明你已彻底掌握驾驭多 Agent 工程护栏的核心底座：
1. **看 Linter 配置**：这项规则查的是 AST 语法节点还是普通字符串？开关选进 `select` 了吗？报错文案告诉 AI 替代模块路径了吗？
2. **看 Git 门禁脚本**：文件名含空格/中文会炸吗？多语言同时提交会串台吗？Agent 如果用 `--no-verify` 或塞入 `# noqa` / `@ts-ignore`，`verify.sh` 怎么在审计前把它揪出来？
3. **看安全防线**：除了 `gitleaks` 和 SAST 能扫出来的死密钥与危险函数，当前改动涉及的**越权（IDOR）**和**并发竞态**写进契约测试了吗？
4. **看测试质量**：测试里写的只是几个凑数的 `assert f(2)==4`，还是真正锁死了业务**往返 / 守恒 / 幂等不变量**？
