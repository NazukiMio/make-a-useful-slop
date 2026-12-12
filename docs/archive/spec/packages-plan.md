<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# 套餐框架方案（已过独立体检，修订版，待拍板 3 项）

## 要解决的问题
MAUS 目前是捆绑的：选了 `strict` 就连带安全审计、封存、独立审稿，无法单退；对简单项目，这些检查的 token 消耗可能远超开发本身。MAUS 要求别人的项目解耦，自身却捆绑，缺说服力。

## 已拍板（见 docs/spec/decisions.md）
- 开局 10 秒初筛后直接给推荐套餐（轻/中/重），小白回一句"好"就能开工；用户可在推荐套餐上增减模块作为自定义。
- 套餐按项目存（协作项目各自不同）；个人偏好只决定新项目默认推荐哪档。
- 安全检查可退订；敏感项目（账号/资金/隐私/公网写）仍提醒一次建议订，用户决定后记进决策日志不再提；提供"轻度安全检查"档。
- 套餐写进 `.guardrails/profile`，不另开文件；除 MAUS 自身外没有项目在用，不做老项目兼容。
- 轻度套餐不装提交门禁，等同现在的 `lite.md`。
- 结构检查（公理设计）任何档位只提示不强制，是第一个按新框架做的模块；钩子层、去术语等随后按"可订可退"做。

## 模块与三档套餐
| 模块 id | 做什么 | 轻 | 中 | 重 |
| :--- | :--- | :---: | :---: | :---: |
| （门禁，非模块） | 提交前查格式与密钥泄露 | — | ✓ | ✓ |
| `delivery` | AI 声称做好时自动核对，没过先退回 AI 一次 | — | ✓ | ✓ |
| `critique` | 产品体检（复述需求、砍多余功能、防膨胀） | 问一次 | ✓ | ✓ |
| `review` | 不带上下文的独立审稿 | — | ✓ | ✓ |
| `structure` | 结构检查（功能—模块表 + 判定脚本，只提示） | — | 可加 | ✓ |
| `security` | `light`：碰到登录/权限/金额/个人信息的改动时，主会话对照 5 条清单自查；`full`：现有 `security-check.md` | — | `light` | `full` |
| `seal` | 防篡改封存（门禁配置改动需人类同意） | — | — | ✓ |

"仅限人看的文件不能读"三档都有，不算模块。`delivery` 依赖门禁产出的验证报告，所以轻度没有它。

轻度安全清单（5 条）：不存明文密码；新接口有权限检查；金额/数量有校验；日志不出现密钥与个人信息；删除和改动可追溯。

## profile 新格式
```
level=standard|strict          # 门禁松紧，由套餐决定：中→standard，重→strict；用户可改
preset=medium|heavy            # 起点模板
modules=delivery,critique,review,security:light   # 可选；缺省 = preset 的默认模块
high_risk_paths=...            # 可选，不变
```
- 门禁 `read_profile` 与插件 `read_profile_details` 识别并校验新行（未知模块名、重复行判无效）。
- 重度下 profile 在封存清单内，AI 不能自己退订安全检查，改动需人类同意（走 reseal）。
- 轻度不装 `.guardrails/`，套餐记在 `docs/spec/decisions.md`（与现 lite 一致）。

## 开局流程（改 `onboarding.md` 第 1 题）
1. 10 秒初筛：碰不碰账号/资金/隐私/公网写。
2. 按工程量级给推荐套餐并用一句话说明理由；敏感项目推荐里含完整安全检查。
3. 用户回"好"即开工；说"不要独立审稿""安全给我轻度的"，AI 在推荐套餐上增减、写进 profile，并复述最终订了什么。
4. 敏感项目却没订完整安全检查：提醒一次，结果记进决策日志，不再提。

## 接入点（只加开关，不重构）
- `SKILL.md`：开头读 profile 的 `modules`；每个按需过程文件开头一句"本模块未订则跳过"。
- `product-critique.md`、`slop-audit.md`、`security-check.md`：按 `critique` / `review` / `security` 开关与档位走；`security-check.md` 加轻度 5 条清单。
- 三个插件钩子：交付核对读到未订 `delivery` 不触发；会话开场注入一句当前套餐。
- `bootstrap.md`：按套餐写 profile；`lite.md` 改为轻度套餐说明；`profiles/standard.md`、`strict.md` 去掉与模块开关重复的强制叠加描述。
- 人类文档（START 中英）加"套餐"一节：三档对照、怎么增减、每个模块大概多花多少 token。

## 自测
三档默认模块；增减模块；`modules` 缺省按 preset；未知模块名/重复行判无效；未订 `delivery` 时插件不触发；重度改 profile 被封存拦下、reseal 后通过；敏感项目提醒只出现一次（文档行为，靠冒烟）。

## 不在本轮
结构检查模块本身（下一步）；钩子层 allow/ask/deny；去术语改写；Jev 其余采纳项；"MAUS 交付检查"口令去留。

## 独立体检后的修订（2026-11-27）
- 已核实：`verify.sh` 中 `strict` 或设了 `high_risk_paths` 即要求封存、`strict` 即判定必须做安全审计；插件在 profile 无效时整体静默（含 HUMAN-ONLY 保护）。
- 模块依赖写死并自动带上：`structure` 需要 `critique`（要 `02-arch.md`）；`security:full` 需要 `review`（由审稿人执行）；增订时自动带上依赖、退订时连带退掉依赖它的模块，并用一句话告诉用户。
- `critique` 分 `brief` / `full`：中档默认 `brief`（保留旧版「日常小工具」与「中长期产品」的区别），用户可升 `full`。
- 门禁读不懂 profile 时仍拒绝提交；插件对 HUMAN-ONLY 的保护改为只要有 `.guardrails/` 就生效，不再依赖 profile 有效。
- 不在各过程文件逐个加「未订则跳过」：SKILL.md 路由表改写为「模块 → 文件」对照，净增 0 行。
- `critique` / `review` 只有文字开关，订了却被跳过时代码发现不了：已知盲区，写进文档。
- 人类文档不写具体 token 数，只写相对多少。
- 示例不写行内注释（`read_profile` 不接受）。
- 接入点补上：`adapters/` 三个文件、`verify.sh` 的 `audit_required`、`handoff_core` 的 `profile_level` 比对。
- 重档开工要多点 1–2 次同意（封存、装 gitleaks），推荐语里提前说。
- 自测补行为用例：所有档位 × 可退模块 × 有无 `high_risk_paths` 的组合，要么被判无效并给出大白话原因，要么干净提交能通过；profile 无效时 HUMAN-ONLY 保护仍在。
