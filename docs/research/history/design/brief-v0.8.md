<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Design Kickoff Brief — MAUS Studio

## Project & Package
- Project: MAUS Studio — harness-embedded centralized control center (`0.8.0-beta`)
- 3-Module Mental Model: Backend Guardrails (`delivery`, `review`, `structure`, `security`) / Frontend Craft (`ui`) / Interaction & Experience (`MAUS Studio`: communication prefs, rejection habits, style dossiers, tool integrations)
- MAUS Package: `standard (delivery,review,security:light,ui,prompt)`
- Category & Surface: `workbench` across dual surfaces — `desktop-wide` (`1200px`) + `side-pane-390` (`390px`), `creative` visual DNA with calibrated control density
- Architecture Rule: MIT Axiomatic Design (Independence Axiom) 3-layer separation (`adapters/ -> core/ -> kits/`) so full UI kits can swap without touching business logic or MCP transport
- Created: 2026-12-05

## Tools & MCP
- Connected (ready to use): Figma Official MCP (`NazukiMio` `student` team, `admin`, `Full` seat verified via MCP `whoami`, `specs_enabled: true`, `code_layers_enabled: true`), real-browser inspection, image-generator
- Optional recommendations (install only if user approves):
  - Penpot Official MCP [open-source-free]: Web-native open canvas if users want editable community templates without Figma seat limits
  - User-pluggable tools via open standard (`custom-tools.json`, schema `maus-custom-tools-1`) — skips shadcn/ui here because MAUS Studio compiles to a zero-framework standalone `studio.html` bundle

## Reference Sources
- Primary aesthetic anchor: official pack `maus-soft-plane` (MAUS 柔面工作台, `templates/ui-presets/`), taken from the MAUS Studio v10 concept
- Structural & interaction anchors (Figma Community Free, inspected read-only):
  - `AI Agent UI Kit — Chat, Tool Calls & Approvals` (`1280×832` & `390×844` dual layouts, rule/permission cards, tag chips): https://www.figma.com/community/file/1699573412622374346/ai-agent-ui-kit-chat-tool-calls-approvals-mcp-ready-agentic-pm-kit
  - `Settings - Modern Theme Selector Component` (grouped preferences & visual theme specimen grid): https://www.figma.com/community/file/1654236922786058953/settings-modern-theme-selector-component
  - `Visual Studio Code Toolkit` (narrow rail density & 6-state rule rows): https://www.figma.com/community/file/786632241522687494/visual-studio-code-toolkit
- 4 Page-Matched Archetypes: Functional Bento Hub (Welcome), Gallery + 4-Slide Specimen Deck (Styles & Style Detail), Editorial Proof Sheet (Prefs & Rejection Habits), Dense Workbench Table/Cards (Tools & Project Rules)

## Anti-References & Boundaries
- Category pitfall: Avoid generic 4-box KPI marketing dashboards, blurred glassmorphism, or forcing identical card grids onto every page
- User anti-references (avoid): `generic-4-box-kpi-dashboard`, `pastel-consumer-chat-gradients`, `single-layout-all-tabs`, AI chat streams in a settings panel
- Copyright & hygiene: Extract layout/token grammar only; never copy third-party brand assets or chat chrome; keep closed-source screenshots in gitignored `artifacts/`
- Scope boundary: User rejection habits (`habits.json`) enable orchestrator self-checks before reporting and NEVER bypass human product/security checkpoints or replace full external memory systems

## Drafting & Asset Plan
- Style: `maus-soft-plane` only (kit `workshop`); the earlier skins and the four placeholder presets are retired
- Draft & build workflow: Contracts first (`docs/design/brief.md`, `docs/spec/03-frontend-pack.md`, `docs/design/studio-blueprint.md`), then Phase 2 backend/schemas (`habits.json`, `custom-tools.json`), then Phase 3 decoupled `adapters/ -> core/ -> kits/` refactor
- Project folders: `docs/design/studio-blueprint.md` (6-view inventory & architecture), `docs/design/references/` (extracted specs), `docs/design/assets/` (shipping media), `docs/spec/03-frontend-pack.md` (design contract)
