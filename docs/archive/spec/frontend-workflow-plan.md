<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Frontend Workflow Architecture & Development Plan

## 0. 已确认的首版范围与体检决策（2026-12-05）

- **模块粒度**：采用单一可选模块 `ui`（任何套餐都不默认开启；开局检测到前端代码时推荐开启，未订阅项目零额外上下文与检查开销）。
- **预算隔离**：前端按阶段拆为 `procedures/frontend.md`（`<=60 行 / <=1800 tokens`，负责立项定调、契约与交付衔接）与写页面代码时才加载的 `procedures/frontend-craft.md`（`<=120 行 / <=2600 tokens`，负责视觉与现代 CSS 工艺准则）；常驻 `SKILL.md` 及其他通用流程上限不变，静态预设（`templates/ui-presets/`）与脚本（`skills/make-a-useful-slop/tools/`）仍外置。
- **首版最小闭环**：立项视觉契约 `docs/spec/03-frontend-pack.md` + 4 套一体化骨架风格包（`templates/ui-presets/`，含骨架蓝图、留白/折叠配额、CSS 变量与语气锚点）+ 异构骨架对比画板 `artifacts/artboard.html` + 本地个人品味库 `tools/ui_taste.py`（支持偏好轻记录与风格包收藏复用）+ 提交门禁静态扫描与 `verify.sh` 浏览器实测（`artifacts/ui-verify.json`，保持 `.guardrails/verify-report.schema.json` `0.5` 向后兼容）+ 零 token 脚本拼图审计页（含平铺拥挤与界面文案去 AI 味审稿）。
- **延后项（已入搁置清单）**：外部参考网站筛选抓取、全局个性化与项目配置面板（MCP App UI，底层将直接复用 `ui_taste.py` 读写的数据格式）。

## 1. 背景与核心目标

当前前端 AI 开发普遍存在两类失效模式：

1. **无约束时的抽卡**：开发者难以用自然语言准确表达视觉意向，AI 无法对齐预期。
2. **强约束下的均值回归**：仅依赖 Linter、Design Token 和组件白名单只能消灭交互 Bug，却会让模型收缩到统计学最安全的平庸模板（默认灰底、居中卡片、通用渐变、缺乏张力），且多模态模型本身缺乏“无聊感”，无法自发识别平庸。

本计划的目标是在不破坏 `make-a-useful-slop`（MAUS）现有后端确定性工程体系与模块订阅边界的前提下，引入一套**可度量、防漂移、人机职责清晰、支持风格沉淀复用**的前端工作流：

- **工程硬伤自动拦截**：静态规则留守 `.guardrails/commit-gate.sh`，运行时浏览器检测并入 `.guardrails/verify.sh`，不消耗人类注意力。
- **主观审美与反平庸交由人机协同**：通过结构化契约、可控预设/参考图锚点、合并后的只读视角审计与单文件可视化 HTML 画板（`artboard.html` / `audit-board.html`），降低沟通摩擦与审阅疲劳。

## 2. 业界参考与借鉴（开坑前调研结论）

1. **反平庸与品味量化（Anthropic `frontend-design` / `taste-skill` / `Impeccable`）**
   - 用少量显式参数替代模糊形容词（如参考 `taste-skill` 的三维拨盘：`Visual Density` 信息密度、`Design Variance` 对称/破格张力、`Motion Intensity` 动效克制度，外加一个“用户最容易记住该界面的哪一处识别点”）。
   - 明确列出“AI 味黑名单”（如无端紫蓝渐变、无意义三列圆角图标卡、全大写胶囊标签、过度玻璃拟态、默认字号层级扁平），并用 OKLCH / 60-30-10 主辅点缀比例锁住色彩层级。
2. **视觉切片定调（Claude Code `/design` 思路）**
   - 写业务代码前先输出可直观比对的视觉画板切片，锁定方向和关键组件形态后再进入工程实现，避免大面积写完后推翻重来。
3. **可移植样式预设与静态防漂移（W3C DTCG / CSS Variables + Tailwind v4 / ESLint / Stylelint）**
   - 样式基底采用标准 CSS 变量（`theme-preset.css`，可选附带 W3C DTCG `$type/$value` 描述或 shadcn `registry:style` 兼容结构），同时支持深浅双主题与跨框架复用。
   - 借助 Tailwind v4 `@theme { --color-*: initial; }` 清空默认杂色，配合 `eslint-plugin-tailwindcss` / `oxlint` 的 `no-arbitrary-value` 规则及 `stylelint-plugin-tailwindcss`，在静态 lint 阶段拦截魔法值和未定义色值。
4. **Playwright + `@axe-core/playwright` 稳定性实践**
   - 优先针对构建产物或稳定预览服务运行，测试时全局注入关闭过渡动画样式以消除截图/重排抖动。
   - **分级阻断**：仅对 `critical` 与 `serious` 级 WCAG 违规自动阻断，`minor`/`moderate` 作为提示输出，避免过度敏感逼迫开发者关闭门禁。

## 3. 架构映射（与现有 MAUS 仓库对齐）

前端工作流严格遵守 MAUS 现有的 **模块按需订阅 + Token 预算隔离** 原则，不污染核心必读规则与纯后端仓库：

| **层级** | **现有 MAUS 机制** | **前端扩展方案** | **拦截 / 流转策略** |
| :--- | :--- | :--- | :--- |
| **订阅与预算隔离** | `.guardrails/profile` (`MODULES_KNOWN`) + `.guardrails/prompt-budget` | 新增显式可选模块（如 `ui:lite` / `ui:full`）；指南独立放入 `procedures/frontend.md` | **未订阅不加载、不执行**；`onboarding` 检测到前端代码时推荐开启 |
| **契约与预设层** | `docs/spec/01-scope.md`、`docs/spec/02-arch.md` | 新增 `docs/spec/03-frontend-pack.md` + 预设库（随包附带 3–4 套经典预设，个人沉淀存用户配置目录） | 立项生成或复用模板；允许随时重新触发覆盖，也支持满意后反向抽成个人模板 |
| **极速提交门禁** | `.guardrails/commit-gate.sh` | 仅追加**静态极速检查**：Token 漂移/硬编码色值扫描（带 SVG/第三方豁免） | **毫秒级执行，禁止放进 Playwright / dev server** |
| **交付前验证门禁** | `.guardrails/verify.sh` + `docs/spec/verify-playbook.md` | 基于项目 `verify-playbook.md` 启动预览服务，执行 Playwright 无头渲染、溢出、`axe-core`；结果汇总进 `lint_exit`/`test_exit`，明细写 `artifacts/ui-verify.json` | 保持 `.guardrails/verify-report.schema.json` `0.5` 向后兼容（除非整体升 `0.6`）；硬伤自动打回开发 Agent |
| **审美审计层** | `procedures/slop-audit.md`（5 条 UX 检查，含真实视口首屏检查） | 仅在 `ui` 订阅且 `verify.sh` 全绿后，由只读审查流程**合并复审**同一批截图做风格漂移检测（不再另起第三波独立 Agent） | **禁止接入 `commit-gate.sh`**；客观 UX 阻塞项由 AI 自修，主观风格漂移输出 `audit-board.html` 交用户裁决 |
| **交互层 (HITL)** | 终端问答 / 宿主原生选择器 | 自包含本地 HTML 画板（`artboard.html` / `audit-board.html`）；在支持的客户端可与 UI 面板互补 | 浏览器双击直开对比，终端短指令 `[A]/[B]/[C]` 拍板 |

## 4. 核心模块规格

### 模块 A：反抽卡引导、前端套餐与风格沉淀（`docs/spec/03-frontend-pack.md`）

负责在写页面代码前，用**主动引导（Guided Aesthetic Discovery，告别抽卡）**替代“让模型猜风格”和“让用户背术语”。提供 **三条平级入口**，不把本地参考和预设当成失败后的降级备胎：

1. **从预设套餐起步**：默认只带 3–4 套轻量经典风格基底（保持低 Token 占用）；官方仓库可按需扩展下载更多风格包，也支持直接选用用户自己沉淀的个人模板。
2. **从参考截图起步**：用户直接粘贴 1–2 张满意的参考图，提取网格密度、主辅点缀色占比与排版特征。
3. **主动引导访谈（No More "Gacha"）+ 精选检索**：当用户只有模糊感觉时，AI 主动通过大白话对比问答与具象方向对照（隐藏底层术语，只问直觉感受与取舍，结合 `artboard.html` 轻量选项），帮用户收敛出真正喜欢的方向；若需外部检索，过滤带登录墙/水印图库和 SEO 聚合站，优先可交互线上产品与开源设计系统，并结构化提取视觉指标而非只丢 URL。

- **契约落盘结构（`03-frontend-pack.md` 必填项，控制在精简行数内）**：
  1. `Aesthetic Dials & Memorability`：密度/张力/动效 3 项定调拨盘（AI 内部契约参数，向用户提问时翻译为大白话与直观对比）+ 1 句核心视觉记忆点。
  2. `Reference / Preset Anchor`：选用的预设 ID、参考图要点或检索源提取出的硬指标。
  3. `Token Boundaries`：深浅双主题语义视觉令牌基底（Palette / Typography / Spacing / Border Radius）及 Tailwind/样式禁令边界。
  4. `Anti-Slop List`：针对当前项目明确禁用的平庸套路。
  5. `Controlled Tension (80/20 Rule)`：80% 严格收敛区域 + **仅允许打破常规的 1–2 个具体区域**（如首屏版式比例、核心数据隐喻）。
- **满意风格一键沉淀与社区分享**：
  - 项目验收满意后，支持一键把当前 `Token Boundaries`（CSS 变量/主题参数）+ `Aesthetic Dials` + `Anti-Slop List` + 典型结构骨架提取保存到用户本地偏好目录（如 `~/.config/make-a-useful-slop/ui-presets/<name>/`），下次开新项目直接选用；格式保持标准便携，后续支持社区/设计师开源分享风格方案。

### 模块 B：可视化 HITL 交互画板（`artboard.html` & `audit-board.html`）

统一生成**离线自包含单文件 HTML**（不依赖在线字体 CDN 或外链本地图片路径，截图做轻量压缩并内嵌）：

- **立项定调画板（`artboard.html`）**：
  - 读取 `01-scope.md` 的真实业务领域与核心状态，**严禁在拍板前编写业务页面源码**。
  - 仅渲染 2–3 个**差异显著的小型视觉切片/关键组件样本**（如导航 + 1 组核心信息卡片 + 表单/状态条），避免定调阶段过度写代码浪费 Token。
  - 用户浏览后通过短指令选择方向或微调，确认后写入 `03-frontend-pack.md`。
- **审计裁决画板（`audit-board.html`）**：
  - 左侧展示 `03-frontend-pack.md` 关键锚点与预设拨盘，右侧展示经无头浏览器采集的真实截图（含深浅主题/关键交互态），并在图上直接用红框标注发生漂移或平庸化的 2–3 个具体区域。
  - 底部收敛为不超过 3 个短选项：`[A] 保持现状` / `[B] 按标注修正` / `[C] 重新触发前端套餐`。

### 模块 C：确定性前端硬门禁（`commit-gate.sh` + `verify.sh` 分层）

- **静态快检（接入 `commit-gate.sh` 与 `verify.sh`）**：
  - 扫描改动中的样式文件与模板，拦截超出 `Token Boundaries` 的硬编码色值（`#hex`/`rgb()`）与 Tailwind 魔法任意值（`bg-[#...]`, `w-[...px]`）。
  - 必须支持显式白名单/豁免（如 SVG 图标内部路径、微弱阴影透明度 `rgba()`、图表库配置与已批准注释）。
- **运行时检查与 4 点真实视口证据（仅在 `verify.sh` 中按 `verify-playbook.md` 触发）**：
  - 由各项目 `docs/spec/verify-playbook.md` 声明稳定启动命令与就绪端口探测（优先构建后预览），测试时禁用 CSS 动画过渡，校验 Console Error / 未捕获异常 / 资源 404，并采集 **4 类真实视口实拍证据**：
    1. **视觉层级与首屏聚焦**（`1440px` 桌面端主操作与结构层级）；
    2. **零溢出与对齐**（桌面端 `1440px` + 移动端 `390px` 无横向滚动条与错位遮挡）；
    3. **深浅双主题对比度**（Light / Dark 主题截图，并跑 `@axe-core/playwright`，仅阻断 `critical` 与 `serious`）；
    4. **极端与错误态截图**（空状态 Empty、超长文本 Long Text、表单/交互报错态 Error State 实拍）。
  - 明细写入 `artifacts/ui-verify.json` 与截图文件，只将综合退出码汇入 `artifacts/verify-report.json`，**不破坏现有 `0.5` schema**。

### 模块 D：合并视角的无上下文审美审计（复用 `slop-audit.md` 只读审查员）

仅在订阅了 `ui` 模块且 `verify.sh` 全绿后进入，避免在同一批截图上重复拉起第三波审查 Agent：

- **上下文隔离**：只读审查员继续严格隔离开发对话过程，前端部分只读取 `01-scope.md`、`03-frontend-pack.md` 与本次真实截图。
- **职责清分**：
  - `slop-audit.md` 原有的 5 条 UX 硬缺陷（包括真视口首屏核心动作被挤出折叠线、报错不清、缺撤销编辑）按原有逻辑由 AI 自修；
  - 本模块额外负责**风格漂移与防平庸检查**：是否滑回默认模板、是否触发 `Anti-Slop List`、约定的 `Controlled Tension` 破格区域是否被磨平。
- **输出策略**：禁止在风格判断上死循环自动打回，必须生成 `audit-board.html` 交由用户做最终裁决。

## 5. 分阶段实施计划（Milestones）

- **Phase 1：模块契约、引导与预设基底**
  - 在 `.guardrails/lib.sh` 规划可选模块位与 `procedures/frontend.md`（独立控制字数/Token 预算）。
  - 定义 `docs/spec/03-frontend-pack.md` 模板、3–4 套轻量默认 CSS 变量预设（预留官方扩展仓库与个人目录路径）、三入口与主动引导问答剧本（大白话，不抛专业术语），以及“个人模板一键提取”规范。
  - **验收标准**：给定一个 `01-scope.md`，3 轮以内完成定调并产出合法 `03-frontend-pack.md`；未订阅 `ui` 的纯后端/Light 项目增加零额外上下文。
- **Phase 2：可视化 HTML 画板原型（HITL 验证）**
  - 打通 `artboard.html`（轻量切片多方向对比）与 `audit-board.html`（锚点 vs 压缩内嵌截图 + 红框标注）的生成格式与跨浏览器自包含检查。
  - **验收标准**：断网双击本地 HTML 可完整渲染，图片不裂、交互选项清晰，确认反馈收敛为单次短指令。
- **Phase 3：确定性硬门禁接入 `.guardrails/`**
  - 实现静态 Token 漂移扫描并支持豁免白名单，接入 `commit-gate.sh` 与 `verify.sh`。
  - 扩展 `verify-forge.md` 与 `verify.sh` 的前端分支：按 `verify-playbook.md` 启停预览服务、运行 Playwright 溢出/报错/截图采集与分级 `axe-core`，输出 `artifacts/ui-verify.json` 并保持 `verify-report.schema.json` `0.5` 兼容（以及通过现有全部 `tests/guardrail-selftest/`）。
  - **验收标准**：故意注入硬编码颜色、横向溢出、404 资源或 `serious` 对比度错误时，`verify.sh` 100% 拦截且定位精准；静态提交门禁不拖慢日常提交。
- **Phase 4：合并只读审美审计与专用前端 Benchmark 验证**
  - 打通 `verify.sh` -> 只读审查（UX + 风格漂移）-> `audit-board.html` -> 用户裁决闭环。
  - 在 `benchmarks/` 新建独立的前端任务样本与评测脚本（不混用面向后端 CLI 的 `bench-w3`），对比 Raw Agent 与接入本工作流后的 Token 漂移率、客观硬伤率与人工返工轮次。

## 6. 风险与熔断机制

1. **审美评价波动与修改死循环**
   - **熔断**：审美漂移结论不具备自动打回提交的权力；即使用户在 `audit-board.html` 选择 `[B] 按标注修正`，同一页面最多允许 2 轮视觉修正，超限后强制收敛或提示重选套餐。
2. **Playwright / 无头环境缺失或服务启动差异**
   - **降级**：运行环境缺浏览器依赖时，静态门禁仍正常工作，运行时分支在 `verify-output.log` 与 `ui-verify.json` 明确记录环境缺失项而非虚假通过。
3. **前端规则污染纯后端或轻量原型项目**
   - **隔离**：未在 `.guardrails/profile` 显式开启 `ui` 模块时，`SKILL.md` 与 `.guardrails/` 不加载前端指南、不要求 Playwright 环境，确保纯 Go/Python/CLI 及 Light 模式项目零额外开销。
