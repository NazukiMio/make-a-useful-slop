<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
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
