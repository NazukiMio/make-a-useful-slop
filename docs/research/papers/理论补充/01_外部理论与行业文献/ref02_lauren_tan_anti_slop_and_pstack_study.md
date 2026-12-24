# 外部行业研究 Ref-02：Lauren Tan (@poteto) 反 Slop 工程与 `pstack` 机制研究

> **材料角色**：外部行业标杆与理论参照（论证“倒置信任金字塔”、注释作为逃生舱、错误驱动型 Lint 提示词、验证证据包与 3 层渐进式披露，作为本课题“确定性门禁 + 证据评审”架构的独立行业对照）
> **公开信息源**：AI Engineer CODE Summit 主题演讲 *"All Code Is Slop (Except Mine)"*（2026-11）多方独立纪要，及开源插件 `pstack`（`github.com/backnotprop/pstack`）。注：文中演讲口头披露指标（如 11,000 PRs/月、0.5% 回滚率、70% 验证预算）已明确标注为演讲自报数据，非公开审计遥测。

---

# Lauren Tan (`@poteto`) Research Study: Anti-Slop Engineering & `pstack`

> **Epistemic Basis & Source Distinction**
> - **Primary / Direct Artifacts**: Open-source `pstack` plugin (`cursor/plugins/pstack`) and community ports/mirrors (e.g., [backnotprop/pstack](https://github.com/backnotprop/pstack)) documenting `/poteto-mode`, playbooks, principles, and 3-tier progressive disclosure.
> - **Talk / Second-Hand Recaps**: Lauren Tan's AI Engineer CODE Summit keynote *"All Code Is Slop (Except Mine)"* (San Francisco, Nov 11, 2026; SpaceXSI / Grok Bot team) synthesized across multiple independent conference recaps (btbytes, newsfilter, sulat, themuskette, flaviocopes, webreactiva). Quantitative claims (11,000 PRs/mo, 0.5% revert rate, 70% verification token split, 99% comment purge) are **talk-reported figures**, not independently audited public telemetry.

---

## 1. Core Philosophy & Concrete Engineering Mechanisms

Lauren Tan (Principal Engineer on SpaceXSI's Grok Bot; formerly Meta React Compiler & Cursor) argues that **agentic throughput is bottlenecked by trust, not model capability**. Dropping agents into an unconstrained codebase compounds architectural erosion ("if the inner loop produces slop, automating it just produces more slop"). Reportedly, her team ships ~11,000 AI-generated PRs/month with a ~0.5% revert rate by investing in deterministic environmental constraints rather than prose prompting.

### 1.1 The Inverted Trust Pyramid
Traditional agent setups over-invest in natural-language rules (`AGENTS.md`, `CLAUDE.md`, system prompts). Tan inverts the pyramid:
1. **Base (Highest ROI) — Codebase & Deterministic Constraints**: Architecture, strict type systems, import boundaries, and custom lint rules. Invalid states are made structurally unrepresentable or unbuildable.
2. **Middle — Runtime & Formal Verification**: Automated environment execution, browser/CDP checks, property-based testing, and formal methods on critical invariants.
3. **Top (Lowest ROI) — Prose Instructions**: Natural-language rules sit at the apex. Models routinely quote a prose rule and violate it in the same turn over long contexts; therefore, **every recurring human review correction must be compiled into a deterministic lint/compiler check**.

### 1.2 Codebase as Input ("Software Garden")
- **Pattern Propagation**: Agents treat the repository itself as their primary memory and few-shot prompt, replicating whatever patterns exist—clean or broken.
- **Software Garden vs. Blind Factory**: Rather than treating AI as an unsupervised code factory, engineers tend a "Software Garden" with structural trellises (e.g., SpaceXSI's internal Electron client framework, *Dune*, which enforces strict directory import rules and API bans).

### 1.3 Banning High-Cognitive-Load APIs & Error-Driven Lint Prompts
- **API Bans**: React's `useEffect` is categorically banned in product code (restricted strictly to framework internals like *Dune*), alongside aggressive purges of raw `setTimeout` / ad-hoc timers. Nuance-heavy APIs induce subtle race conditions and state-mirroring bugs that agents eagerly copy.
- **Error-Driven Lint Messages as Prompts**: Prose rules are *"Please slow down"* signs; custom lint rules are **speed bumps**. Tan writes lint error messages as **targeted prompts** that explain the root cause and point the agent to the idiomatic alternative, turning CI/lint failures into self-correcting agent loops.

### 1.4 Removing ~99% of Comments & What Replaces Them
- **Why Comments Are Banned**: Agents use comments as **"escape hatches"** to rationalize hacky workarounds (e.g., explaining away a fragile timer). Comments rot immediately and act as permission slips for future agents to copy anti-patterns.
- **What Replaces Comments**:
  - Strict static types and explicit domain modeling.
  - Self-documenting symbol/file naming and constrained module boundaries.
  - Deterministic lint rules (codifying the *why* as an enforced invariant).
  - Behavioral tests and git history (queried via `/why` skills when historical context is actually needed).

### 1.5 Verification Artifacts & The 70% Token Budget
- **Token Allocation**: ~70% of daily token budget and engineering effort goes to **verification and testing**, vs. 20–30% to code generation.
- **Verification Artifacts**: At 11,000 PRs/month, line-by-line human diff review collapses. Review shifts to concrete **evidence bundles**: recorded videos of user flows, screenshots, runtime logs, heap snapshots, and formal proof outputs.
- **Feature Maps, CDP & State Charts**:
  - **Feature Maps**: Structural sitemaps of user-facing capabilities so agents navigate and verify apps like real users via Chrome DevTools Protocol (CDP).
  - **State Charts**: Explicit state-machine definitions preventing agents from introducing illegal or chaotic UI/application transitions.

### 1.6 Formal & Property-Based Verification Boundaries
Tan does **not** apply heavy formal methods everywhere; each tool has a strict ROI boundary:
| Tool | Verified Use Case (Talk) | Applicability Boundary |
| :--- | :--- | :--- |
| **TLA+** | Cross-device / multi-platform notification flows | High-concurrency or distributed state machines where race conditions are fatal |
| **Lean** | Custom virtualization & scrolling libraries (proving zero flicker/jitter) | Mathematically dense, stable core algorithms—never routine product UI |
| **Bombadil** (`antithesishq/bombadil`) | Automated UI property-based fuzzing for interface anomalies | Mature/critical UI surfaces; high noise if UI contracts churn daily |

---

## 2. Deep Dive: `pstack` & `/poteto-mode` Skill Design

Originally built as a Cursor plugin (`cursor/plugins/pstack`) and ported to Claude Code, Codex, OpenCode, Pi, and VS Code Copilot, `pstack` operationalizes Tan's anti-slop philosophy at the harness level.

### 2.1 Router + Playbooks Architecture
- **Single Front Door (`/poteto-mode`)**: Instead of forcing users to memorize dozens of slash commands, `/poteto-mode <goal>` acts as a deterministic router.
- **Playbook Dispatch**: It matches the request against 20+ rigid operational playbooks (bug fix, feature build, refactor, performance profiling, autonomous shipping), **copies the playbook steps verbatim into an active todo list**, and enforces completion gates before the agent can claim success.
- **Composable Sub-Skills**: Playbooks invoke specialized skills:
  - *Investigation*: `/how` (trace runtime behavior), `/why` (git history & architectural intent).
  - *Design & Adversarial Review*: `/architect` (freeze data shapes/boundaries), `/arena` (multi-candidate bake-off), `/interrogate` (review panel).
  - *Hygiene*: `/unslop`, `/no-comments`.
  - *Model Routing*: `/setup-pstack` assigns fast models to routine edits and top-tier reasoning models to architecture/adjudication.

### 2.2 The Laziness Protocol (`principle-laziness-protocol`)
Explicitly counters LLM over-engineering and diff bloat:
- **Minimize the Diff**: Prefer the smallest change that solves the root cause; fewer lines beat speculative abstractions.
- **Consolidate Decisions**: Establish a single source of truth rather than repeating conditional logic across files.
- **Bias Toward Deletion**: Actively delete dead layers, wrappers, and boilerplate (e.g., instead of wrapping callbacks in `useCallback` to silence a `useEffect` lint, question and delete the `useEffect`).

### 2.3 Verification Discipline
Principles like *Prove It Works* and *Fix Root Causes* prohibit "synthetic-only" completion. For bugs, the agent must: reproduce the failure first → isolate root cause → write a failing test → apply minimal fix → re-verify real runtime behavior. Key decisions in logs must explicitly cite the governing principle.

### 2.4 Progressive Disclosure & Context Hygiene
To prevent context rot and rule-ignoring across long sessions, `pstack` enforces a **3-tier loading model**:
1. **Trigger Tier (Always Loaded)**: Only concise YAML frontmatter descriptions (strict length budget, explicit firing conditions, boundary clauses) reside in the base context.
2. **Instruction Tier (On-Demand)**: The `SKILL.md` body loads *only* when the skill/principle is invoked.
3. **Reference Tier (Lazy)**: Checklists, templates, and matrices across modular files load *only* when a skill explicitly directs the agent to read them.
- **Context Guarding (`/principle-guard-the-context-window`)**: Bulk file reads and wide repo exploration are offloaded to isolated subagents that return distilled summaries, keeping the coordinator's context clean.

---

## 3. Adopt / Adapt / Reject Matrix (Personal / 1–3 Person High-Velocity Workflow)

| Verdict | Practice / Mechanism | Rationale & Concrete Execution for 1–3 Person Teams |
| :--- | :--- | :--- |
| **ADOPT** | **3-Tier Progressive Disclosure & Context Guarding** | Zero setup cost, massive quality win. Keep `AGENTS.md` / skill frontmatter tiny; offload heavy exploration to subagents. |
| **ADOPT** | **Laziness Protocol (Minimal Diff + Bias to Deletion)** | Directly curbs AI bloat in solo/small-team repos where nobody has time to untangle speculative abstractions. |
| **ADOPT** | **Error-Driven Lint Rules as Prompts** | Whenever an agent repeats a mistake twice, add a custom lint rule (ESLint/Ruff/clippy) with an actionable fix message instead of bloating `AGENTS.md`. |
| **ADOPT** | **Comment Purge + High-Footgun API Bans** | Banning AI-justified comments and footgun APIs (e.g., `useEffect` in app code) keeps the "Software Garden" clean with minimal effort. |
| **ADOPT** | **Runtime Verification Before "Done"** | Require real test/CLI/browser proof (not just "tests pass" claims) before accepting an agent's handoff. |
| **ADAPT** | **Verification Artifacts & 70% Verification Budget** | Skip heavy video-PR pipelines; instead require concise terminal outputs, targeted screenshots, and ~50–60% token/time focus on automated tests & typechecks. |
| **ADAPT** | **Router + Rigid Playbooks (`/poteto-mode`)** | Keep 3–5 core playbooks (Bugfix, Feature, Refactor, Audit) rather than 20+; avoid ceremony on trivial 1-file edits. |
| **ADAPT** | **Feature Maps & State Charts** | Maintain a lightweight `FEATURES.md` / route map + explicit state enums/diagrams for core flows instead of custom framework enforcement. |
| **ADAPT** | **Multi-Model `/arena` & `/interrogate`** | Reserve adversarial bake-offs for high-risk architecture, auth, or concurrency—not routine CRUD. |
| **REJECT** | **TLA+ & Lean Proofs for General Product Code** | Prohibitive authoring/maintenance tax at 1–3 person scale; only justified for custom virtualizers, consensus, or financial/safety kernels. |
| **REJECT** | **Custom Internal Frameworks (e.g., *Dune*)** | Building a bespoke framework just to constrain agents is massive over-engineering for small teams; use standard strict TypeScript/lints instead. |
| **REJECT** | **Bombadil UI Fuzzing on Rapidly Churning UIs** | Property-based UI fuzzing yields high false-positive maintenance overhead while product UX is still iterating daily. |