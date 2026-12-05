# UI Taste & Style Pack Shared Schema (`ui-taste-1`)

本文档定义个人前端品味档案与便携风格包的本地持久化数据结构，作为当前命令行工具（`skills/make-a-useful-slop/tools/ui_taste.py`）与后续 **MCP App UI 配置面板** 的唯一共享契约。

## 1. 存储根目录

- 默认路径：`${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/ui-taste/`
- 结构：
  - `profile.json`：全局默认倾向与个人偏好/忌口
  - `packs/<pack-id>/manifest.json` + `theme.css`：已收藏或抽取的命名风格包

## 2. `profile.json`（Schema: `ui-taste-1`）

| 字段 | 类型 | 说明 |
| :--- | :--- | :--- |
| `schema` | `string` | 固定 `"ui-taste-1"` |
| `default_mode` | `"standard" \| "creative"` | 默认推荐档位（工具类项目仍受品类克制规则优先约束） |
| `whitespace_pref` | `"airy" \| "balanced" \| "dense"` | 留白密度偏好 |
| `liked_traits` | `string[]` | 积累的偏好特征（去重保序） |
| `disliked_traits` | `string[]` | 积累的忌口特征（去重保序） |
| `copy_voice` | `string` | 一句话界面文案语气锚点 |
| `updated_at` | `string` | `YYYY-MM-DD` |

## 3. `packs/<pack-id>/manifest.json` & `theme.css`

- `pack-id` 严格匹配 `^[a-z0-9][a-z0-9-]{0,39}$`（禁止路径穿越）。
- `manifest.json` 字段：`id`、`name`、`mode`（`standard|creative`）、`layout_archetype`、`plain_summary`、`copy_voice`、`anti_slop`（`string[]`）、`css_file`（固定 `"theme.css"`）、`saved_at` / `imported_at`。
- `theme.css`：必须仅含纯 CSS 自定义属性（`:root` 与可选 `[data-theme="dark"]`），**严禁包含 `http://` 或 `https://` 外部资源链接**。

## 4. 便携导入/导出包（Schema: `ui-pack-bundle-1`）

单文件 JSON：`{"schema": "ui-pack-bundle-1", "manifest": {...}, "theme_css": "..."}`。导入时校验 schema、slug 合法性及零外链。

## 5. 与后续 MCP App 配置面板的对接边界

- **只读与写入隔离**：MCP App 面板直接读写上述 JSON/CSS 文件；项目级订阅开关仍由 `.guardrails/profile` 与 `docs/spec/03-frontend-pack.md` 管理，不写回 `ui-taste/`。
- **不存敏感信息**：`ui-taste/` 禁止写入项目密钥、业务逻辑或未脱敏的业务数据。
