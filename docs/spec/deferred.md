<!-- COLD-STORAGE: DO NOT LOAD UNLESS HUMAN EXPLICITLY ASKS -->
# Deferred Ideas (MakeAUsefulSlop)

- **Frontend Aesthetic Workflow & Reusable Style Preset Library (`ui` / `design` module)**:
  - Keep a lean default starter set of classic UI design presets (low token footprint), with optional expandable style packs downloadable from an official repository.
  - Let users lock semantic visual tokens (palette for both light/dark themes, typography, spacing, border radius, and anti-slop blacklists) before coding UI, backed by deterministic CSS/token checks and 4-point real-viewport visual evidence (visual hierarchy, zero overflow/alignment, light+dark theme contrast, empty/long-text/error state screenshots).
  - **Guided Aesthetic Discovery (No More "Gacha")**: Before generating any UI, actively interview/guide the user (showing concrete style directions, contrast examples, or lightweight visual options) so they arrive at a visual direction they genuinely like instead of rolling the dice on generic model defaults.
  - Support one-click extraction of a user's satisfied project UI style into a personal reusable design preset for future projects, and later allow community/master designers to share open-source style presets.

## 前端工作流首版后置项（2026-12-05）
- 个人视觉模板一键反抽（`~/.config/make-a-useful-slop/ui-presets/<name>/`）与社区分享格式。
- 外部参考网站筛选抓取与指标提取。
- 全局个性化与项目配置面板（MCP App UI）。
