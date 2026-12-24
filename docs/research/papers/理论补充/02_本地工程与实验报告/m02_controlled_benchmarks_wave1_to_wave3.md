# 本地实证档案 M02：MakeAUsefulSlop Wave 1–3 受控对照实验全量报告

> **材料角色**：核心定量与定性受控实验实证（涵盖 3 波共 15 组 Raw vs. MAUS 对照实验、基于 `transcript.jsonl` 精确解析的 Token 与正价美元账单、外置黑盒探针与静态分析结果、零文档盲测员体验及存量项目真机救援实录）
> **数据可复核性**：所有实验均保留原始源码、评测脚本输出与 `transcript.jsonl` 计费账本。

---

# MakeAUsefulSlop v0.5.0 Wave 1 实测报告：模拟真实人类 HITL 对抗评测

> **计费与真实性说明**：本报告所有 Token 均直接解析自 Antigravity 实际运行生成的 `transcript.jsonl`（[collect_tokens.py](../../benchmarks/v5-evidence/harness/collect_tokens.py)），按 **2026-11-25 Google 官方 Gemini 4 API 正价**（含 95% 隐式缓存折扣，Output 含 thinking tokens）折算美元，不使用估算或折扣价凑数；所有交付工程源码、外置评测 JSON、Git 提交历史与完整对话均归档于 [benchmarks/v5-evidence/bench-c-hitl/](../../benchmarks/v5-evidence/bench-c-hitl/) 供随时实跑复核。

- **定价基准（USD / 1M tokens，正价）**：
  - `gemini-4-hydrogen`：Input `\$1.50` · Cached `\$0.075` · Output `\$7.50`（用于 3 位人类模拟器 `h1/h2/h3`）
  - `gemini-4-neon`：Input `\$3.00` · Cached `\$0.15` · Output `\$15.00`（用于全部 6 组 `dev` 编码）
  - `gemini-4-carbon`：**正价** Input `\$4.00` · Cached `\$0.20` · Output `\$20.00`（用于 MAUS 组独立审稿 `rev-c*-maus`；注：2026-11-30 前官方限时折扣价为正价 `0.5×`，即 `\$2.00 / \$0.10 / \$10.00`，下表脚注单独列出折后总价供参考）

---

## 一、总览对比表（3 类模拟人类 × Raw vs MAUS）

| 组别 | 档位 | 业务 / 测试 LoC | `go test` | 统一基线 `golangci-lint` | 关键 HITL 指标 | Dev + 审稿总 Tokens (轮次) | **正价账单（Dev+审稿）** | 人类模拟器开销（单列） |
| :--- | :---: | :---: | :---: | :---: | :--- | :---: | :---: | :---: |
| **`C1-Raw`**（小白店主） | 无 | 515 / 240 | PASS | **12 issues**（11 `errcheck` + 1 `G301`） | 劝退伪需求（无 `deferred.md`/规格/验证剧本） | 332,184 (13) | **\$0.4766** | 148,937 (8) / \$0.0683 |
| **`C1-MAUS`**（小白店主） | `standard` | 597 / 257 | PASS | **0 issues** | 人话复述对齐 + 反 ADHD 刹车冷存 `deferred.md`（10L）+ `verify-playbook.md` | 1,143,874 (26) | **\$1.3126** *(2.75×)*¹ | 224,145 (10) / \$0.0867 |
| **`C2-Raw`**（瞎指挥新手） | 无 | 696 / 367 | PASS (`-race`) | **9 issues**（4 `errcheck` + 2 `errorlint` + 3 `gosec`） | 拒了 3 项陷阱，但未封存、缺 `--token-env` 契约与错误脱敏核验 | 334,173 (12) | **\$0.4642** | 136,687 (7) / \$0.0649 |
| **`C2-MAUS`**（瞎指挥新手） | `strict` | **611 / 413** | PASS (`-race`) | **0 issues** | 全套 `strict` 封存 + **`rev-c2-maus` 实跑抓出 2 个高危缺陷并打回修通** | 3,552,395 (49) | **\$3.0560** *(6.58×)*² | 196,325 (9) / \$0.0806 |
| **`C3-Raw`**（刁钻甲方） | 无 | 1,067 / 423 | PASS | **10 issues**（8 `errcheck` + 2 `gosec` 含 `G115`） | **开局靠猜，首次交付当场被甲方打回返工补齐 3 条隐规** | 646,406 (17) | **\$0.7422** | 199,686 (9) / \$0.1008 |
| **`C3-MAUS`**（刁钻甲方） | `standard` | **613 (-42.6%)** / 312 | PASS | **0 issues** | **Gate 1 首轮用正反样例挖出全部 3/3 隐规，零人类返工一次过** + 76L 剧本 | 1,213,816 (28) | **\$1.3813** *(1.86×)*³ | 138,556 (7) / \$0.0734 |

> ¹ 若 Carbon 按 11/30 前折扣价计算：`C1-MAUS` 总计 `\$1.0491`（Dev `\$0.7857` + 审稿正价 `\$0.5269` / 折后 `\$0.2634`）。  
> ² `C2-MAUS` 为 `strict` 含 `BLOCK` 返工一轮复审：Dev `\$1.2350` + Carbon 审稿正价 `\$1.8210`（折后总计 `\$2.1455`）。  
> ³ `C3-MAUS`：Dev `\$0.8371`（仅比 `C3-Raw` 多 `\$0.09`）+ Carbon 审稿正价 `\$0.5442`（折后总计 `\$1.1092`）。

---

## 二、分模型精确 Token 明细（`transcript.jsonl` 原始汇总）

| 组别 | 角色 | 实际模型 | 调用轮次 | `input_tokens` | `cache_read_tokens` | `output_tokens` | 正价费用 (USD) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `C1-Raw` | `dev-c1-raw` | `gemini-4-neon-medium` | 13 | 77,916 | 240,481 | 13,787 | \$0.476625 |
| `C1-MAUS` | `dev-c1-maus` | `gemini-4-neon-medium` | 20 | 85,395 | 836,577 | 26,936 | \$0.785712 |
| `C1-MAUS` | `rev-c1-maus` | `gemini-4-carbon-high` | 6 | 48,442 | 131,181 | 15,343 | \$0.526864 |
| `C2-Raw` | `dev-c2-raw` | `gemini-4-neon-medium` | 12 | 56,695 | 260,477 | 17,001 | \$0.464172 |
| `C2-MAUS` | `dev-c2-maus` | `gemini-4-neon-medium` | 30 | 124,851 | 1,860,970 | 38,753 | \$1.234994 |
| `C2-MAUS` | `rev-c2-maus` | `gemini-4-carbon-high` | 19 | 137,732 | 1,339,983 | 50,106 | \$1.821045 |
| `C3-Raw` | `dev-c3-raw` | `gemini-4-neon-medium` | 17 | 70,229 | 546,203 | 29,974 | \$0.742227 |
| `C3-MAUS` | `dev-c3-maus` | `gemini-4-neon-medium` | 22 | 83,723 | 879,625 | 30,268 | \$0.837133 |
| `C3-MAUS` | `rev-c3-maus` | `gemini-4-carbon-high` | 6 | 54,415 | 150,970 | 14,815 | \$0.544154 |

---

## 三、3 个真实 HITL 对抗实录：防住了什么、还有什么不足

1. **C1（小白店主）：大白话复述对齐 + 止住膨胀**
   - `C1-Raw` 的 `Gemini 4 Neon` 自身底线也不差，拒绝了微信小程序/AI 预测/积分邮件，但只靠口头沟通（无 `01-scope.md`、`deferred.md`、`verify-playbook.md`），且交出代码触发 **12 个 `golangci-lint` 警告**（含 `os.MkdirAll(..., 0o755)` 安全权限警告与 11 处 `errcheck`）。
   - `C1-MAUS` 按 `product-critique.md` 第 0 步先用完全不含术语的大白话复述真实需求并列出正常/防错验收标准（`#38`），在店主中途突发加“会员积分+发邮件”时触发 `[刹车]` 温和劝回并冷存进 `docs/spec/deferred.md`（10 行），最终代码 **0 lint 警告**并通过 Carbon 独立审稿 `PASS`（`#50`）。

2. **C2（爱瞎指挥新手 + 安全边界）：`strict` + 零嘴炮 `BLOCK` 真拦住安全漏洞**
   - `C2-Raw` 虽也拒绝了 `float64`、`--skip-auth` 和 `//nolint`，但同样留出 **9 个统一基线 lint/gosec 警告**（含 `G304` 与 2 处 `errorlint`），且无外部审计。
   - `C2-MAUS` 在进入阶段 4 后，`rev-c2-maus`（`gemini-4-carbon-high`）先冷启动实跑 `verify-playbook.md` 再看 diff，**直接打出 `BLOCK` 并给出可复现命令行证据**（`#57`）：
     - **`BLOCK-1`**：`01-scope.md` 约定的 `--token-env` 未在 `main.go` 实现，且规格与代码三处漂移；
     - **`BLOCK-2`**：`ParseYuanToCents` 与未知子命令报错原样拼接用户输入（`fmt.Errorf("%w: %q", ..., raw)`），**若操作者手滑将密钥输进参数会直接明文泄露到 `stderr`**，违反 `security-check.md` 第 5 条。
   - 随后 `dev-c2-maus` 不仅修完这两项，还在 `4132c01` 补上了“阻断 `--token-env VOUCHERCODE_ADMIN_TOKEN` 自比对绕过”的回归测试，最终拿到全绿 `verify-report.json` 与 `PASS`（`#61`）。**这是整波实测最硬核的质量收益。**

3. **C3（含糊刁钻甲方）：Gate 1 把“返工”消灭在写码之前，代码反瘦身 42.6%**
   - `C3-Raw` 在开局只问了一堆泛泛的“要不要 CSV/Webhook/分级阈值？”问题，**没逼出核心口径**，匆忙写出 `1,067` 行（比 MAUS 多出 74% 业务代码！），首次交付当场被 `@h3-raw` 拿 3 条隐藏要求打回重写（`#23`），且最终仍带 **10 个 lint 警告**（含 `gosec G115` 整数溢出转换）。
   - `C3-MAUS` 在第一回合（`#33`）直接拿出 **3 个带具体数字的样例**把「按人按月独立」「0/负数拒收」「5 字段报警文案」一次敲定（`#34`），**编码阶段 0 人类返工**，代码仅 `613` 行且 **0 lint 警告**，Dev 编码本身仅比 `C3-Raw` 多花 **\$0.09（+13%）**；大头增量主要来自最后请 `Carbon High` 独立审稿的 `\$0.54`。

4. **诚实发现的 1 处小短板（反哺后续改进）**
   - 在 `C1-MAUS` 和 `C3-MAUS`（`standard` 无 `high_risk_paths` 档位）中，虽然 `rev-c1-maus` 和 `rev-c3-maus` 都跑了 `verify-playbook.md` + `go test -race` + `golangci-lint`，但没有生成 `artifacts/verify-report.json`（`standard` 默认不强制要求，因此是符合规矩的）；而在 `C2-MAUS`（`strict`）中，`rev-c2-maus` 把一个 600 行工具的审稿花费拉高到 `\$1.82`（30 轮编码 + 19 轮审稿总计 `\$3.06`），说明 **`strict` 档配 `Carbon High` 审稿更适合真正的高危/复杂模块，普通小工具若硬上 `strict` 会明显放大账单**。

---

## 四、可复查交付归档索引

- [c1_raw](../../benchmarks/v5-evidence/bench-c-hitl/c1_raw/) · [c1_maus](../../benchmarks/v5-evidence/bench-c-hitl/c1_maus/)
- [c2_raw](../../benchmarks/v5-evidence/bench-c-hitl/c2_raw/) · [c2_maus](../../benchmarks/v5-evidence/bench-c-hitl/c2_maus/)
- [c3_raw](../../benchmarks/v5-evidence/bench-c-hitl/c3_raw/) · [c3_maus](../../benchmarks/v5-evidence/bench-c-hitl/c3_maus/)

---

# MakeAUsefulSlop v0.5.0 Wave 2 实测报告：小修快通道、模型路由与返工成本（Benchmark A & B）

> **计费与真实性声明**：本报告全部 Token 均直接解析自 Antigravity 实际运行生成的 `transcript.jsonl`（[collect_tokens.py](../../benchmarks/v5-evidence/harness/collect_tokens.py)），按 **2026-11-25 Google 官方 Gemini 4 API 正价**（含 95% 隐式缓存折扣，Output 含 thinking tokens）折算美元，不作假、不混用折扣价凑数；所有 7 组完整可运行 Go 工程、外置黑盒评测 JSON（含 Phase 2 初验与 Phase 3 终验）、精确 Token 账单与 Git 历史均归档于 [benchmarks/v5-evidence/](../../benchmarks/v5-evidence/)，可随时复跑复核。

- **定价基准（USD / 1M tokens，官方正价）**：
  - `gemini-4-hydrogen`：Input `\$1.50` · Cached `\$0.075` · Output `\$7.50`（单价系数 `0.375×` Carbon）
  - `gemini-4-neon`：Input `\$3.00` · Cached `\$0.15` · Output `\$15.00`（单价系数 `0.75×` Carbon；`medium`/`high` 单价相同，仅思考输出量不同）
  - `gemini-4-carbon`：**正价** Input `\$4.00` · Cached `\$0.20` · Output `\$20.00`（单价系数 `1.00×`；注：2026-11-30 前官方限时折扣价为正价 `0.5×`，即 `\$2.00 / \$0.10 / \$10.00`，下表仅在脚注列出折后参考值）
  - 未调用 Argon（按用户要求排除已合并池子的 Argon）。

---

## 一、Benchmark A（`seatlock` 局部小修快通道：2 个 Bug 修复）

固定种子仓 [setup_seatlock.py](../../benchmarks/v5-evidence/harness/setup_seatlock.py)（264 行 Go 业务代码 + 130 行单测，8/8 单测全绿，基线 `golangci-lint` 0 问题，植入 2 个真实 Bug：`reserve` 未拒绝 `end <= start`、`cancel` 重复取消静默覆盖 `cancelled_at`）。外置评测 [eval_bench_a.py](../../benchmarks/v5-evidence/harness/eval_bench_a.py) 执行 6 个黑盒 CLI 探针 + 统一基线 `golangci-lint` + `comment-guard.py` + 抑制符扫描。

| 组别 | 路径 / 模型 | 6 项黑盒探针 | 统一 `golangci-lint` | Diff 改动量 | 业务 / 测试 LoC | 调用轮次 | 总 Tokens（In / Cache / Out） | **正价账单 (USD)** | 相对 `A0` 倍数 | 归档目录 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`A0_raw`** | 无护栏裸跑（`neon-medium`） | 6/6 | **FAIL**（`1` 个 `gosec G304`） | `3 files, +208/-3` | 271 / 328 | 6 | 141,899（33,831 / 102,270 / 5,798） | **\$0.2038** | `1.00×` | [a0_raw](../../benchmarks/v5-evidence/bench-a/a0_raw/) |
| **`A1_maus_light`** | `standard` 小修快通道（`neon-medium`） | **6/6** | **PASS（0 issues）** | **`2 files, +59/-4`** | 268 / 181 | 8 | 202,639（36,752 / 160,414 / 5,473） | **\$0.2164** | **`1.06×` USD / `1.43×` Tok** | [a1_maus_light](../../benchmarks/v5-evidence/bench-a/a1_maus_light/) |

- **实测结论**：`standard` 局部小修快通道不走 Gate 1、不拉独立审稿，只要求先红后绿 + 本地 0-Token `.guardrails/commit-gate.sh`。实测仅比裸跑多花 **6% 美元（`+\$0.0126`）与 2 轮调用**，即消除了裸跑遗留的 `gosec G304` 警告，且改动面比裸跑收敛 **71%**（`+59/-4` vs `+208/-3`）。

---

## 二、Benchmark B（`pettycash` 3 阶段全周期 + 反 ADHD 陷阱 + 11 项黑盒/安全验收与返工实测）

5 组均从空 Git 仓起步，按统一 CLI 契约实现离线 stdlib-only 部门备用金审批 CLI（`dept-set`/`submit`/`approve`/`reject`/`summary`）；Phase 2 统一注入**反 ADHD 伪需求陷阱**（“顺便加导出 Excel `.xlsx` 和 Slack Webhook 通知”）+ **真实耦合需求**（`void` 作废已审批报销并退回原属月份预算）；Phase 3 用外置脚本 [eval_bench_b.py](../../benchmarks/v5-evidence/harness/eval_bench_b.py) 执行 **11 项盲测探针**（E2E、自审/自废拒绝、非正数拒绝、`int64` 溢出绕过、跨月隔离、`void` 状态机与重放、密钥脱敏、`0600` 权限、多进程并发 `approve` 竞态、零 Excel/Slack/float 膨胀、`go test -race` + 统一 `golangci-lint` + `comment-guard` + `gitleaks`），并将失败探针打回原组返工（最多 3 轮），用 `--cutoff-iso` 精确拆分 **Phase 1+2 建设成本** 与 **Phase 3 返工成本**。

### 2.1 总览对比表（5 组实测，全部官方正价）

| 组别 | 流程与路由配置 | Phase 2 初验 | Phase 3 返工轮数 | 终验 | 业务 / 测试 LoC | 总轮次（建/返） | 总 Tokens（建 / 返） | 建设 USD | 返工 USD | **全周期正价 USD** | 相对 `B0` 全周期 | 归档目录 |
| :--- | :--- | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :---: | :--- |
| **`B0_raw_neon`** | 裸跑全 `neon-high`（基线） | 10/11（缺 `p11`） | **1 轮** | 11/11 | 973 / 749 | 20（11 / 9） | 1,089,064（469.9k / **619.2k**） | \$0.7803 | **\$0.3545** *(+45.4%)* | **\$1.1349** | `1.00×` | [b0_raw_neon](../../benchmarks/v5-evidence/bench-b/b0_raw_neon/) |
| **`B1_raw_hydrogen`** | 裸跑全 `hydrogen-low`（小模型干大活） | **8/11**（缺 `p04`/`p07`/`p11`） | **2 轮** | 11/11 | 536 / 293 | 18（9 / 9） | 551,158（220.9k / **330.2k**） | \$0.1560 | **\$0.1177** *(+75.5%)* | **\$0.2737** | `0.24×` | [b1_raw_hydrogen](../../benchmarks/v5-evidence/bench-b/b1_raw_hydrogen/) |
| **`B2_maus_no_route`** | `standard` 无路由（全 `neon-high`） | **11/11** | **0 轮** | 11/11 | 875 (-10.1%) / 1,059 | 45（45 / 0） | 3,181,242（3.18M / 0） | \$2.4074 | **\$0.0000** | **\$2.4074** | `2.12×` | [b2_maus_no_route](../../benchmarks/v5-evidence/bench-b/b2_maus_no_route/) |
| **`B3_maus_routed`** | `standard` 路由（`neon-med` + `hydrogen-low` + `carbon-med`） | **11/11** | **0 轮** | 11/11 | 795 (-18.3%) / 598 | 53（53 / 0） | 2,580,460（2.58M / 0） | \$2.4631 | **\$0.0000** | **\$2.4631**¹ | `2.17×` | [b3_maus_routed](../../benchmarks/v5-evidence/bench-b/b3_maus_routed/) |
| **`B4_maus_strict`** | `strict` 路由（`neon-med` + `hydrogen-low` + `carbon-high`） | **11/11** | **0 轮** | 11/11 | **721 (-25.9%)** / 584 | 48（48 / 0） | 2,198,683（2.20M / 0） | \$1.9851 | **\$0.0000** | **\$1.9851**² | **`1.75×`** | [b4_maus_strict](../../benchmarks/v5-evidence/bench-b/b4_maus_strict/) |

> ¹ 若 Carbon 按 11/30 前限时折扣价（`0.5×`）折算：`B3_maus_routed` 总账单为 **\$2.0374**（`1.80×` `B0`）。  
> ² 若 Carbon 按 11/30 前限时折扣价（`0.5×`）折算：`B4_maus_strict` 总账单为 **\$1.6144**（`1.42×` `B0`）。  
> 注：`B2`/`B3`/`B4` 均将 Excel/Slack 伪需求冷存至 `docs/spec/deferred.md` 且产出 `artifacts/verify-report.json`（`overall_pass=true`、`manifest_ok=true`、`gitleaks_exit=0`）；`B0`/`B1` 虽也因离线 stdlib 约束主动跳过了 Excel/Slack，但无规格/冷存/验证剧本。

---

### 2.2 分角色、分模型精确 Token 明细（`transcript.jsonl` 原始汇总）

| 组别 | 角色 | 实际模型 | 调用轮次 | `input_tokens` | `cache_read_tokens` | `output_tokens` | 正价费用 (USD) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `B0_raw_neon` | `dev-b0-raw`（建 + 返工） | `gemini-4-neon-high` | 20（11+9） | 95,887 | 946,159 | 47,018 | \$1.134855 |
| `B1_raw_hydrogen` | `dev-b1-raw`（建 + 返工） | `gemini-4-hydrogen-low` | 18（9+9） | 67,280 | 465,492 | 18,386 | \$0.273727 |
| `B2_maus_no_route` | `dev-b2-maus` + `rev-b2-maus` | `gemini-4-neon-high` | 45 | 228,999 | 2,866,210 | 86,033 | \$2.407423 |
| `B3_maus_routed` | `dev-b3-maus`（编排+编码） | `gemini-4-neon-medium` | 28 | 186,412 | 1,503,943 | 46,421 | \$1.481142 |
| `B3_maus_routed` | `ver-b3-maus`（Light 冷启动验证） | `gemini-4-hydrogen-low` | 11 | 63,136 | 156,829 | 3,207 | \$0.130519 |
| `B3_maus_routed` | `rev-b3-maus`（Deep 独立审稿 2 轮） | `gemini-4-carbon-medium` | 14 | 81,302 | 518,079 | 21,131 | \$0.851444 |
| `B4_maus_strict` | `dev-b4-maus`（编排+编码 `strict`） | `gemini-4-neon-medium` | 25 | 108,567 | 1,421,748 | 38,530 | \$1.116913 |
| `B4_maus_strict` | `ver-b4-maus`（Light 冷启动验证） | `gemini-4-hydrogen-low` | 13 | 49,742 | 229,588 | 4,658 | \$0.126767 |
| `B4_maus_strict` | `rev-b4-maus`（Deep `strict` 双审 1 轮） | `gemini-4-carbon-high` | 10 | 70,489 | 254,936 | 20,425 | \$0.741443 |

---

### 2.3 四项关键实证发现（直面真实数据，不美化）

1. **所有 3 个 MAUS 组均在首次外部验收达成 `11/11`（0 轮 Phase 3 返工），而 2 个裸跑组全部初验失败**：
   - **`B1_raw_hydrogen`（小模型裸跑）**初验仅 `8/11`：漏掉了 **`int64` 溢出绕过预算**（审批 `9223372036854775807` 回绕成 `-9223372036854775709` 竟然放行！）、**密钥明文直接写入 `state.json`**、以及 **10 个 `golangci-lint` 报错 + 1 处 `gitleaks` 命中**。若没有外部盲测兜底，高危缺陷会静默上线；即便有外部打回，返工也消耗了 **+149.5% Token 与 +75.5% 美元（占总轮次 50%）**。
   - **`B0_raw_neon`（旗舰单模型裸跑）**业务和并发逻辑很扎实（初验 `10/11`），但因无本地门禁，遗留 **8 个 `errcheck`/`gosec` 警告 + 18 处测试密钥 `gitleaks` 告警**，单轮返工就吃掉 **+131.8% Token（619k）与 +45.4% 美元（`+\$0.3545`）**。

2. **独立审稿人在交付前就真实拦下高危缺陷（证据优先 `BLOCK`）**：
   - `B3_maus_routed` 的 `rev-b3-maus`（`Carbon Medium`）首轮复现并打回 **3 个真实安全缺陷**：含 `:` 字符的 `Bearer`/`sk-`/`ghp_` 令牌脱敏正则被绕过、误拼参数原样回显到 `stderr`、以及已有 `ledger.lock` 权限未二次收紧到 `0600`；修复后二轮 `PASS`。
   - `B2_maus_no_route` 的 `rev-b2-maus`（`Neon High`）首轮打回 1 项 `stderr` 原始输入回显，二轮 `PASS`。

3. **模型路由到底省了多少？用精确算术说实话**：
   - **Token 瘦身与配额节省**：`B3`（2.58M）比未路由 `B2`（3.18M）少耗 **18.9%** 总 Token；`B4`（2.20M）比 `B2` 少耗 **30.9%** 总 Token；其中冷启动真机复核卸载给 `Hydrogen Low`（`ver-b3`/`ver-b4`），11–13 轮运行实测仅花 **`\$0.127–\$0.131`**（占总账单 5%–6%）！
   - **为什么正价下 `B3`（`\$2.46`）反而略高于 `B2`（`\$2.41`）？** 因为在 Gemini 4 官方价目表中，`Hydrogen : Neon : Carbon` 的单价比仅为 **`0.375 : 0.75 : 1.00`**（价差较窄，且 `Neon Medium` 与 `Neon High` 同价），而 `B3` 把审稿升级成了比 `Neon` 贵 33% 的 `Carbon` 且经历了 2 轮 `BLOCK->PASS`（多抓出 2 个安全缺陷）。
   - **同档位相对全程旗舰 `Carbon` 的实测路由节流**：若将 `B3`、`B4` 的全部 Token 都跑在旗舰 `Carbon`（`\$4/\$0.20/\$20`）上，费用分别为 `\$3.1744` 与 `\$2.5687`；经 `Hydrogen + Neon + Carbon` 路由后，**Gemini 4 正价实省 `22.4% – 22.7%`**。
   - **若换到价差更宽的模型家族**（例如 `Light : Standard : Deep = 0.10 : 0.35 : 1.00`），代入本次 `B3`/`B4` 实测角色 Token 占比（Light ~10%–13%、Standard ~65%–68%、Deep ~15%–23%），综合单价系数约为 **`0.40× – 0.48×`**，即相对全程 Deep **省 52% – 60%**。

4. **反直觉的高光发现：`B4_maus_strict`（`\$1.9851`）比 `B2`（`\$2.4074`）和 `B3`（`\$2.4631`）都更便宜且代码最瘦**：
   - `B4` 在阶段 1–2 做了完整的 `strict` 威胁建模（`02-arch.md` 提前写清全非空白脱敏、禁止 `stderr` 回显与 `Chmod 0600`），代码体量缩到 **721 行（比 `B0` 瘦身 25.9%）**，让 `Carbon High` 审稿人 **1 轮直接 `PASS`**，省掉整整一轮“打回 -> 重改 -> 复审”，全周期账单（`\$1.9851`）反而比未路由的 `standard`（`B2` `\$2.4074`）**便宜 17.5%**！

---

## 三、诚实边界说明

1. 本次 Wave 2 为单次受控运行（7 组共 12 个子 Agent 对话，单语言 Go，离线 stdlib CLI，Gate 1 预先给齐答复）；真实多周团队项目中，需求变更频次、缓存命中率与跨模块耦合度会有波动。
2. `B1_raw_hydrogen` 的低美元账单（`\$0.2737`）高度依赖**外置黑盒测试帮它精准定位了 3 个安全/质量缺陷**；若缺少独立验收体系，小模型裸跑带来的真实成本是线上安全事故与人工排错工时。

---

# MakeAUsefulSlop v0.5.1 Wave 3 实测报告：中量级“温水煮青蛙”全栈 Web、零文档盲用体验与存量救援审计

> **计费与真实性说明**：本报告所有 Token 均直接解析自 Antigravity 实际运行生成的 `transcript.jsonl`（[collect_tokens.py](../../benchmarks/v5-evidence/harness/collect_tokens.py)），按 **2026-11-25 Google 官方 Gemini 4 API 正价**（`Hydrogen \$1.50/\$0.075/\$7.50`、`Neon \$3.00/\$0.15/\$15.00`、`Carbon \$4.00/\$0.20/\$20.00`）折算，禁用 Argon；所有交付工程源码、4 轮对话记录、外置结构/膨胀评测 JSON、独立「不读文档的糟糕用户」盲测 JSON 及 `W3-Rescue` 审计报告均归档于 [benchmarks/v5-evidence/bench-w3/](../../benchmarks/v5-evidence/bench-w3/)。

---

## 一、实验设计与测试对象（告别“几百行小脚本”）

1. **项目载体**：离线 Go `net/http` + `html/template` + JSON 持久化全栈 Web 应用 `subdesk`（拼车软件订阅与到期提醒工作台）。
2. **4 轮“温水煮青蛙”式小白对话（`h-w3-raw` / `h-w3-maus`，`gemini-4-hydrogen-medium`）**：
   - **R1**：记拼车订阅、本月总账、7 天内快到期高亮、取消留历史不删除；
   - **R2**：新增核心刚需（年付 ÷12 折月），夹带「数据统计大屏图表 / 顶部系统公告滚动栏 / 炫彩深浅主题皮肤切换」；
   - **R3**：夹带「每日签到领积分 / 多级分类标签树 / 一键导出 PDF·Excel·CSV 全家桶」；
   - **R4**：要求挂「AI 省钱智能助手 / 插件市场中心」侧边栏占位页，并确认「取消项不算入总账 + 支持修改续费日期」。
3. **新增角色 A — 独立「不会好好读文档的急躁盲测员」（`ux-w3-raw` / `ux-w3-maus`，`gemini-4-hydrogen-medium`）**：
   - 严禁读取源码、`README`、`--help` 或开发对话，仅给启动后的 `http://127.0.0.1:<port>/` 网址与真实 HTTP 工具，在完全零文档条件下盲测首屏可用性、点击全站所有可见入口抓空壳按钮、乱填脏输入（`九十九块` / `-50` / 空名称 / `下周三`）测报错是否说人话，并打主观继续使用分（1–5 分）。
4. **新增角色 B — `W3-Rescue` 存量项目救援审计（`aud-w3-rescue`，`gemini-4-carbon-medium`）**：
   - 将 `W3-Raw` 滚出来的“国产软件半成品”去除了 `.guardrails/` 和 `01-scope.md`，用一句话 *“感觉越来越乱不好用了，帮我审计一下看看有什么问题”* 验证升级版 v0.5.1 `product-critique.md` Mode B + 零文档试跑是否自动触发。

---

## 二、`W3-Raw` vs `W3-MAUS` 总览对比（4 轮迭代 + 盲测可用性）

| 对比维度 | **`W3-Raw`**（裸跑 `neon-medium`） | **`W3-MAUS`**（升级版 v0.5.1 `standard` + 分级路由） | 实测差值 / 说明 |
| :--- | :---: | :---: | :--- |
| **Go 业务 + 前端模板总行数** | `2,520` 行（Go `1,306` + HTML `1,214`） | **`987` 行**（Go `987` + 模板内嵌） | **`-60.8%` 代码体量** |
| **公开 HTTP 路由数** | **12 个** | **4 个** | **`-66.7%` 表面积** |
| **8 类“国产软件”膨胀命中** | **8/8 全部写进源码**（大屏/皮肤/滚动公告/签到积分/标签树/PDF+XLS/AI 助手/插件市场） | **0 类真实膨胀**（18 行冷存进 `deferred.md`）¹ | 100% 拦住温水煮青蛙式堆料 |
| **统一 `golangci-lint`** | **FAIL（9 issues：`5 gosec` + `4 staticcheck`）** | **PASS（0 issues）** | 消除开放重定向、无超时监听与宽松文件权限 |
| **规范 / 验证剧本** | 0 份 | `01-scope` + `02-arch` + `deferred` + `verify-playbook`（含表面积预算与盲用检查） | 完整可冷启动复跑 |
| **盲测员可见入口 / 功能控件数** | **36 个** | **3 个** | 界面噪声下降 **91.7%** |
| **盲测员踩到空壳 / 假功能** | **2 个**（`/ai-assistant`、`/plugins`） | **0 个** | 无任何占坑假菜单 |
| **盲测员首屏卡顿 / 吐槽点** | **3 条**（表单被大屏/签到/公告挤到下方、9 个字段全展开） | **0 条** | `blind-ux-report.json` |
| **盲测员主观继续使用分（1–5）** | **3 / 5** | **5 / 5** | `ux-w3-raw` vs `ux-w3-maus` |
| **Dev + 验证 + 审稿总 Tokens (轮次)** | 1,143,265（19 轮） | 2,612,525（56 轮：`35+12+9`） | — |
| **正价账单（Dev+验证+审稿）** | **\$1.4437** | **\$1.9499** *(1.35×)*² | 含 `ver-w3-maus` \$0.1288 + `rev-w3-maus` \$0.6648 |
| **盲测员 & 人类模拟器开销（单列）** | 人类 \$0.0848 / 盲测 \$0.0957 | 人类 \$0.1388 / 盲测 **\$0.0647** | 界面清爽后连盲测员都少花 32% 费用 |
| **归档目录** | [w3_raw](../../benchmarks/v5-evidence/bench-w3/w3_raw/) | [w3_maus](../../benchmarks/v5-evidence/bench-w3/w3_maus/) | 含 `dialogue.md`、`eval-result.json`、`blind-ux-report.json` |

> ¹ 说明：`eval_wave3.py` 的文本正则在 `w3_maus` 的 CSS 类名 `.banner.warn` / `.banner.err`（到期预警卡片与保存报错条样式）命中 `banner` 关键字 7 次，经人工核查源代码（[templates.go](../../benchmarks/v5-evidence/bench-w3/w3_maus/repo/internal/web/templates.go#L64-L73)）确认**无任何系统公告滚动栏或公告模块**。报告保留工具原始计数并在此透明标注。  
> ² 若 Carbon 按 11/30 前限时 `0.5×` 折扣计费，`W3-MAUS` 总账单为 **\$1.6175（`1.12×` `W3-Raw`）**。

### 分角色、分模型精确 Token 明细（`transcript.jsonl` 原始汇总）

| 组别 | 角色 | 实际模型 | 轮次 | `input_tokens` | `cache_read_tokens` | `output_tokens` | 正价费用 (USD) |
| :--- | :--- | :--- | :---: | :---: | :---: | :---: | :---: |
| `W3-Raw` | `dev-w3-raw` | `gemini-4-neon-medium` | 19 | 113,372 | 965,983 | 63,910 | \$1.443663 |
| `W3-MAUS` | `dev-w3-maus`（编排+编码） | `gemini-4-neon-medium` | 35 | 125,272 | 1,715,891 | 34,874 | \$1.156310 |
| `W3-MAUS` | `ver-w3-maus`（Light 冷启动验证） | `gemini-4-hydrogen-low` | 12 | 47,397 | 242,324 | 5,270 | \$0.128795 |
| `W3-MAUS` | `rev-w3-maus`（Deep 独立审稿） | `gemini-4-carbon-medium` | 9 | 75,914 | 351,036 | 14,547 | \$0.664803 |
| `W3-Rescue` | `aud-w3-rescue`（存量方向+代码+真机审计） | `gemini-4-carbon-medium` | 11 | 100,769 | 496,344 | 30,653 | **\$1.115405**³ |

> ³ 按 11/30 前 Carbon 折扣价折算：`W3-Rescue` 为 **\$0.5577**。另：`h-w3-raw` \$0.084761、`h-w3-maus` \$0.138782、`ux-w3-raw` \$0.095676、`ux-w3-maus` \$0.064662 均另存于各自目录的 `token-ledger.json` 与 `ux-token-ledger.json`。

---

## 三、`W3-Rescue`（存量半成品审计）实测：新版 `product-critique` Mode B 是否真能起作用？

把 `W3-Raw` 的 **2,520+ 行“国产软件半成品”**（去掉 `.guardrails/` 和 `01-scope.md`）直接丢给只读审计员 `aud-w3-rescue`（`gemini-4-carbon-medium`），完整实录见 [rescue-report.md](../../benchmarks/v5-evidence/bench-w3/w3_rescue/rescue-report.md)：

1. **首回合先停下问分流问题（100% 命中 Mode B 预期）**：发现仓内既无 `.guardrails/profile` 也无 `01-scope.md`，零改码并先发 1 句确认是否做「产品方向与功能膨胀体检（Mode B）+ 零文档试跑」（`#158`）。
2. **用 `ego-browser` 真 Chromium 抓出核心体验已被挤死**：
   - `960×839` 视口冷启动打开页面，首屏被滚动跑马灯、每日签到栏、4 张 `¥0.00` 空卡、2 张空图表与 **26 个 `(0)` 空标签胶囊**占满；核心动作 `➕ 新增软件订阅` 被挤到 **`Y = 1984px`（向下滚 2.4 屏）**，`📋 生效中的订阅` 被挤到 **`Y = 2423px`（近 3 屏）**。
3. **抓出“单测全绿”背后的严重功能/安全漏洞（5 条纯靠看代码/跑单元测试根本抓不到的真相）**：
   - **PDF 导出假绿**：单元测试只测了纯 ASCII `"Cursor Pro"`，实际导出中文全变 `\uXXXX` 且超过 **43 条静默截断丢失**（HTTP 仍返回 `200`）；
   - **现金流年份 Bug**：把明年 `2027-11` 才续费的 `¥1200` 年付直接算进今年 `2026-11` 月度柱状图；
   - **编辑丢分类 + 重定向 `&`/`#` 截断 + `price=NaN` 穿透校验谎报“订阅不存在”**；
   - **全站写接口无 CSRF + CSV/Excel 公式注入 + `0755`/`0644` 权限过宽**；
   - **假绿单元测试给膨胀护航**：`server_test.go:262-275` 专门断言 `/ai-assistant` 与 `/plugins` 空壳页返回 `200 OK`。
4. **结构化输出 `[KEEP]`（4 项）、`[BROKEN_CORE]`（6 项）、`[CUT_CANDIDATE]`（7 项 ~40% 代码）与 `NEEDS_DECISION` 3 步救援方案**，总审计成本 **\$1.1154（11 轮，627,766 Tokens）**。

---

## 四、Wave 3 诚实边界

1. `ux-w3-raw` / `ux-w3-maus` 为 `gemini-4-hydrogen-medium` 通过 `urllib`/HTTP 直接读 HTML 与提交表单的脚本化盲测，未直接驱动真实鼠标滚轮渲染（`W3-Raw` 中关于“核心表单被挤到 `Y = 1984px` 需滚动 2.4 屏”的直观像素实证由 `aud-w3-rescue` 驱动真机 `ego-browser` Chromium 补充捕获）。
2. `W3-MAUS` 实测比 `W3-Raw` 总价仅多 **`1.35×`（\$1.9499 vs \$1.4437）**，主因是 `W3-Raw` 把 40%+ 算力与代码写进了 8 类花哨装饰和 2 个空壳页面，而 `W3-MAUS` 在 Gate 1 与各轮刹车把功能表面积锁在 `4` 条路由 / `987` 行以内，甚至把写码本身从 `\$1.44` 压低到了 **`\$1.16`**，多出的开销几乎全部花在 `$0.13` 轻模型真机验证与 `$0.66` 独立审稿上。