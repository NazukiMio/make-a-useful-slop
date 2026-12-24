<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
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
