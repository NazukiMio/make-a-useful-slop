<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 用已安装版本迭代主仓指南（v0.7.1）

[中文 README](../human/README.zh-CN.md) · [中文快速上手](../../START.zh-CN.md) · **中文迭代指南** | [English Guide](self-hosting.md) · [历史实证报告](../archive/test-report.zh-CN.md)

当你要在 MakeAUsefulSlop 主仓自己改自己（用全局已装好的 **`v(N)`** 去测主仓分支 **`v(N+1)`**）时，按这个做法来，既不用开 `git worktree`，也不会把裁判和被测代码搅在一起。

---

## 1. 为什么全局版本必须是“独立复制副本”

如果只有一份文件又当裁判又当选手，会立刻撞上两个问题：
1. `SKILL.md` 里写着 `Coder MUST NOT 修改 .maus/`（除 `.maus/preferences.json`）。现在裁判脚本收回到全局冻结插件里，主仓的 `src/guardrails/`、`templates/`、`skills/` 和 `scripts/` 本身就是普通待测产品源码，目录彻底隔离、不再撞车。
2. 如果你安装时加了 `--link` 建软链接，AI 改主仓的时候会顺手把正在约束自己的规则也改了，测试失去基准。

---

## 2. 怎么搭：全局 `v(N)` 副本 + 主仓迭代分支 `v(N+1)`

```bash
# 1. 在已验证通过的 v(N) 版本上，装一份独立快照副本到全局（别加 --link）
bash scripts/install-skill.sh --target antigravity   # 或 --target claude / --target codex

# 2. 在主仓切出本次迭代分支（v(N+1)）
git checkout -b iter/<topic>
```

然后在 MakeAUsefulSlop 主仓（`iter/<topic>`）新开对话，调用全局已装好的 `make-a-useful-slop`（`v(N)`），把工作区里的 `src/guardrails/`、`templates/`、`skills/`、`scripts/` 当作**普通的待测产品源码**。由于主仓只保存轻配置到 `.maus/`，已安装插件直接走标准 `/maus-onboarding` 开启本仓保护也不会污染打包产物。

---

## 3. 避免越改越偏的 5 条经验

1. **绝不在对话中途改全局 `v(N)` 目录**：改动全落在 `iter/<topic>` 分支里。
2. **只针对真问题动手，不空想加规则**：没有真实报错、真实 UX 别扭或实测复现的规则，一律 `[CUT]`；推后的想法统一追加到搁置清单 `docs/spec/deferred.md`（平时不读入开发上下文，仅人类点名时才看）。
3. **先跑真实结果，再叫审稿人挑刺**：先跑自测、对照实验或具体复现脚本，拿到真实输出后再让另一个全新只读代理看（禁止用自编内存 Mock 冒充真实端到端通过，缺真环境或浏览器时必须明写降级，防 AI 越改越重、顺从互夸）。
4. **尊重人类锁定文档并做跨端抽查**：带明确禁止擅改声明的人类文档（如 `docs/human/README.zh-CN.md`）未经人类明确批准不得改动（建议变更可先放对照草稿供人类审阅）；刷新全局 `v(N)` 前用另一家客户端/模型 family 跑一次轻量化实战抽检。
5. **刷新全局版前必须过这 4 关**：
   - `bash scripts/install-skill.sh --check-sync` 为 `0 diff`；
   - `bash tests/guardrail-selftest/run.sh` 跑通全部 130+ 项 schema 0.5 用例（CI 下开启 `TS_DEPS_DIR` 要求 `0 skip`）；
   - AI 文档行数不超预算（`SKILL.md <=25 行`，`profiles/`、`procedures/`、`adapters/ <=35 行`）；
   - 合入分支后手动重跑一次 `bash scripts/install-skill.sh --target <客户端>` 刷新全局副本。

---

## 4. 每轮迭代重点看这 5 件事

| 观察项 | 怎么量 | 目标方向 |
| :--- | :--- | :--- |
| **真问题与 Slop 拦截效果** | 实战里真删掉了多少伪需求、少出了多少线上/交互 Bug | 比无流程裸跑明显更好 |
| **误杀与折腾感** | 正常中文文案、普通前端/小工具开发有没有被多余门禁卡住 | `0` 误伤、日常不啰嗦 |
| **真实环境诚实披露** | 缺浏览器或真实存储依赖时是否如实标出未覆盖项（而非假 Mock 过关） | `100%` 透明披露 |
| **Token 性价比与过度打磨** | 多花的审稿 Token 换来的质量提升是否值回票价，有没有因反复微调反降质量 | 审稿 ≤2 轮收敛，正向 ROI |
| **每次加载体积** | `SKILL.md` + 单个 `profile` + 单个 `adapter` 总行数 | 保持克制不膨胀 |

---

## 5. 新开迭代对话时直接复制这段话

在 MakeAUsefulSlop 主仓（`iter/<topic>` 分支）开新对话发给 AI：

> 请调用本机全局已安装的 `make-a-useful-slop` 技能（`v(N)`），帮我迭代当前 MakeAUsefulSlop 主仓（`v(N+1)`）。**不要改动全局技能目录里的任何文件，未经批准也不要改动人类锁定文档。**把工作区里的 `src/guardrails/`、`templates/`、`skills/` 和 `scripts/` 当成普通产品源码来改。
>
> 要求：跨文件改动先走 `procedures/product-critique.md`（若需求有歧义先发 3–5 题短问卷，做五问检查并停在 Gate 1 等我决定）；**没有真实故障、UX 痛点或先红后绿复现用例撑腰的新规则一律 `[CUT]`**。验证时跑 `bash scripts/install-skill.sh --sync` 与 `bash tests/guardrail-selftest/run.sh`，并派独立只读审稿人按 `slop-audit.md`（先看运行证据与范围契约，禁假 Mock 过关；若改到 `src/guardrails/` 安全逻辑则加 `security-check.md`）挑刺。
>
> 本轮要解决的真实问题 / 实测反馈：`<在这里贴上具体问题、测试报告或复现现象>`。
