# UI Taste & Style Dossier Shared Schema (`ui-taste-1`)

本文档定义个人前端品味档案与便携风格档案包（Style Dossier）的本地持久化数据结构，作为当前命令行工具（`skills/make-a-useful-slop/tools/ui_taste.py`）与 **MAUS Studio（MCP App UI 配置面板）** 的唯一共享契约。

## 1. 存储根目录

- 默认路径：`${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/ui-taste/`
- 结构：
  - `profile.json`：全局默认倾向、工作室界面基调与个人偏好/忌口
  - `packs/<pack-id>/`：已收藏、抽取或导入的命名风格档案包（4 件套）

## 2. `profile.json`（Schema: `ui-taste-1`）

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `schema` | `string` | 固定 `"ui-taste-1"` |
| `default_mode` | `"standard" \| "creative"` | 默认推荐档位（工具类项目仍受品类克制规则优先约束） |
| `whitespace_pref` | `"airy" \| "balanced" \| "dense"` | 留白密度偏好 |
| `studio_skin` | `"mineral" \| "atelier" \| "kinetic" \| "editorial" \| "workbench"` | MAUS Studio 基本主题皮肤（默认 `"mineral"`） |
| `liked_traits` | `string[]` | 积累的偏好特征（去重保序） |
| `disliked_traits` | `string[]` | 积累的忌口特征（去重保序） |
| `copy_voice` | `string` | 一句话界面文案语气锚点 |
| `updated_at` | `string` | `YYYY-MM-DD` |

## 3. `packs/<pack-id>/` 风格档案 4 件套

- `pack-id` 严格匹配 `^[a-z0-9][a-z0-9-]{0,39}$`（禁止路径穿越）。
- **1) `manifest.json`**：
  - 基础字段：`id`、`name`、`mode`（`standard|creative`）、`layout_archetype`、`plain_summary`、`copy_voice`、`anti_slop`（`string[]`）、`css_file`（固定 `"theme.css"`）、`saved_at` / `imported_at`。
  - 分类标签与适用边界：
    - `tags`: `{"category": string[], "surface": string[], "vibe": string[]}`（如 `category`: `workbench` / `ledger` / `reading` / `landing` / `portfolio` / `experimental`；`surface`: `desktop-wide` / `side-pane-390` / `mobile`）
    - `not_for`: `string[]`（明确不适用的品类说明，防止错配）
    - `source_ref`: `string`（可选，原始参考地址或来源说明）
    - `design_file`: `"DESIGN.md"`（存在 `DESIGN.md` 时声明）
    - `specimen_file`: `"specimen.html"`（存在 `specimen.html` 时声明）
- **2) `DESIGN.md`**（结构化拆解说明书，禁止空洞形容词）：
  - 必须包含且可匹配以下 6 个核心章节标题：`Category Fit`、`Spatial`（空间与网格比例）、`Typography`（排版阶梯）、`Color`（色彩面积配比与材质）、`Component Grammar`（组件语法与禁用套路）、`Signature Anchors`（辨识度锚点）。
- **3) `theme.css`**：
  - 必须仅含纯 CSS 自定义属性（`:root` 与可选 `[data-theme="dark"]`），通过 WCAG 对比度基线校验，**严禁包含 `http://`、`https://` 外链或 `</style>` / `<script>` 标签**。
- **4) `specimen.html`**（自包含活页标本 Artifact）：
  - 严格按 `DESIGN.md` 与 `theme.css` 独立渲染典型排版、色块比例与组件样本的纯静态 HTML+CSS 页。
  - 安全硬约束：**严禁包含 `<script`、`on*=` 内联事件、`javascript:` 协议、`<iframe>`/`<object>`/`<embed>` 或任何 `http://`/`https://` 外部请求**（展示时放在 `sandbox=""` 隔离容器中）。

## 4. 便携导入/导出包（Schema: `ui-pack-bundle-1`）

单文件 JSON：`{"schema": "ui-pack-bundle-1", "manifest": {...}, "theme_css": "...", "design_md"?: "...", "specimen_html"?: "..."}`。`design_md` 与 `specimen_html` 为可选向后兼容字段；导入时同步校验 schema、slug 合法性、零外链及 `specimen_html` 纯静态无脚本安全约束。

## 5. 与 MAUS Studio 配置面板的对接边界

- **只读与写入隔离**：MAUS Studio 面板直接读写上述 JSON/CSS/MD/HTML 文件；项目级订阅开关仍由 `.guardrails/profile` 与 `docs/spec/03-frontend-pack.md` 管理，不写回 `ui-taste/`，且严禁在面板内修改已启用严格防篡改保护的项目。
- **不存敏感信息**：`ui-taste/` 禁止写入项目密钥、业务逻辑或未脱敏的业务数据。
