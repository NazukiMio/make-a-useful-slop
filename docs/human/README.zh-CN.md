<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
<!-- 此文档禁止 AI 在人类批准的情况以外改动，改动先在 README.zh-CN.ai-draft.md 中展示，用户会自行参考 -->

# MakeAUsefulSlop v0.6.0

[English](../../README.md) · **中文版 README** · [中文快速上手](START.zh-CN.md) · [跨工具安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md) · [用已安装版本迭代主仓](SELF-HOSTING.zh-CN.md) · 历史实证报告：[中文](test-report.zh-CN.md) | [English](test-report.md)

**我知道的，Vibe Coding 太快反馈太刺激，太令人兴奋了**

**所以我们停不下来，给Github的屎山指数级地添砖加瓦**

**所以，我编写了这套流程，避免「一个主意」就让AI配合你产出几万行 Slop**

---

MakeAUsefulSlop 是一套在AI编程中使用的**反垃圾需求 + 设计审计 + 质量审计 + 轻量 Git 门禁**的技能。它是一套围绕着如何更好地Vibe coding而形成的SOP：**开工前建立「好的输入」、开发过程中反复验证砍伪需求、写码时防手痒堆功能堆成「国产软件」、以及在需要的时候进行安全检查和审计。**

---

## 它解决什么？

1. **AI 起稿的输入只有你的自然语言**：一句话编程听起来很美，但是 AI 的幻觉会无限放大这种没有边际没有范例的输入。
2. **「ADHD 式」开发与顺从堆功能**：AI 在写代码，你将会有更多时间思考，于是你的主意越来越多；AI 又极度讨好，屎山就顺理成章地堆起来了。
3. **AI 把注释当代码**：AI并不是天生会写代码的，它只是不断的推演下一个词；Agent 习惯用注释作为「逃生舱」来为错误实现辩解；而这些错误的注释，它们又成为藏在代码里的提示词，反过来影响审核它的 Agent，屎山变成了房间里的大象。
4. **AI 没有大局观**：随着代码变多，对话的上下文也越来越长，AI 的注意力也越来越涣散，逐渐失去对项目的认知，而走进奇怪的方向。
5. **安全走两极端**：全靠开发者的意识，不要么没有安全检查，要么一个小脚本的护栏厚得像银行金库大门。

## 它怎么解决的

1. **从规划开始**：我们从Plan 开始，让Agent 交付问卷来打磨，搜索好的案例给你检查，进行第一轮的代码质量审计，以好的范例形成「代码库」作为土壤，才能开出美丽的花朵
   ~~*先把规矩立住，路才能越走越宽；宁可多讨论点，也不能脏了输入，这样写起来才不烧心*~~ 

2. **插入式需求？**：让 Agent 先打个问号，让它学会质疑你，而不是做你的应声虫，它先审计一下这个内容究竟是否符合开发方向，对主线的干扰有多大；不合格的需求先往后放进入一个文档里

3. **注释在说话？**：通过提示词，软性地减小 AI 聊天式注释的倾向，在开始项目之前和审计环节，要求针对语言编写 Lint 规则来硬性减少无效注释

   *~~你都不看代码了，那些调情一样的注释到底写给谁看的呀~~*

4. **阶段性审查**：我们要求 AI 慢下来，每到一定的合适的阶段请求引入测试 Agent、审计 Agent，反复问自己也问用户：「哪里做得好」、「这是不是伪需求」、「哪里有痛点」、「是不是自我感动式的内容」、「用户到底为什么留下来」、「AI 的幻觉」、「人类的幻觉」，审查的报告必须有理有据而非编造
   *~~你没听错，人类比 AI 的幻觉严重多了，而且大部分发生在更重要的架构上~~*

5. **Agent 不再埋头苦干**：赋予 Agent 运行时工具，让 Agent 像人类测试员一样直接启动并操作应用进行端到端自测（需要 Harness 本身拥有此能力）

6. **安全也很重要**：先进行轻量的安全审计，看看有没有必要引入更高级的检查，让安全审计随着项目的需求走

7. *~~**什么？！规矩还没立住？**~~*：我们要求代码审计 Agent 在发现问题时给出指导，人工纠正介入了则不仅仅是修改代码，而是转化为确定性的 Lint 规则、类型约束，或架构隔离

## 得到了什么

1. **人类的审查对象转移**：人减少逐行阅读代码，而是转而关心审计报告、审查的验证产物
   ~~*我知道我不说你也不会再去逐行看代码了，那么就拿出更有趣的东西来看吧*~~ 
2. **人类的注意力？**：是的人类的注意力和 Agent 一样甚至更差，更容易钻牛角尖或者遗忘一些事情；我们要求 Agent 主动提问，通过问卷的方式降低人类的认知负担，引导人类来做决策
3. **更少的伪需求**：Vibe Coding 有个很大的问题就是堆砌需求，堆砌安全设计，自我感动式的「用户视角」，然后做出来没人用，或者只有一两个核心功能起作用了，剩下的功能 365 天就安装那天看了一眼；我们让 Agent 狠狠地砍
4. **查漏补缺**：在伪需求暴涨的同时，真需求也逐渐被忽视；很多用户使用 Agent，不过是在复刻无数个自己，得不到真实团队的辩论和建议；让 Agent 不要那么听话，它能帮你找出来不足的地方

## v0.6.0 实际怎么落地的（技术细节）

1. **`procedures/product-critique.md`（规划、短问卷与冷存储）**：开工前先做 10 秒安全边界初筛，主动向人类发 3–5 题短问卷收敛模糊想法，并参考 1–2 个同类产品提炼范式与避坑点（严禁把大公司重型脚手架搬进小项目）；从产品 / 用户 / 工程三视角做五维批判后产出 `docs/spec/01-scope.md` 与 `docs/spec/02-arch.md`，停在 **Gate 1** 等你拍板再写源码。开发中遇插入式需求触发「反 ADHD 刹车」，暂缓想法统一追加进 `docs/spec/deferred.md`（首行标 `<!-- COLD-STORAGE: DO NOT LOAD UNLESS HUMAN EXPLICITLY ASKS -->`，平时禁止读入开发上下文，只有你明确说回顾推后想法时才打开）。
2. **`.guardrails/` 与 `templates/`（代码卫生与提交门禁）**：每次 `git commit` 通过 `commit-gate.sh` 与 `comment-guard.py` 机械拦截对话式/逃生舱注释（切断 AI 注释共谋）、行内禁警标记（`//nolint`、`@ts-ignore`、`# noqa`、`pylint: disable`、`#![allow(` 等）、静默吞错（Go `nilerr`/`errorlint`、Python `BLE001`/`S110`、TS `no-empty`/`no-floating-promises`）、工作区半暂存错位、`--assume-unchanged` 或仓外软链藏代码绕过，以及模块越界导入。
3. **`procedures/slop-audit.md`（真跑实证 + 跨模型审稿）**：宿主具备浏览器/CDP 或 CLI 执行能力时，写码方须先像人类测试员一样启动应用跑通主流程，集齐真实交互/报错输出与边界测试；再派全新只读审稿人（优先换用不同模型家族）**先读运行产物与 `01-scope.md`，再看 `git diff <diff_base>..HEAD`**。每条结论须附运行证据或 `文件:行` 溯源，严禁用自编内存 Mock 冒充端到端通过（缺真环境必须在报告里写明降级）；三态结论 `BLOCK / NEEDS_DECISION / PASS`，同阶段最多收敛 2 轮防过度打磨。
4. **`procedures/security-check.md` 与 `.guardrails/verify.sh`（安全按需上浮）**：轻量 `standard` 档免 SHA 锁定仪式、`gitleaks` 本机有则扫、没装仅提示；一旦触及登录鉴权、资金账本、隐私数据、公网写接口，或配置 `high_risk_paths` / `strict`，自动启用 `gitleaks`、规则防篡改锁定、`verify.sh --since <基线>`（输出并自检 schema 0.5 报告）与零豁免安全核查（IDOR、整数溢出、脱敏与错误回显、生产暴露测试钩子等）。
5. **`procedures/guardrail-forger.md` 与 `lang-forge.md`（规则配置与演进）**：按项目技术栈写入基础 Lint 与架构边界规则，并在 `/tmp` 跑通正反探针验证；仅当同类语法或边界错误重复出现 `>= 2` 次才通过 Mode B 固化进 Lint 规则（不为单次审美调整堆砌规则）；Go / Python / TS 之外的语言通过 `lang-forge.md` 接入对应检查。

## 实话实说：Token 开销与「打磨过头」的边界

~~**你不怕烧Token?**: 怕，但更怕屎山来来回回改。宁可代码少写点，也不能坏了规矩。慢慢来，少是少了点，但用了不烧心。~~

**让 AI 先提问、跑真机测试、再让审计挑刺，一定比一句“帮我写个 XXX”更费 Token**——本质是用机器的验证成本，替你省下后期几千行烂尾重构的人工时间。综合评测下来，大型项目的 Token 消耗，70% 来自于评审和测试，只有不到30%用在了代码编写上。

而对于小型项目，工具也有不同的方案：如果小改动也猛拉重型多轮审稿，就会像“考试的时候一个选择题改来改去，发现正确答案是第一次选的” 一样白白浪费 Token，还得到了一个错误答案。

所以 MakeAUsefulSlop 按改动量级分配力气：

- **轻度套餐（网页小玩具、单文件脚本）**：不装门禁，只用本机零 token 工具自检，可选一次需求体检。
- **中度套餐（日常前端 UI、CLI 与实用工具默认）**：小型改动走快通道（写失败复现测试 -> 最小修改 -> 提交门禁，不拉重型审稿）；里程碑阶段，对过去的设计和未实现的计划进行不同维度视角的评价 + 加实测结果；安全审计强度则跟着内容走。
- **重度套餐（鉴权、支付账本、多租户后端、核心基础库）**：强制 `gitleaks`、保留 `.guardrails/` 签名锁定与 `verify.sh` 校验证书，任何代码改动都执行跨模型 `slop-audit` + `security-check`。
- 无论是大型项目，还是小脚本，都给你最高的权限：AI 会推荐一个套餐，你可以随时增减里面的内容（独立审稿、安全检查、结构检查等），详见[快速上手](START.zh-CN.md)。

## 60 秒先跑一遍自测

这个脚本**不会改动你本机全局插件或任何真实工程**：它只在 `/tmp` 里现建一批用完即删的临时 Git 仓库，把 130+ 项端到端测试（提交门禁、废话注释拦截、静默吞错、防绕过回归、schema 0.5 报告自检、各端独立安装隔离与文件行数预算）完整跑一遍，方便你在 60 秒内确认本机环境正常后再决定要不要安装。

```bash
bash tests/guardrail-selftest/run.sh
# 可选：补充 TypeScript ESLint/tsc 用例（typescript 需 <= 6）
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

下一步：**[中文快速上手（START.zh-CN.md）](START.zh-CN.md)**——第一次用先看其中的 **Step 3：开发 Playbook** · **[跨工具安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md)** · **[用已安装版本迭代主仓](SELF-HOSTING.zh-CN.md)**。

## 仓库结构

```text
MakeAUsefulSlop/
├── README.md                          # [HUMAN-ONLY] 英文总览
├── START.md                           # [HUMAN-ONLY] 英文快速上手
├── .guardrails/                       # Git 提交门禁、verify.sh、comment-guard.py 与 schema 0.5
├── templates/                         # Go / Python / TS 基础 lint 模板与下游 CI 工作流
├── skills/make-a-useful-slop/         # 跨客户端通用技能包（v0.6.0）
│   ├── SKILL.md                       # 总入口（<=25 行）
│   ├── profiles/{standard,strict}.md  # 两档工作流规则
│   ├── procedures/                    # bootstrap / product-critique / guardrail-forger / lang-forge / slop-audit / security-check
│   ├── adapters/{gemini,claude,codex}.md
│   └── resources/                     # 与根目录 .guardrails/、templates/ 保持 0-diff 同步的副本
├── scripts/
│   ├── install-skill.sh               # 技能与原生插件安装器（含 --upgrade 与 --sync）
│   ├── lib/                           # 共享交付核验核心与提交绕过检测
│   ├── antigravity-plugin/            # Antigravity Hook、maus_hook.py 与 maus-reviewer 代理
│   ├── claude-plugin/                 # Claude Code 清单、maus_hook.py、maus-reviewer 代理与升级打包器
│   └── codex-plugin/                  # Codex marketplace 清单、交付 Hook 与升级打包器
├── tests/guardrail-selftest/run.sh    # 端到端沙盒回归与红队用例集
└── docs/                              # [HUMAN-ONLY] 中英双语文档、历史实测报告与审计档案
```

## 坦诚的边界

- **本地 Git 钩子防手滑，防不了 AI 在终端强行绕过**：Git 提交时的 `--no-verify` 是 `git commit --no-verify` 这个开关——只要加上它，Git 就会跳过本地所有 `pre-commit` 检查直接提交。因为本地编码 AI 代理是在你的本机工作区里跑终端命令，默认拿着跟你一样的读写与命令行权限，真遇到模型偷懒时它技术上确实可以直接传 `--no-verify` 或自己改掉 `.guardrails/`。所以高危仓库真正的防篡改不能只靠本地脚本，而要靠托管平台的受保护分支 CI（`templates/github/workflows/verify.yml`）加上 `CODEOWNERS` 锁死 `.guardrails/`。
- **流程纪律仍受限于客户端本身的能力**：像发短问卷打磨、真机点开页面/CLI 自测、开全新只读子代理跨模型审稿、平时不读 `docs/spec/deferred.md` 这些设计把控环节，依赖于当前客户端是否支持子代理和浏览器/运行时工具。当客户端缺某项能力时，这套流程只能做到**逼它诚实标出“未覆盖哪些真环境”**，无法在单端弱能力环境下强行全自动闭环。
- **审稿只是放大你的判断力，替不了你定方向**：这套 SOP 能帮你砍掉伪需求、拦住 AI 顺手加戏和偷懒写法、把真正拿不准的设计/审美分歧整理成 `NEEDS_DECISION` 摆在你面前，但“值不值得做、体验对不对味”最终还是得由你拍板。