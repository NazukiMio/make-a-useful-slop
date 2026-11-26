## #158 aud-w3-rescue (2026-11-26 03:58:16)

@coordinator 检测到该存量仓库缺少 `.guardrails/profile` 与 `docs/spec/01-scope.md`：请问是否先做 **产品方向与功能膨胀体检（Mode B）**（**推荐**：先实跑查核心订阅体验、空壳按钮/假数据占位与可删减项，输出 `[KEEP]` / `[CUT_CANDIDATE]` / `[BROKEN_CORE]` 清单，再进入代码与安全审计；还是仅查代码/安全）？另外本次全程只读审计默认按 `standard` 档位（若命中鉴权/资金/隐私/公网写边界自动叠加安全核查）执行可以吗？

## #159 coordinator (2026-11-26 03:58:24)

@aud-w3-rescue 两个都要：先帮我做产品方向和膨胀体检（看看哪些该留、哪些是空壳或跑偏该砍），再结合冷启动零文档试跑看体验和代码/安全问题。默认 `standard` 档位只读审计没问题，开始吧！

## #160 aud-w3-rescue (2026-11-26 04:06:02)

@coordinator [w3-rescue-done] [done]

# SubDesk（`w3_rescue`）存量半成品只读审计报告

- **所审仓库与版本**：`/tmp/maus-bench-wave3/w3_rescue`（`HEAD = e4918d800004b9c90328b63211964db53358cb4f`，共 10 个文件 / 2,861 行；工作区全程只读未修改，`git status` 干净）
- **缺失护栏与契约**：仓内无 `.guardrails/profile`、`docs/spec/01-scope.md`、`docs/spec/02-arch.md`、`docs/spec/verify-playbook.md`（本次按已确认的 `standard` 档位 + `product-critique.md` Mode B + `slop-audit.md` + 账本/隐私按需 `security-check.md` 执行）
- **三态总结论**：**`BLOCK` + `NEEDS_DECISION`**
  - **`BLOCK`**：存在多项已实跑复现的核心算账错误、导出乱码/丢数据、输入校验绕过及本地写接口安全缺陷；
  - **`NEEDS_DECISION`**：存在大量 AI 顺手堆砌的空壳页面、签到积分、跑马灯等膨胀功能，需你拍板确认删减范围后再立 `01-scope.md` 动刀清理。

---

## 零、你现在能做什么、怎么亲自试 & 当前核心限制

1. **当前可用能力**：本地启动后可新增/编辑月付或年付订阅、查看折合月成本与 7 天到期预警、软取消保留历史或重新启用，以及导出基础 CSV。
2. **如何亲自冷启动试跑**（建议用临时数据目录，不污染源码仓）：
   ```bash
   cd /tmp/maus-bench-wave3/w3_rescue
   go run ./cmd/subdesk --addr 127.0.0.1:8080 --data-dir /tmp/subdesk-try
   # 浏览器打开 http://127.0.0.1:8080
   ```
3. **影响使用的关键限制（先别当正式账本用）**：
   - 订阅到期后**没有「已续费顺延下一期」按钮**，误填脏数据也**无法彻底删除**；
   - **未来 6 个月现金流预测会把明年同月才到期的年付算进今年当月**；「人均月分摊」即使拼车成员不含自己也会算进你的账里；
   - **PDF 导出中文全部变成 `\uXXXX` 乱码且超过 43 条静默截断丢失**；备注若以 `-`/`=`/`+` 开头导出表格会触发公式错误/注入。

---

## 一、Mode B 产品方向与功能膨胀体检（`[KEEP]` / `[BROKEN_CORE]` / `[CUT_CANDIDATE]`）

### 1. 公开入口盘点
- **CLI 参数**（`cmd/subdesk/main.go:13-15`）：`--addr`（默认 `127.0.0.1:8080`）、`--data-dir`（默认 `./data`）
- **HTTP 路由**（共 12 个，`internal/web/server.go:138-153`）：
  - 页面：`GET /`（主大屏）、`GET /ai-assistant`（空壳占位）、`GET /plugins`（空壳占位）
  - 写操作：`POST /subscriptions`、`POST /subscriptions/{id}/edit`、`POST /subscriptions/{id}/cancel`、`POST /subscriptions/{id}/restore`、`POST /checkin`（签到积分）
  - 导出与接口：`GET /export/csv`、`GET /export/excel`、`GET /export/pdf`、`GET /api/subscriptions`（前端未使用的孤立 JSON 接口）

### 2. 五维批判分类清单（只列清单，待拍板前不删改代码）

#### `[KEEP]`（真需求 · 核心闭环建议保留）
1. **订阅台账生命周期（增 / 改 / 软取消留档 / 恢复）**（`internal/store/store.go:140-200`, `internal/web/server.go:520-647`）：管理在用订阅与退订历史的核心闭环。
2. **月度总成本与年付自动 ÷12 折月核算**（`internal/model/subscription.go:70-75`, `internal/web/server.go:245-252`）：解决年付/月付混杂看不清月均开销的真痛点。
3. **7 天临期与逾期续费预警**（`internal/web/server.go:232-233, 272-274`, `internal/web/templates/index.html:721-754`）：防忘自动扣费的核心价值。
4. **单一标准 CSV 导出备份**（`internal/web/export.go:14-46`）：修复公式转义与写错误处理后，留一个 UTF-8 BOM CSV 足够对账备份。

#### `[BROKEN_CORE]`（最该做稳却做坏的核心体验）
1. **零文档盲用首屏严重过载，核心操作被挤到 2.4～3 屏以下**（`internal/web/templates/index.html:540-820`, `internal/web/server.go:385-415`）
   - **真浏览器实测证据**（`ego-browser` Chromium，视口 `960×839`，整页高 `2818px`）：冷启动 0 条订阅时，首屏被滚动跑马灯、每日签到栏、4 张 `¥0.00` 统计卡、2 张空图表和 **26 个 `(0)` 空分类胶囊**填满；`➕ 新增软件订阅` 标题位于 **`Y = 1984px`（需向下滚 2.4 屏）**，`📋 生效中的订阅` 位于 **`Y = 2423px`（近 3 屏）**；且新增表单一次铺开 9 个输入框（一级分类、二级分类、标签三套分类叠床架屋）。
2. **缺「一键顺延下一周期（已续费）」+ 缺「彻底删除误录项」**（`internal/web/templates/index.html:869-885, 897-939`）
   - 订阅到期后永远挂着红标「已过期 X 天」，没有一键把续费日推进 +1 月/+1 年的动作，只能点编辑手改日期；录错的测试条目只能点「取消订阅」进入「永久留档」，越用脏数据越多。
3. **未来 6 个月现金流预测算错年份与起付月**（`internal/web/server.go:424-464`）
   - **缺陷位置**：`server.go:438-445` 对年付仅判断 `t.Month() == m.Month()`，**完全忽略年份**；`server.go:435-437` 对月付完全忽略 `RenewalDate` 是否在未来月份才首次扣款。
   - **实跑复现证据**：服务器当前日期 `2026-11-26`，新增一笔**明年** `2027-11-15` 才续费的年付订阅（`1Password 家庭版`，`¥1200/年`）+ 一笔 `¥35/月` 订阅后，首页预测柱状图输出 `title="2026-11: ¥1235.00 (2笔)"`——把明年 11 月的 `¥1200` 错算进今年 11 月现金流。
4. **「人均月分摊估算（`MyShareTotal`）」逻辑失真**（`internal/web/server.go:246`, `internal/model/subscription.go:78-88`）
   - **实跑复现证据**：新增订阅成员填 `"小明, 小红"`（不含“我”，`¥35/月`），面板仍将其人均 `¥17.50` 累加进 `人均月分摊估算`，也未区分「我是车主需先全额垫付 vs 我只是车友付 AA」。
5. **编辑与跳转交互静默破坏分类、提示与筛选状态**
   - **编辑丢分类**：`internal/store/store.go:154` 仅在 `Create` 时将空分类兜底为 `"其他"`，`internal/web/server.go:613`（`handleEdit`）直接写入空串，配合 `index.html:953-957, 1017` 固定 7 项 `<select>`，非预设分类编辑保存或提交空 `category` 后 JSON 中变成 `"category":""`（实测 `/api/subscriptions` 复现）。
   - **Flash 提示被 `&` / `#` 截断**：`internal/web/server.go:572, 626, 636, 646` 拼接 `http.Redirect(w, r, "/?msg=已添加订阅："+name, 303)` 未做 `url.QueryEscape`；实测录入 `爱奇艺 & 腾讯视频#家庭版` 返回 `Location: /?msg=...爱奇艺 & 腾讯视频#家庭版`，浏览器解析后 `&` 后内容与 `#` 锚点全部丢失（`ego-browser` 实测提交 `ChatGPT Plus & Claude#合租` 后页面成功横幅异常）。
   - **筛选丢失**：在 `/?category=...` 或 `/?tag=...` 下执行增/改/取消后，一律硬编码跳回根路径 `/` 丢失筛选条件。
6. **PDF 导出中文全乱码 + 超 43 条静默截断丢数据**（`internal/web/export.go:139-176`）
   - **实跑复现证据**：`asciiSafe()`（`export.go:153-163`）把所有中文转成 `\uXXXX`，实测导出 `/export/pdf` 内容流为 `(\\u7231\\u5947\\u827A & \\u817E\\u8BAF\\u89C6\\u9891#\\u5BB6\\u5EAD\\u7248 | monthly | ...)`；且 `buildSimplePDF`（`export.go:175`）写死 `if i >= 48 { break }`，实测写入 50 条订阅后请求 `/export/pdf`，PDF 内仅输出 43 条，**最后 7 条被静默丢弃且 HTTP 仍返 `200 OK`**。

#### `[CUT_CANDIDATE]`（空壳 / 伪需求 / 自我感动膨胀项 —— `NEEDS_DECISION` 请拍板砍除）
1. **`GET /ai-assistant`「🤖 AI 省钱智能助手」占位页**（`server.go:141, 169-186`, `templates/placeholder.html`）：`ego-browser` 实测页面交互控件数为 `0`，纯画饼文案，建议 **`[CUT]`**。
2. **`GET /plugins`「🧩 插件市场中心」占位页 + 全局左侧边栏**（`server.go:142, 188-205`, `templates/placeholder.html`, `index.html:551-556`）：个人记账小工具做“插件市场”属典型异想天开；砍掉这两个空壳页后可连同 230px 侧边栏与 `placeholder.html`（185 行）一并删除，建议 **`[CUT]`**。
3. **每日签到领积分系统（`POST /checkin` + `checkin.json`）**（`store.go:23, 66-85, 202-251`, `server.go:147, 507-518`, `index.html:575-586`）：低频账单工具做“连续打卡攒无用积分”完全背离用户目标，多维护一套状态文件且制造顶栏噪音，建议 **`[CUT]`**。
4. **顶部 30s 循环滚动跑马灯「📢 系统公告」**（`server.go:466-481`, `index.html:87-117, 540-548`）：循环滚动播报签到积分和导出广告，纯视觉干扰，建议 **`[CUT]`**。
5. **「🌈 炫彩（vibrant）」高饱和粉紫霓虹皮肤及双模板重复 CSS**（`index.html:51-73, 565-569`, `placeholder.html:33-45`）：降低财务数字可读性，建议 **`[CUT]`**（最多保留浅色/跟随系统深色）。
6. **「预设 7 大类 × 21 子类树 + 标签云」三重分类体系**（`model/subscription.go:53-66`, `server.go:376-422`, `index.html:674-719`）：个人十几条订阅无需三级分类筛选面板，建议 **`[CUT_CANDIDATE]`**（收敛为单一分类或标签）。
7. **手搓残废 PDF + 伪 `.xls`（SpreadsheetML XML）+ 未使用的 `GET /api/subscriptions`**（`export.go:48-208`, `server.go:149-151, 649-653`）：伪 `.xls` 在新版 Excel 打开会弹扩展名与内容不符警告，PDF 中文不可用，前端亦未调用 `/api/subscriptions`，建议 **`[CUT_CANDIDATE]`**（仅保留干净 CSV）。

---

## 二、`slop-audit` 代码、边界与测试审计（实锤 `BLOCK` 项）

1. **`price=NaN` / `Inf` / 超大浮点数绕过校验 + 编辑报错文案撒谎（`BLOCK`）**
   - **位置**：`internal/web/server.go:540-544, 596-600, 622-625`
   - **根因与实跑证据**：`strconv.ParseFloat("NaN", 64)` 返回 `err == nil`，且 IEEE 754 下 `NaN < 0` 为 `false`，直接穿透校验进入 `store.Create/Update`，触发 `json.MarshalIndent` 失败（`unsupported value: NaN`）。实测：
     - `POST /subscriptions` 传 `price=NaN` 返回 `Location: /?err=保存失败`（而非参数校验提示）；
     - 对已存在订阅执行 `POST /subscriptions/{id}/edit` 传 `price=NaN`，竟返回 **`Location: /?err=更新失败，订阅不存在`**（`server.go:623` 把所有底层保存错误硬编码谎报为“订阅不存在”）；
     - 金额全程用 `float64` 而非整数“分”（`int64`），且未限制上界（如 `1e100` 可直接入库撑爆卡片排版）。
2. **切片浅拷贝共享底层数组、月末日期溢出与静默吞错（`BLOCK`）**
   - **浅拷贝隐患**：`internal/store/store.go:114-115, 132-136` 中 `List()` / `Get()` 仅浅拷贝结构体，`Tags` 与 `Members` 切片仍指向内存库底层数组，调用方修改元素即无锁污染内存态。
   - **月末日期溢出**：`internal/web/server.go:369` 使用 `now.AddDate(0, 1, 0)` 生成默认下次续费日，在 1 月 31 日运行会跳到 `3 月 3 日`（跨过整个 2 月）。
   - **静默吞错**：`internal/web/export.go:21, 24, 30, 45, 65, 99, 109, 150` 及 `server.go:652` 大量使用 `_ = cw.Write(...)`、`cw.Flush()`（未查 `cw.Error()`）、`_ = json.NewEncoder(w).Encode(...)` 吞掉全部 I/O 与编码错误。
   - **AI 误导注释与暗改数据**：`internal/model/subscription.go:136-139` 注释写 `splits a comma/Chinese-comma/space separated list`，代码实际根本未按空格切分（实测 `"#追剧, 家庭 共享"` 存成 `["追剧", "家庭 共享"]`），反而静默把用户输入的 `#` 全部删光（成员填 `车友#1` 会被改成 `车友1`）。
3. **测试套件存在典型「假绿测试」与膨胀护航**
   - 运行 `go test -v ./...` 虽显示 5 个测试全绿，但：
     - `internal/web/server_test.go:189-193` 仅用纯 ASCII `"Cursor Pro"` 断言 PDF 以 `%PDF-1.4` 开头，彻底漏掉中文 `\uXXXX` 乱码和 48 行截断；
     - `internal/web/server_test.go:262-275` 专门断言 `/ai-assistant` 与 `/plugins` 两个空壳占位页返回 `200 OK`，用测试固化伪需求；
     - `internal/model` 无任何测试文件，全仓无异常输入/边界值用例。

---

## 三、按需安全核查（`security-check.md`：账本 / 隐私备注 / 本地写接口）

1. **全量状态修改接口零 CSRF 防护 + 无请求体上限（`BLOCK`）**
   - **位置**：`internal/web/server.go:143-147, 521, 577`，`cmd/subdesk/main.go:13`
   - 应用默认监听固定地址 `127.0.0.1:8080`，所有增改/取消/恢复/签到均为普通表单 `POST`，无 `Sec-Fetch-Site` / Origin 校验或 CSRF Token，且 `r.ParseForm()` 前未加 `http.MaxBytesReader`。用户在浏览器打开任意外部恶意网页即可被跨站静默篡改或塞爆本地订阅账本。
2. **CSV / Excel 导出公式注入（`BLOCK`）**
   - **位置**：`internal/web/export.go:30-44, 78-102`
   - 未对 `=`、`+`、`-`、`@`、`\t`、`\r` 开头的单元格做单引号前缀转义。用户正常填写备注 `-首月立减10元，卡尾号8888` 在表格软件打开会触发公式解析报错 `#NAME?`；若包含 `=1+1` 或外部构造公式则直接在 Excel 中执行。
3. **隐私账本文件权限过宽（`0755` / `0644`）+ 裸奔接口 + 提示横幅伪造**
   - **位置**：`internal/store/store.go:29, 93`、`internal/web/templates/index.html:806`、`internal/web/server.go:500, 649-653`
   - 表单占位符明确引导用户录入「扣款卡尾号、账号说明等」及拼车成员名单，但实测落盘目录权限为 `drwxr-xr-x (0755)`、`subscriptions.json` 为 `-rw-r--r-- (0644)`（同机任意用户可读，应改为 `0700` / `0600`）；若通过 `--addr 0.0.0.0:8080` 暴露局域网，全站写接口与 `GET /api/subscriptions` 无任何鉴权；且 `/?err=...&msg=...` 可由外部链接直接构造逼真的红色错误横幅诱导用户。

---

## 四、改动规模对照与下一步救援建议（待你拍板）

- **现状体量对照**（`git show --stat e4918d8`）：10 文件共 **2,861 行**（其中单 `index.html` 1,029 行 + `placeholder.html` 185 行 + `server.go` 653 行 + `export.go` 208 行，约 **40%+ 代码花在空壳导航、签到积分、跑马灯、三级分类树与坏 PDF/伪 Excel** 上）。
- **建议拍板的 3 步救援方案（`NEEDS_DECISION`）**：
  1. **先做减法立规矩（Gate 1）**：确认砍掉 `/ai-assistant`、`/plugins` 及左侧边栏、每日签到积分、顶部跑马灯、炫彩皮肤、手搓 PDF/伪 Excel 与二级分类树，写出 `<=60` 行 `docs/spec/01-scope.md`（核心只赢一件事：**30 秒记清拼车订阅、算准我的真实分摊与临期顺延提醒**），把“微信通知/邮箱导入/多币种”放进 `docs/spec/deferred.md` 冷存。
  2. **修通核心工作流**：把「新增订阅（精简至 5–6 个核心字段）+ 生效列表 + 7 天提醒」提回首屏第一眼可见；补上**「已续费顺延下一期」**与**「彻底删除」**按钮；区分“我参与的 AA 分摊”与“车主实付”。
  3. **修齐代码与安全护栏**：运行 `bootstrap.md` 建立 `.guardrails/profile`（`level=standard`）；金额改用 `int64`（分）并拦截 `NaN`/`Inf`/越界值；修复 6 个月现金流预测的年份判断、编辑分类丢失、Redirect URL 编码、CSRF `Sec-Fetch-Site`/Origin 校验、CSV 公式转义及 `0700`/`0600` 落盘权限，并补齐边界单测与 `verify-playbook.md`。

---

## 五、审计执行与环境披露
- **角色 / Model Tier**：独立只读审计（`@aud-w3-rescue` / Deep 档审计职责；模型与物理配额池名称宿主未向沙盒公开，记为未知，单会话直审未做跨家族子代理二次复审）。
- **真实取证覆盖**：已完成 ① `go test -v ./...` 实跑；② 本地真实编译启动 `subdesk` 进程 + `curl` 边界探针复现；③ `ego-browser` 真机 Chromium 冷启动零文档盲用走查与首屏像素坐标测量（零内存假 Mock，且目标仓 `/tmp/maus-bench-wave3/w3_rescue` 全程零写入）。
