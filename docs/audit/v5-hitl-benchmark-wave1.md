<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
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
