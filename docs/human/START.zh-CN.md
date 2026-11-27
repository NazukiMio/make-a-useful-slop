<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 中文快速上手（v0.5.1）

[中文版 README](README.zh-CN.md) · [English Quick Start](../../START.md) · [费用/质量/时间总览](COST-QUALITY-TIME.zh-CN.md) · [跨工具安装指南](HARNESS-INSTALL-PROMPT.zh-CN.md) · [用已安装版本迭代主仓](SELF-HOSTING.zh-CN.md) · 历史实证报告：[中文](test-report.zh-CN.md) | [English](test-report.md)

按你实际使用的 AI 客户端安装一次全局技能包，然后在目标项目按需开启（日常默认 `standard`，只有涉及账号/资金/敏感数据时才切 `strict`）。无论在哪个阶段，你都可以随时调整检查档位。*（几十行的一次性草稿脚本可跳过本框架。）*

---

## Step 0：花 60 秒确认本机环境正常

该脚本**不会修改你本机全局插件或任何真实工程**：它只在 `/tmp` 内创建用完即删的临时 Git 仓库，跑完 150+ 项端到端验证（提交门禁、废话注释拦截、静默吞错检查、防绕过回归、schema 0.5 自检、各端安装隔离与行数预算），方便安装前先确认本地工具链正常。

```bash
bash tests/guardrail-selftest/run.sh
# 可选：顺便跑 TypeScript 用例（typescript 需 <= 6）
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

## Step 1：给你用的客户端装好技能或插件

| 工具 | 轻量 Skill（层级 1） | 原生 Plugin（层级 2） |
| :--- | :--- | :--- |
| **Antigravity** | `bash scripts/install-skill.sh --target antigravity-skill`（`~/.gemini/config/skills/...`） | `bash scripts/install-skill.sh --target antigravity`（`~/.gemini/config/plugins/...`，详看 [antigravity-plugin.md](../antigravity-plugin.md)） |
| **Codex** | `bash scripts/install-skill.sh --target codex`（`~/.codex/skills/...`） | `bash scripts/install-skill.sh --target codex-plugin --dest <marketplace_dir>`（详看 [codex-plugin.md](../codex-plugin.md)） |
| **Claude Code** | `bash scripts/install-skill.sh --target claude`（`~/.claude/skills/...`） | `bash scripts/install-skill.sh --target claude-plugin --dest <marketplace_dir>`（详看 [claude-plugin.zh-CN.md](../claude-plugin.zh-CN.md)） |
| **纯 Markdown 规则 IDE（Cursor 等）** | `bash scripts/install-skill.sh --target custom --dest <目录> --markdown-only`（设 `MAKEAUSEFULSLOP_HOME=<本仓路径>`） | 仅在宿主支持插件/Hook 时锻造；否则保留纯 Markdown Skill |
| **其他客户端** | 参考 [HARNESS-INSTALL-PROMPT.zh-CN.md](HARNESS-INSTALL-PROMPT.zh-CN.md) | 使用 [HARNESS-INSTALL-PROMPT.zh-CN.md](HARNESS-INSTALL-PROMPT.zh-CN.md) 中的锻造提示词 |

*（加上 `--dry-run` 可预览计划写入的文件清单。）*

## Step 2：检查宿主机工具

在 MakeAUsefulSlop 目录运行 `.guardrails/commit-gate.sh --doctor`：
- **基础工具**：`git`、`python3`、`jq`。（`gitleaks` 在轻量 `standard` 下为可选项——本机有则执行、缺失仅提示；切到 `strict` 或配置了 `high_risk_paths` 时为必填项。）
- **按语言栈**：Go（`go`、`golangci-lint` v2）· Python（`ruff`、`mypy`）· TypeScript（`bun` 或 `npx`）。

## Step 3：开发 Playbook——第一个对话怎么开

**1. 开场白（直接复制，不用记任何文件名或命令）**
> 用 make-a-useful-slop 帮我做：`<一句话说你要什么>`

AI 会先问你最多两个问题，问过一次就记住，以后不再重复问。第一次对话默认总共最多问 3 题（定档两题 + 一次方向确认），其余问题推到用得着的时候再问。

**2. 定档两问**
- **这个项目多大？** 超轻量小项目 / 日常小工具（推荐）/ 长期迭代的产品 / 涉及账号、钱或隐私。它决定 AI 走多重的流程。
- **AI 用什么方式跟你汇报？** 下面是同一个问题的三种说法，挑一个你读着最舒服的：

| 档位 | 同一个问题的写法 |
| :--- | :--- |
| **大白话**（推荐） | 你删掉一条记录后没法撤回，手一抖就永久丢了。比如误删了上个月的账单，只能重新手敲。建议加一个"撤销"按钮——要加吗？ |
| **平衡** | 删除记录无法撤销，误删即永久丢失（影响：删除按钮所在的列表页）。建议加 5 秒撤销提示，要加吗？ |
| **技术** | `DELETE /records/:id` 直接硬删，无软删除或 undo 窗口；复现：删除任一记录后刷新。建议改软删除 + toast undo。 |

汇报方式存在你自己电脑上（`~/.config/make-a-useful-slop/prefs.json`），所有项目通用；项目多大记在项目里（`docs/spec/decisions.md`）。

**3. 选完之后会发生什么**

| 量级 | 接下来 | 什么时候来问你 |
| :--- | :--- | :--- |
| 超轻量小项目（网页小玩具、单文件脚本） | 不装门禁、不请审稿人；写完只用你电脑上现成的工具做零 token 检查，再实际跑一遍 | 开工前问一次要不要先做需求体检（会说明好处和多花的 token）；碰到账号、钱或隐私时问要不要升级 |
| 日常小工具 | 改完自动检查，小修不重审 | 有取舍要你定时 |
| 长期迭代的产品 | 先用大白话复述需求、砍掉伪需求、写简短范围说明，等你点头才写代码；第一版能跑通时主动给你体验简报 | 定方向、首版体验、范围变大、交付 |
| 账号/钱/隐私 | 同上，另加安全检查和防篡改 | 同上，另加安全相关取舍 |

**4. 过程中你只需要做三件事**
- **回答决策单**：每次最多 3 题，都标了推荐项，回"按推荐走"即可。
- **看不懂就说"说简单点"**：AI 会降一档并记住；想看细节就说"技术一点"。
- **喜欢先问清楚再动手就说"问清楚再做"**：AI 会在写代码前把要问的一次问完（每轮最多 3 题，可多轮）；想回到少问模式就说"少问点先做"。这两句都会被记住。
- **要离开时说"我去睡了，按推荐走"**：本次对话里 AI 按保守的推荐项继续，不删已批准的功能，把需要你定的事攒成一张单子等你回来。只对这一次对话有效。

**5. 决定记在哪**：`docs/spec/decisions.md`，每次拍板一行。想推翻就直接说，AI 会追加新的一行，不改旧记录。

**6. 交付时怎么验收**：装了插件的话，改过代码的回合里 AI 一说“做好了”，插件就会自动核对验证结果，不用你说任何口令；没通过时 AI 会先自己补救一次，仍不行才提醒你。AI 会告诉你三件事——现在能做什么、你亲自怎么试、还有什么要你定。照"怎么试"走一遍，有问题直接描述你看到的现象即可。

## Step 4（可选）：按场景的完整提示词

想精确控制流程的老手用这些；新手用上面的开场白就够了。打开目标项目目录，按场景选择对应指令发给 AI：

- **新项目或重要新功能（默认 `standard`：前端 / UI / CLI / 通用工具）**：
  > 请用 `make-a-useful-slop` 技能：按 **`standard`** 初始化本项目（`procedures/bootstrap.md`），先走 `procedures/product-critique.md`——做 10 秒安全初筛，先发我 3–5 题短问卷理清想法，参考 1–2 个同类产品提炼范式与避坑点（不照搬重型脚手架），再按产品/用户/工程三视角五维批判砍掉伪需求，写出 `docs/spec/01-scope.md` 与 `02-arch.md`（推后想法进 `docs/spec/deferred.md` 冷存）并在 Gate 1 停下来等我批准后再写源码。需求：`<描述你的目标>`

- **已接入 `standard` 的局部修 Bug（1–3 个文件快通道）**：
  > 请用 `make-a-useful-slop` 技能：走 `standard` 局部小修通道（确认复现或先写失败测试 -> 最小改动 -> 跑 `.guardrails/commit-gate.sh`；仅当改动涉及鉴权/资金/隐私数据时再补跑 `.guardrails/verify.sh --since <基线SHA>` 与 `security-check.md`）。我要修的问题：`<描述问题>`

- **阶段里程碑自测与独立审稿（`slop-audit`）**：
  > 请用 `make-a-useful-slop` 技能：先按人类测试员方式真跑一遍应用/CLI 与全部边界测试（禁止用内存 Mock 冒充真实端到端通过，缺真环境须明确说明），再调用全新只读审稿人执行 `procedures/slop-audit.md`（先看运行证据与 `docs/spec/01-scope.md`，再看 `git diff`），若涉及安全边界叠加 `procedures/security-check.md`。

- **涉鉴权、支付账本、多租户后端或核心库（`strict` 高安全档）**：
  > 请用 `make-a-useful-slop` 技能：按 **`strict`** 初始化（按需设 `high_risk_paths=internal/auth/**,internal/billing/**`），完成 `product-critique.md` 停等批准，锁定 `.guardrails/` 后编码，交付前运行 `.guardrails/verify.sh` 并由独立只读审稿人执行 `slop-audit.md` + `security-check.md`。需求：`<描述系统>`

## 日常使用速查

| 场景 | 处理方式 |
| :--- | :--- |
| **想换 AI 的汇报方式** | 直接说"说简单点""技术一点"或"重新定档"。 |
| **不想再用了，要从项目里撤掉** | 先运行 `.guardrails/uninstall.sh --dry-run` 看会删什么，再去掉 `--dry-run` 执行；不会自动提交，随时可按提示恢复。 |
| **写码中途冒出计划外新需求** | `product-critique.md` 的反 ADHD 刹车会在 <=5 行内提问质疑，默认将暂缓想法追加进冷存储 `docs/spec/deferred.md`（平时不读入开发上下文）。 |
| **需要回顾之前推后的想法** | 明确对 AI 说：“查看 `docs/spec/deferred.md`，总结之前推后未做的想法。” |
| **提交被静默吞错规则拦截（`nilerr`/`BLE001`/`no-empty`）** | 基础 Lint 配置禁止静默忽略错误；请显式处理、包装或向上返回该错误。 |
| **项目新增 Rust / Shell / SQL / Ruby / C++** | 暂存未覆盖后缀时门禁会拦截并提示 `Invoke skill 'make-a-useful-slop' (procedure: lang-forge)`。 |
| **仓内曾改过 `internal/auth/`，本次只改 1 行 UI** | 运行 `.guardrails/verify.sh --since <本次动手前SHA>`，仅按本次改动文件判定是否触发 `security-check`。 |
| **某一行确实必须保留 Lint 豁免** | 人类在 `.guardrails/approved-suppressions.txt` 添加一行 `相对路径:精确子串`。 |
| **同一类语法或边界错连续犯 >= 2 次** | 走 `guardrail-forger` **Mode B** 按「架构隔离 → 强类型 → 带指引 Lint → 回归测试 → 文档」梯队从结构上彻底堵死。 |
| **冷启动审稿人总在猜怎么启动和验证项目** | 用 `procedures/verify-forge.md` 为项目生成并维护 `docs/spec/verify-playbook.md`，让后续代理直接照剧本复跑，减少人类肉中转。 |
| **担心本地 `git commit --no-verify` 被绕过** | 本机代理与你共享终端权限，存在本地绕过可能；高危仓须在托管平台配置受保护分支 CI（`templates/github/workflows/verify.yml`）+ `CODEOWNERS` 锁定 `.guardrails/`。 |
| **门禁提示需要重新封存** | AI 会先运行 `.guardrails/reseal.sh --dry-run` 把变动的门禁文件列给你看，你同意后它再正式封存并正常提交；插件会弹一次确认。 |
| **从 Skill 升级为插件 / 给新客户端做插件** | AI 不会主动问；想升级就直接说“升级为插件”。先装好轻量 Skill，再按 `procedures/plugin-forge.md` 与 [plugin-forging.md](../plugin-forging.md) 探测宿主能力并出方案，或直接复制 [HARNESS-INSTALL-PROMPT.zh-CN.md](HARNESS-INSTALL-PROMPT.zh-CN.md) 里的锻造提示词。 |
| **主仓拉取更新后刷新本机技能或插件** | `git pull` 后跑通 `bash tests/guardrail-selftest/run.sh`，再重跑 `bash scripts/install-skill.sh --target <目标>`（Antigravity 会保留既有 `handoff_mode`；Codex 插件加 `--dest <marketplace_dir> --upgrade` 并刷新缓存后重审 Hook 信任）。 |
