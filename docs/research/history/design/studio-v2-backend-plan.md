<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MAUS Studio v2 后端支持清单与数据契约计划

> 状态：前端交互小样已定调（`.oil-ui/studio-dashboard/prototype/studio-v5.html`），本文档用于反哺后端开发与 MCP 接口升级。
> 定位转型：从“配置项展示面板”升级为 **「立项总览 + 待审草稿与批注画板 + 风格画廊」** 创作工作台。
> 术语统一：全站与后端返回文案彻底停用“门禁 / 视觉契约 / 矩阵”，统一改用 **「自动检查」** 与 **「选定风格」**。

---

## 1. 核心闭环与改造边界

旧版前端抽卡之所以鸡肋，是因为**抽完卡就回到对话里纯文字沟通，AI 产出的方案没有推回 Studio 画板，用户无法直接在画面上插针/框选批注**。

新版核心闭环如下：

```text
AI 生成 1~3 套候选方案 / 页面截图
        │
        ▼  (MCP: push_canvas_draft)
.maus/canvas/drafts.json + 预览产物
        │
        ▼  (Studio 画板：并排抽卡 / 切换桌面与手机 / 点击插针或框选批注)
.maus/canvas/annotations.json
        │
        ▼  (MCP: submit_canvas_annotations)
结构化修改指令自动发回当前对话 → AI 按坐标与意见迭代 → 推送下一版
        │
        ▼  (满意后 MCP: lock_canvas_draft)
锁定写入 .maus/frontend-pack.md
```

### 主题与兼容过渡策略
- **新默认双主题**：浅色 =「工业画室（Industrial Atelier）」，深色 =「创意暗房（Creative Darkroom）」，由右上角亮/暗开关直接切换。
- **过渡 Fallback**：正式重构前端期间，仅保留 `mineral`（矿石账本）作为唯一 fallback 皮肤，防止后端字段尚未就绪时出现页面不可用；待前后端契约统一验收后，正式退役 `mineral` 及旧皮肤代码。

---

## 2. 后端支持清单（按优先级排序）

### P0-1：总览页真实项目状态补全（`build_state` & `_enrich_saved_projects`）

当前总览页只有静态开关计数，缺少真实运行反馈。需在 `src/studio/maus_mcp_server.py` 扩展以下只读字段：

1. **项目最近一次验收状态（`verify_summary`）**
   - 读取 `<workspace>/.maus/verify-report.json`（若不存在返回 `status: "unknown"`）。
   - 返回结构（同时注入 `project.verify_summary` 与 `saved_projects[i].verify_summary`）：
     ```json
     {
       "status": "pass | fail | unknown",
       "updated_at": "2026-12-08T21:40:00Z",
       "passed": 6,
       "failed": 1,
       "top_failure": "ui-check: 按钮对比度不足 (3.8:1)"
     }
     ```
2. **最近 5 次评审打分历史（`review_history`）**
   - 读取 `<workspace>/.maus/review-history.json`（每次独立评审或 `verify.sh` 结束后追加一条；若无记录返回空数组 `[]`，前端渲染空态而非编分）。
   - 返回结构：`[{ round: 1, score: 6.8, max_score: 10, status: "warn", updated_at: "...", summary: "..." }]`
3. **规则与指令上下文 Token 占用估算（`prompt_tokens`）**
   - 复用现有 `prompt-check.py` 统计当前项目规则、指令与文档的估算 Token 占用：`{ estimated_tokens: 1200, level: "healthy | warn", top_file: ".maus/..." }`。
4. **统一计数与条件显隐口径**
   - 后端直接输出 `summary_counts: { registered_projects, active_habits, ready_tools, pending_drafts, pending_actions }`；前端所有气泡/待审角标/待拍板卡片遵循 **“为 0 时静默隐藏”**。

---

### P0-2：画板与批注核心能力（`.maus/canvas/` + 4 个 MCP 工具）

#### 本地存储约定（位于项目目录 `.maus/canvas/`，默认加入 `.maus/.gitignore` 的 artifacts 忽略项）
- `drafts.json`：当前画板中的候选方案列表与元数据。
- `annotations.json`：按 `draft_id` 归档的插针/框选批注。
- `previews/<draft_id>/`：方案静态预览文件（HTML 小样或 PNG 截图），严禁符号链接越界读取。

#### 新增 MCP 工具清单

| 工具名 | 调用方 | 职责与核心参数 |
| :--- | :--- | :--- |
| `push_canvas_draft` | AI 助手 | 把新生成的候选方案推入 Studio 画板。参数：`workspace_path`, `batch_title`, `drafts: [{ id, title, kind: "html" \| "image", path, viewport: "1440x900" \| "390x844", tags }]` |
| `get_canvas_state` | Studio 前端 | 读取当前项目的 `drafts.json`、`annotations.json` 与安全内联/本地预览地址（也会随 `build_state()` 返回精简摘要 `canvas_summary` 供总览页展示） |
| `save_canvas_annotations` | Studio 前端 | 实时保存某方案的插针/框选批注。参数：`workspace_path`, `draft_id`, `viewport`, `annotations: [{ id, type: "pin" \| "box", x_pct, y_pct, w_pct?, h_pct?, comment }]` |
| `submit_canvas_annotations` | Studio 前端 | 将批注落盘，并拼装成结构化、可直接执行的修改指令发回当前对话（复用现有 `deliverAction` / `_call_conversation_create` 通道） |
| `lock_canvas_draft` | Studio 前端 | 将选定方案的视觉变量与规则锁定写入 `.maus/frontend-pack.md`，并更新项目状态 |

#### `submit_canvas_annotations` 回传给对话的指令模板约定
```text
[MAUS Studio 画板批注]
项目：<workspace_path>
目标方案：<draft_id>（视口：<viewport>）
请按以下画面坐标与批注直接修改并推送下一版到画板：
1. 坐标 (24%, 36%)：主标题字号再拉开一点，行距稍微收紧
2. 坐标 (74%, 76%)：底部三张卡片去掉外框，改用细线分隔
```

---

### P0-3：自动检查「自定义档」（v7 小样新增）

前端四档：轻量 / 标准 / 严格 / 自定义。用户逐项勾选核心检查后，若组合与任何预设不一致，自动落到「自定义档」；勾回与某预设一致时自动回到该档。

- **profile 写法**：沿用 `.maus/profile` 的 `preset=` 与 `modules=`，新增取值 `preset=custom`，此时 `modules=` 必填且即为真相源。`_read_profile`（`maus_mcp_server.py` 约 470 行）在 `preset=custom` 且缺 `modules=` 时返回空模块并给出 `warnings`，不回退到标准档。
- **档位判定只看核心模块**：`delivery`、`critique:brief|full`、`review`、`structure`、`security:light|full`。附加模块 `ui`、`prompt` 不参与档位匹配（否则开一个 ui 检查就会掉进自定义档）。
- **新增 MCP 工具 `set_check_modules`**：入参 `{modules: string[]}`；后端校验每项在白名单内、同一族（critique / security）只能出现一个强度；返回 `{preset, modules, matched_preset}`，`matched_preset` 为后端按上面规则算出的档位，前端以它为准。
- **`build_state` 补字段**：`project.check_profile = {preset, modules, addons}`；`verify.sh` 的 `read_modules` 已按 `modules=` 执行，无需改。
- 改档位仍记进项目 `decisions.md`（与现有 onboarding 约定一致）。

### P0-4：记忆与习惯——学习方式、待选区、风格内化提示

前端四种学习方式与现有 `LEARNING_STATES` 一一对应，不新增状态值：

| 前端文案 | 后端值 | 行为 |
|---|---|---|
| 关闭 | `off`（`declined` 视同） | 不记录、不提问 |
| 主动提示 | `ask` | 发现候选习惯即在对话里问，用户同意才写入 |
| 自动学习 | `silent_wait` | 不提问，候选写入待选区，等用户在 Studio 里拍板 |
| 自动学习+ | `silent_promote` | 不提问，写入待选区；同类议题命中满 3 次自动转正 |

- **待选区数据**：`record_engineering_habit` 的 `observe` 结果统一带 `{id, text, hits, sources[], state: 'pending'|'active'}`；`build_state` 返回 `habits.active[]`、`habits.pending[]` 与 `habits.counts`。总览和设置主界面只取前 3 条摘要，完整列表由弹层分页读取（新增 `list_habits {state, cursor, limit}`）。
- **采纳 / 忽略 / 停用**：新增 `resolve_habit {id, action: 'accept'|'dismiss'|'disable'}`；`dismiss` 记入忽略表，同类议题之后不再计数。
- **风格单独提示**：新增偏好 `style_internalize_prompt: boolean`（默认 true），与学习方式独立；学习方式为 `off` 时前端置灰但保留取值。开启时，用户在对话里给出自找的模板 / 截图 / 网址，助手询问是否用 `save_style_pack` 内化成风格包；问过并被拒的来源记入忽略表，不重复问。
- 待拍板事项卡片（总览）里的「要把这个模板做成风格包吗？」即来自这条提示的待办。

### P0-5：工具台与转交接口（handoff）

前端新增「工具台」视图：已接入工具、转交接口表、可接入目录、登记自用工具。

- **工具登记表**沿用现有 `DESIGN_TOOL_ZH` 目录与自定义工具登记目录；`build_state` 返回 `tools.connected[]`（含 `id, name, category, price_note, jobs[], allow_handoff`）与 `tools.catalog[]`。
- **转交接口**（MAUS 暴露给 harness 里专业工具的能力，前端只展示与开关）：
  - `handoff.design_tokens`：把当前风格包的设计变量交给设计工具对照
  - `handoff.page_capture`：让验收类工具打开草稿页面截图、读控制台
  - `handoff.habits_sync`：生效习惯同步出去或从外部读回（如 ValiseMemo）
  - `handoff.style_pack`：把风格包（含资产）交给工具二次加工
- **新增 MCP 工具**：`set_tool_handoff {tool_id, allow}`（每个工具一个总开关，关掉后接口表显示「已暂停转交」）；`register_custom_tool {name, id, category, price_note, jobs[], prompt}`，沿用「只存名称与关键词，禁止密钥」的校验；`rescan_tools` 复用现有本机检测。

### P0-6：个人配置导出包（含风格资产）

- **勾选风格库 → 导出 `.zip`**：`profile.json`（`schema: maus.portable_profile.v2`）+ `styles/<id>/style.json`、`tokens.css`、预览图与模板片段等资产；**不勾风格库 → 只导出 `profile.json` 文本**，并允许复制粘贴。
- **新增 MCP 工具** `export_profile {include: ['habits','styles','tools']}` 返回文件路径（zip 写在用户选择位置或 `~/.maus/exports/`）；`import_profile {path | text}` 先返回差异预览，`apply_import {token}` 才真正合并。
- **导入安全**：拒绝 zip 内绝对路径与 `..`；单文件与总解压大小设上限；只接受白名单扩展名（json / css / svg / png / jpg / webp / html / md）；同名风格默认保留本机版本。
- 兼容读取 `maus.portable_profile.v1` 纯 JSON。

### P0-7：草稿流转、批注篮子与发回对话通道（v8 小样新增）

- **草稿状态**：`review`（待审）→ `ready`（已通过，待开发）→ `sent`（已发去开发），另有 `archived`（归档）。新增 `set_draft_status {draft_id, status}`，支持撤销（`ready`/`archived` 可退回 `review`）。`build_state` 的 `canvas_summary` 分别给出 `review[]`、`ready[]` 的数量与列表；总览只展示 `review`，`ready` 以「待拍板事项」中的一条和草稿卡角上的「待开发 N」入口出现。
- **通过 ≠ 立刻开发**：`ready` 只是放进待开发区，用户可以稍后一份份或一起发去开发；发出时生成「[MAUS Studio 方案已通过]」消息。
- **批注篮子**：批注不再按页面单独提交。新增 `list_pending_annotations {workspace}`，跨该项目所有 `review` 草稿汇总未发送批注；`send_annotations {draft_ids?}` 一次打包全部，消息按页面分组；发送成功后批注标记 `sent: true`，不再出现在画面上。
- **发回对话通道**：新增能力位 `capabilities.inject_message: boolean`。宿主 harness 提供消息注入钩子时，`send_annotations`、方案发去开发、风格抽卡、工具「现在用」都直接把文本注入当前对话；没有钩子时返回文本，前端复制到剪贴板并提示「已复制，粘到对话里发送」。
- **工具抽屉**：工具台改为应用中心，单个工具的详情、转交开关、所接接口都在抽屉里；新增 `disconnect_tool {tool_id}`。

### P0-8：工具登记走提示词、术语转换偏好（v9 小样新增）

- **登记自用工具不再手填配置**：Studio 只收集显示名称、调用名（`[a-z0-9-]+`）、调用方式（MCP / 命令行 / Skill / 网页 API / 不确定）、官网或仓库，以及可选的类别、收费、能接的活、快捷指令、是否需要登录或密钥、补充说明、用户自写的 JSON。前端把这些拼成一段「请用 /maus-tools 接入」的提示词，经 `inject_message` 发进对话（没有钩子时复制到剪贴板）。工具先以 `pending: true` 进入工具台，显示「接入中」；`/maus-tools` 接好后调用 `register_tool {id, …, handoff: true}` 把它转为已接入。自写 JSON 只做格式校验，交给助手审核后再写入，Studio 不直接落盘。
- **意图转译（`prefs.json` 新增 `reframe`）**：`{"on": false, "when": "asked|low|vague|always", "depth": "term|why|near", "show": "tail|confirm", "skip_learned": true, "tips": true}`。`when` 四档逐级包含：`asked` 对话里不主动转译，只在用户问「这个怎么说来着」时解释，其余静默记进术语本，需要确认意图时直接用标准说法提问但不展开；`low` 同一说法入库后又被大白话提到 3 次，主动解释一次；`vague` 描述含糊、需要确认意图时顺带讲术语和原理；`always` 每个新需求都转译。`depth` 控制讲多深，`show=tail` 附在回复末尾、`confirm` 先停下确认。灵感来自 pstack 的 `/reframe`。
  - 2026-12-24 起以 `{"on", "show": "hidden|line|confirm"}` 为准：转述给模型自己用，不再教用户术语；`when`、`depth`、术语本和小贴士均不做。
- **术语本**：新增 `<config>/terms.json`，条目为 `{said, term, why, first_seen, mentions, learned}`。同一术语讲过 3 次或用户自己用对了即标记 `learned`，`skip_learned` 打开时之后只写名字。`build_state` 回传条目数和已掌握数；术语本只在本机。
- **总览小贴士（`reframe.tips`，新安装默认 `true`）**：每天最多挑一条未掌握的条目，在已有的评审或交接流程里顺手生成，不单独调用模型。意图转译关闭时，小贴士带「试试意图转译」入口；开启后只显示最近记下的词。`tips=false` 时不挑选、不记录、不消耗任何 token；如果意图转译也关着，术语本完全停止更新。
- **习惯分前端与后端**：习惯记录新增 `kind: "fe" | "eng"`，与已有的 `scope: "global" | "project"` 正交，Studio 同时展示两者：采纳待选时可切换范围，项目习惯可「升为全局」（调用 `app_promote_project_habit`）。`fe` 习惯注入前端设计与实现流程；`eng` 习惯微调检查、评审与交付流程（如汇报前先自检、提交信息语言）。`record_engineering_habit` 观察时由助手判定类别，用户可以在 Studio 里改。
- **评审记录分两类**：`build_state` 的评审按 `track: "fe" | "eng"` 分别给出，每轮包含 `score, date, summary, dims[{name, score}], good[], gaps[{severity, text, location}], diff`。前端体验来自真实浏览器截图盲审，工程审计来自独立评审（安全、模块边界、范围与产品判断、测试证据、规则体积）。这是后端在 Studio 里的主要展示位置。
- **抽卡准备区**（待讨论，先不实现）：风格选好后进入准备区补充动效偏好、MAYA 比例等配置，再发起抽卡，需要新的准备区数据结构。

### P1-0：界面动效偏好

- 偏好 `ui_motion: 'full' | 'off'` 存在用户级 prefs（与 `lang` 同文件）；`off` 时前端只保留淡入淡出，粒子、弹跳与位移全部关闭。系统「减少动态效果」打开时前端同样按 `off` 处理，但不改写这个偏好。

---

### P1-1：独立浏览器全屏画板模式（突破侧边栏宽度限制）

当用户在 IDE 窄侧边栏里批注不便时，后端提供轻量本地预览服务支持一键弹出浏览器完整页面：

- **本地服务**：仅绑定 `127.0.0.1` 随机空闲端口，启动时生成一次性 `session_token` 防跨站访问。
- **路由复用**：直接托管同一份 `studio.html` 与 `/api/studio`（转发到现有 `MausMcpServer.call_tool`）及 `/preview/<draft_id>/...`（只读沙盒静态资源，附严格 CSP 限制）。
- **前端入口**：画板右上角提供「在浏览器全屏打开 ↗」按钮，调用 MCP `open_studio_in_browser` 返回本地 URL。

---

### P1-2：后端验收与前端对接检查表

- [x] `build_state()` 返回 `project.verify_summary`、`project.canvas_summary`、`summary_counts` 且兼容旧项目（无 `.maus/canvas/` 时返回空数组，不报错）。
- [ ] `push_canvas_draft` / `save_canvas_annotations` / `submit_canvas_annotations` / `lock_canvas_draft` 具备路径穿越校验（只允许读写 `<workspace>/.maus/canvas/` 与 `.maus/frontend-pack.md`）。
- [x] 批注坐标统一采用百分比（`0~100`），确保在侧栏缩放、浏览器全屏或不同 DPI 屏幕下定位一致。
- [ ] `set_check_modules` 能正确判出预设档或 `custom`，附加模块不影响档位；`preset=custom` 缺 `modules=` 时给出警告而非回退。
- [ ] 学习方式四档与 `LEARNING_STATES` 映射一致；`silent_promote` 满 3 次自动转正、`dismiss` 后不再计数；`style_internalize_prompt` 独立生效。
- [ ] `export_profile` 勾风格库出 zip、不勾出纯 JSON；`import_profile` 拒绝路径穿越与超限包，先预览后合并。
- [ ] `set_tool_handoff` / `register_custom_tool` 拒绝疑似密钥字段。
- [x] `set_draft_status` 状态流转与撤销正确；`send_annotations` 跨页面汇总、发送后标记 `sent`；无钩子时返回文本不报错。
- [ ] `get_canvas_state` 之外的 `lock_canvas_draft`、`submit_canvas_annotations`（已由 `app_send_annotations` 取代）待前端接入时再定。
- 已实现（2026-12-10，`feat/studio-backend-api`）：`push_canvas_draft`（模型可调）与 `app_get_canvas_state` / `app_save_canvas_annotations` / `app_set_draft_status`（多选，`sent` 时返回「方案已通过」消息）/ `app_list_pending_annotations` / `app_send_annotations`（两步：先打包返回消息与 `annotation_ids`，发到对话后带同一份 id 再调用 `mark_sent: true`，只标这些）/ `app_read_draft_preview`（读时重验路径，≤2 MB，HTML 返回文本、图片返回 data URL）；`build_state` 新增 `project.verify_summary`（读 `artifacts/verify-report.json`，其次 `.maus/verify-report.json`）、`project.review_history`（`.maus/review-history.json` 最近 5 轮）、`project.canvas_summary`、`summary_counts`、`capabilities.inject_message=false`。预览文件只接受项目目录内、非符号链接、非隐藏目录下的 html/图片文件；`sent`/`archived` 草稿重推须换 id，重推会清掉旧版未发送批注。前端约定：图片只用 `<img>` 显示，HTML 只放进 `sandbox` iframe 且不给 `allow-same-origin`；三个改写工具都带 `expected_conversation_id`。
- [ ] 同步补充单元测试与 `tests/guardrail-selftest/run.sh` 回归验证。

### P0-9 抽卡准备台（2026-12-10 定）
- 抽卡记录 `draws/<draw_id>.json`：`{target{page, viewport, cta, copy}, slots[{mode: single|blend, styles[], assign: layer|page, map{}}], maya: 0-100, axes[5], motion{level, feel}, avoid{prefs{id: bool}, derived{id: bool}, clash{id: rule|style}}, count, fidelity: gray|color, image: bool}`。
- `start_draw {draw}`：服务端用同一套模板生成说明书（与准备台右侧显示一致），经对话钩子发出，没有钩子时复制；草稿记录新增 `draw_id`、`slot`、`concept`（`maya > 50`）。
- `build_state` 回传准备台的预填数据：第 1 层底线清单（只读）、第 2 层偏好（已采纳的前端习惯 + 评审欠缺项里出现 ≥ 2 次的，带出现次数和与风格的冲突表）、第 3 层上次推导结果。
- 新技能「从架构推导设计约束」（`derive_constraints {workspace, page}`）：读规格与接口，产出 `{rule, reason}` 列表，回写到抽卡记录；只在用户点「重新推导」或首次打开准备台时运行。
- 准备台未开抽的状态按项目保存，退出再进可继续；候选栏风格变化时，卡位里失效的风格自动替换。

