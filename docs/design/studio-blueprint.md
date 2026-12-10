# MAUS Studio Blueprint (`0.8.0-beta`)

> Contract & architecture blueprint for MAUS Studio before Phase 2/3 code changes. Visual DNA: `03-beta-v2-creative` (`kinetic-poster` ink-on-paper material tokens) paired with page-matched layout archetypes and a 3-layer MIT Axiomatic Design frontend split.

---

## 1. Product Positioning: The 3-Module MAUS Model

MAUS operates as a harness-embedded control layer organized into three complementary parts:
1. **Backend Guardrails**: delivery checks, MIT independence / structure check (`structure_check.py`), secret scanning & security gates, and tamper-evident sealing (`reseal.sh` / `manifest.sha256`).
2. **Frontend Craft (`ui`)**: 4-piece style dossiers (`manifest.json` + `DESIGN.md` + `theme.css` + `specimen.html`), isolated multi-draft generation (`ui_artboard.py`), WCAG contrast & static checks, and real-browser verification.
3. **Interaction & Experience (MAUS Studio)**: the human control center inside the host IDE/CLI that governs **how the agent communicates with the user (`prefs.json`)**, **which rejection & rework habits the orchestrator must self-check before reporting (`habits.json`)**, **which visual style dossiers exist (`ui-taste`)**, **which external tools are connected or plugged in (`design-tools.json` + `custom-tools.json`)**, and **which project rules are active (`.guardrails/profile`)**.

---

## 2. Complete Page-by-Page UI Inventory (6 Views, Zero Placeholder Filler)

Shared visual material across all views comes from [03-frontend-pack.md](file:///Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/docs/spec/03-frontend-pack.md): warm unbleached paper `#f6f4ec` / ink `#141413` / vermilion `#d9381e` in Light mode; charcoal `#111110` / paper `#f6f4ec` / electric chartreuse `#c8f135` in Dark mode; `0px` corners; `4px 4px 0` hard shadows reserved for Welcome Bento tiles and Specimen heroes, stepping down to `0` or `2px 2px 0` in dense forms, rule rows, and `<= 480px` panes.

### View 1: 总览入口 (`welcome`) — Functional Bento Hub
- **Layout Archetype**: Asymmetric functional navigation Bento grid (utility-first, no hero fluff or fake KPIs).
- **Exact Tiles & Real Data Bindings**:
  - **Tile A · 当前项目状态（2×2 主格）**: Displays `project.workspace_path`, package preset (`medium`/`heavy`), sealed/editable status badge, module counts split by Backend / Frontend / Interaction, and presence of `docs/design/brief.md` & `docs/spec/03-frontend-pack.md`. Actions: reload workspace path, jump straight to `project` rules.
  - **Tile B · 视觉风格库速览（2×1 中格）**: Active Studio kit/skin name, total built-in + personal dossiers, breakdown by category (`workbench`/`ledger`/`reading`/`landing`), 3–4 clickable color-chip previews. Action: jump to `styles` or quick-open selected dossier.
  - **Tile C · 交互与打回习惯（1×1 中格）**: Current `prefs.json` summary (`report` tier, `ask` mode, `lang`), active `habits.json` self-check rule count, top 1 enabled rejection rule line. Action: jump to `interaction`.
  - **Tile D · 外接工具雷达（1×1 窄格）**: Live status chips from built-in catalog + `custom-tools.json` + probe results (e.g., `Figma MCP · Full`, `Browser`). Action: jump to `tools`.
  - **Tile E · 快捷切换工具条（2×1 底条）**: Light/Dark toggle, active UI Kit switcher (`kinetic-bento` + legacy palette skins), and standalone preview status indicator.
- **Wide (`1200px`) vs. Narrow (`390px`)**: `1200px` renders a 4-column asymmetric Bento grid (`Tile A` spans 2×2 left; `B/C/D/E` pack right); `390px` collapses to a 1-column priority stack (`Tile A` project status + sticky top nav tabs visible on screen 1; `4px` shadows step down to `2px`).
- **Empty / Locked / Error States**: Unloaded workspace prompts a workspace path input without blocking Welcome navigation; sealed repos show an ink-bordered lock chip on Tile A.

### View 2: 风格库 (`styles`) — Curated Gallery + Filter Bar + Sticky Draft Launcher
- **Layout Archetype**: Filterable 2–3 column gallery with a sticky bottom/top multi-draft action bar.
- **Exact Modules & Real Data Bindings**:
  - **Filter Bar**: Category chips (`全部`, `workbench`, `ledger`, `reading`, `landing`, `portfolio`, `experimental`), source chips (`全部`, `builtin`, `personal`), and search/vibe text filter.
  - **Style Cards**: Dual-mode 60-30-10 token swatch strip, `standard`/`creative` badge, category/surface tags, explicit `not_for` mismatch warning pill, WCAG contrast status badge, 4-piece readiness dots (`DESIGN.md` + `specimen.html`), multi-select checkbox for multi-drafting, and `查看幻灯片详情` action button.
  - **Multi-Draft Launcher Strip**: Selected style chips + draft count selector (`3`, `5`, or custom `1..30`, triggering a non-blocking diminishing-returns notice when `> 10`), generating a copyable/actionable isolated-drafting prompt targeting `ui_artboard.py --drafts-dir`.
  - **Folded Bundle Drawer (`Must Fold`)**: Portable `ui-pack-bundle-1` JSON Import/Export collapsed into a disclosure panel by default.
- **Wide (`1200px`) vs. Narrow (`390px`)**: `1200px` renders 3 cards per row; `390px` renders 1 full-width card per row with horizontally wrapping filter chips and sticky compact draft bar.
- **Empty / Locked / Error States**: Filter returning 0 packs offers a 1-click `清除筛选` reset; import validation failure (`UNSAFE_SPECIMEN_RE` / missing contrast) displays exact offending token/tag inline and rolls back UI state.

### View 3: 风格详情画册 (`styleDetail`) — 4-Slide Interactive Specimen Deck
- **Layout Archetype**: Single-focus showcase frame with slide pagination (`1/4`–`4/4`), Prev/Next buttons, and keyboard Left/Right support.
- **Exact 4 Slides**:
  - **Slide 1 · 色盘占比与字阶 (`Tokens & Type Scale`)**: 60-30-10 surface/ink/accent bar, full Light/Dark CSS custom-property table with computed contrast status, and live display/body/meta scale preview.
  - **Slide 2 · 工作台与表单态 (`Workbench & Controls`)**: Button hierarchy, text input, validation error banner, toggle switch, and compact tabular row rendered inside the pack's own tokens (or extracted `<section data-slide="workbench">`).
  - **Slide 3 · 展示与视觉锚点 (`Showcase & Focal Anchor`)**: Structural highlight card / asymmetric banner / spotlight band rendered in the pack's archetype (or `<section data-slide="showcase">`).
  - **Slide 4 · `390px` 窄屏与禁忌清单 (`Mobile 390px & DESIGN.md`)**: Embedded `390px`-wide sandboxed frame showing mobile stacking beside full `DESIGN.md` sections, `copy_voice`, `anti_slop` bans, `not_for` guardrails, and `source_ref`.
- **Backward Compatibility**: Legacy single-file `specimen.html` renders safely in `<iframe sandbox="" srcdoc="...">` inside the Showcase/Specimen slot, while multi-slide `specimen.html` files containing `<section data-slide="tokens|workbench|showcase|mobile">` map natively to slides 1–4.
- **Wide (`1200px`) vs. Narrow (`390px`)**: `1200px` frames the active slide + slide index rail; `390px` shows compact top `< 1/4 >` pager and full-width active slide (never stacks all 4 slides vertically).
- **Actions & Error States**: Back to Library, Preview Light/Dark toggle, Add/Remove from Draft Selection, Export Bundle, Delete Personal Pack (with inline confirmation; hidden on `builtin` packs). Untrusted specimen HTML shows safe rejection reason instead of blank frame.

### View 4: 交互与习惯 (`interaction`) — Editorial Single-Column Proof Sheet
- **Layout Archetype**: Calm Editorial reading stream (`max-width: 780px` centered column on wide screens) optimized for reading sample phrasing and defining rules.
- **Exact Sections & Real Data Bindings**:
  - **4.1 沟通与汇报风格 (`prefs.json`)**:
    - Report tier selector (`plain` 大白话 / `balanced` 均衡 / `technical` 技术向) paired with **live realistic Chinese phrasing previews** updating on hover/selection.
    - Question budget (`brief` 最多 3 问先做后对齐 / `thorough` 一次对齐再动手) and Language (`zh` / `en` / auto-cleared on manual switch).
    - Explicit guardrail notice: session-only pacing phrases (such as going-to-sleep requests) are honored in-session only and never persisted here.
  - **4.2 审美口味与文案口径 (`ui-taste/profile.json`)**: Default mode (`standard` / `creative`), whitespace preference (`compact` / `balanced` / `airy`), `copy_voice` free-text guide, and editable pill-tag editors for `liked_traits` & `disliked_traits`.
  - **4.3 打回底线与反馈习惯库 (`habits.json`, schema `maus-habits-1`)**:
    - Local XDG file: `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/habits.json`.
    - Explicit, human-auditable rule list — **NOT** an opaque behavioral tracker and **NOT** a replacement for external memory tools.
    - Schema per habit entry:
      ```json
      {
        "id": "require-real-capture",
        "trigger": "report | ui | code | scope",
        "rule": "没有附实机截图或真实命令结果，不得汇报任务完成",
        "user_phrase_hint": "例如用户说『你确定跑过了吗』",
        "action": "auto_precheck_rework",
        "enabled": true,
        "source": "manual | captured_from_rejection"
      }
      ```
    - Controls: Add habit form, enable/disable switch, delete button, 3 starter templates (`没跑真实检查先自查重做`, `禁止AI营销腔文案`, `超范围改动先汇报`), and JSON export/import.
    - Hard Boundary: `habits.json` instructs the orchestrator to catch obvious self-violations **before** presenting to the user; it **never** waives human product/security decisions or `BLOCK` gates.
- **Wide (`1200px`) vs. Narrow (`390px`)**: Single-column editorial flow narrows cleanly from `780px` to `100%` width on `390px`; sample phrasing cards stack vertically under radio buttons.

### View 5: 工具与接入中心 (`tools`) — Workbench Connectors + Open Plug-In Slot
- **Layout Archetype**: Structured 2-column Workbench cards (1 column at `<= 640px`) separated into Connected / Catalog / Plug-In sections.
- **Exact Sections & Real Data Bindings**:
  - **5.1 已连通工具（Connected & Ready）**: Renders tools matched across `design-tools.json` + user `custom-tools.json` + `probe` input (e.g., `Figma Official MCP` with verified `Full` seat note, role tag, capabilities, and **1-click copyable workflow prompts** like "用 Figma 链接提取 4 件套档案" / "核对当前 Figma 席位").
  - **5.2 官方推荐未接工具（Opt-In Catalog）**: Lists unconfigured tools (`Penpot MCP`, `Pencil.dev`, `Stitch MCP`, `shadcn/ui MCP`, `Canva MCP`, `21st.dev`) with honest pricing/quota badges, pitfall notes, official setup hints, and a copyable "请助手按官方指引帮我接入此工具" prompt (zero auto-install).
  - **5.3 自定义工具插件槽（`custom-tools.json`, schema `maus-custom-tools-1`)**:
    - Local XDG file: `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/custom-tools.json`.
    - Allows plugging in external tools MAUS hasn't cataloged natively (e.g., external memory tools like ValiseMemo, self-hosted Penpot, internal Storybook/docs MCPs) via UI form or by asking an assistant to register the descriptor:
      ```json
      {
        "schema": "maus-custom-tools-1",
        "tools": [
          {
            "id": "valise-memo",
            "name": "ValiseMemo",
            "category": "memory | design | docs | testing | other",
            "pricing": "self-hosted | free | paid",
            "probe_mcp_keywords": ["valise"],
            "probe_bins": [],
            "capabilities": ["long-term-memory"],
            "quick_prompts": ["Sync rejected review lessons into memory"],
            "onboarding_hint": "Connect MCP server and expose read/write memory tools",
            "official_url": "https://example.org"
          }
        ]
      }
      ```
    - Interactive form enforces `SLUG_RE` on `id`, valid URL checks (optional `https://`), and never stores API keys or secrets.

### View 6: 项目与门禁 (`project`) — Dense Workbench Rule Table
- **Layout Archetype**: High-clarity IDE workbench inspector (`VS Code Toolkit`-inspired state density).
- **Exact Modules & Real Data Bindings**:
  - **Workspace Selector Bar**: Editable `workspace_path` input + Load/Refresh button + package summary chip.
  - **Sealed Project Guard Banner**: When `sealed === true` (strict/heavy preset, non-empty `high_risk_paths`, or `.guardrails/manifest.sha256` present/symlink), displays explicit `seal_reason` and disables all module toggles cleanly (backend MCP server also rejects writes with `-32010` / sealed error).
  - **Categorized Module Rows**: Grouped under **前端与体验 (`ui`)**, **后端工程门禁 (`delivery`, `review`, `structure`, `security:light`, `security:full`)**, and **提示词约束 (`prompt`)** — each row shows explicit status badge (`已启用 / 未启用 / 随套餐内置 / 已封存只读`), plain-language impact description, dependency link (e.g., `security:full` requires `review`), and immediate optimistic toggle with rollback on server rejection.
  - **Project Design Artifacts Inspector**: Shows presence & extracted summary of `<workspace>/docs/design/brief.md` and `<workspace>/docs/spec/03-frontend-pack.md`.

---

## 3. MIT Axiomatic Design (Independence Axiom) 3-Layer Frontend Architecture

To allow complete UI replacements (`kits/`) without modifying state, rollback, sealing, validation, or MCP wiring, `scripts/antigravity-plugin/mcp/ui-src/` separates strictly into three unidirectional layers:

```text
scripts/antigravity-plugin/mcp/ui-src/
├── adapters/
│   ├── mcp-app.js        # Official @modelcontextprotocol/ext-apps transport + host theming
│   └── standalone.js     # Zero-backend local preview fixture + in-memory persistence
├── core/
│   ├── store.js          # Single source of truth, optimistic updates, error rollback, routing, filters
│   ├── validators.js     # Pure validation for hex colors, habits.json, custom-tools.json, pack bundles
│   └── kit-contract.js   # Strict registerKit() interface & view slot validator
├── kits/
│   └── kinetic-bento/    # Default v0.8.0-beta kit (03-beta-v2-creative tokens, Bento hub, 4-slide deck, Editorial/Workbench subviews + selectable base token skins)
│       ├── index.js
│       ├── styles.css
│       └── views/        # welcome.js, styles.js, style-detail.js, interaction.js, tools.js, project.js
└── main.js               # Thin composition root binding adapter + store + selected kit
```

- **Frozen Kit Contract**:
  `registerKit({ id, name, description, renderView(viewId, state, actions), supportsSkin?(skinId) })`
  where `viewId` is strictly one of `'welcome' | 'styles' | 'styleDetail' | 'interaction' | 'tools' | 'project'`.
- **Unidirectional Dependency Rule (Cycle-Free)**:
  - `core/` MUST NOT import `adapters/`, DOM globals, or `kits/`.
  - `adapters/` MUST NOT import `kits/` or DOM globals.
  - `kits/` MUST NOT call MCP tools directly or duplicate sealing/validation rules; all mutations go through `actions.*` on `core/store.js`.
  - Enforced by pure Node unit tests & static import-boundary checks in `tests/guardrail-selftest/mcp-studio.py`.

---

## 4. Phased Implementation Plan (After Contract Sign-Off)

1. **Phase 1 (Current Turn — Complete)**: Finalize & validate `docs/design/brief.md`, `docs/spec/03-frontend-pack.md`, and this blueprint (`docs/design/studio-blueprint.md`) with zero implementation code changes yet.
2. **Phase 2 (Backend Schemas, MCP Tools & Orchestrator Hook)**:
   - Extend `maus_mcp_server.py` with validated XDG read/write tools (`app_save_habits`, `app_save_custom_tools`) + expose `habits`, `custom_tools`, and `design_tools_catalog` in `app_get_state`.
   - Extend `ui_brief.py probe` to merge optional `custom-tools.json` alongside `design-tools.json` (never failing if missing).
   - Add concise, budget-safe habit pre-check wiring in `skills/make-a-useful-slop/procedures/slop-audit.md` / `onboarding.md` (within existing prompt-budget limits) so orchestrators honor enabled `habits.json` before reporting while preserving all human checkpoints.
3. **Phase 3 (3-Layer Decoupled Refactor + `kinetic-bento` Kit + Verification)**:
   - Refactor `scripts/antigravity-plugin/mcp/ui-src/` into `adapters/ + core/ + kits/kinetic-bento/`, build single-file `studio.html` (zero external runtime URLs), add Node tests for `core/` & layer boundaries + `mcp-studio.py` backend tests.
   - Verify all 6 views + 4-slide Specimen Deck in a real Chromium browser at `1200×800` and `390×844` in Light & Dark modes, sync installer, run full `tests/guardrail-selftest/run.sh`, and run independent `maus-reviewer` audit.
