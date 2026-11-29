<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# AllCodeIsSlop v0.3.0 Architectural Redesign Proposal

> **Synthesis Scope**: Reconciles Stage 1 findings from [lauren-poteto-study.md](../research/lauren-poteto-study.md), [v2-reality-audit.md](./v2-reality-audit.md), and [v2-sandbox-evidence.md](./v2-sandbox-evidence.md) under confirmed user constraints (`1A` zero-install approval gate, `2A` 1–3 person velocity with tiered gates, `3` runnable Go/Py/TS templates + on-demand language guardrail skill, `4` `GEMINI.md` purge & token isolation).
> **Fact Reconciliation**: `templates/.gitleaks.toml` exists on disk as a 7-line `useDefault = true` stub (`verifier` Probe 2 hit a relative path resolution error from `/tmp`, whereas `auditor-reality` P2-12 accurately audited its contents). However, the stub lacks fixture allowlists and fails if `gitleaks` is absent.

---

## 1. Final Stage 1 Adjudication Matrix

| Target / Mechanism | Verdict | Stage 1 Evidence IDs | v0.3.0 Architectural Decision |
| :--- | :---: | :--- | :--- |
| **5-Phase Ceremony for All Changes** | `[REWRITE]` | P1-12, P2-11, Poteto §3 | Replace rigid single track with **Tiered Gates**: **Tier 0/1 Fast Path** (1–3 files, bugfix/small feature) vs. **Tier 2 Full Gated Path** (greenfield, cross-module, high-risk). |
| **4 Mandatory Phase-1 Docs + "Test Dept Group"** | `[CUT]` | P2-10, P2-11, Poteto §2.2 | Cut enterprise theater. Collapse Phase 1 into 2 crisp specs (`01-scope.md`, `02-arch.md`); replace "Test Dept Group" with contract-first test step + `builder-verifier`. |
| **"Every Defect → AST Rule" Mandate** | `[REWRITE]` | P1-14, Poteto §1.1 | Logic/IDOR bugs cannot be linted. Compile into AST/lint rules **only when a flaw is syntactic/structural or recurs $\ge 2$ times**, using **Error-Driven Lint Prompts**. |
| **Local Pre-Commit as "Physical Isolation"** | `[REWRITE]` | P0-1, P1-13, Probe 3C | Agents can run `git commit --no-verify`. Version hooks via `git config core.hooksPath .guardrails` AND enforce `.guardrails/verify.sh` (local audit gate + CI workflow). |
| **`git log -n 5` + File `mtime` Evidence Check** | `[REWRITE]` | P0-2, P1-8, P1-9 | Replace `mtime` and `git log -n 5` with **SHA-anchored manifest** (`.guardrails/gate2.sha` + `manifest.sha256`), inline-suppression diff scanner, and script-emitted JSON tied to `HEAD`. |
| **Hardcoded `~/.agent-blueprint/` & `skills/` Path** | `[REWRITE]` | P1-10, P1-11 | Resolve templates relative to repo root (`.guardrails/templates/`). Move skills to `.agents/skills/<name>/SKILL.md` with matching YAML `name` and `"Use when..."` triggers. |
| **`templates/commit-gate.sh`** | `[REWRITE]` | P0-5, P0-6, P1-1..5, Probe 3B | NUL-delimited path handling (`-z`), per-language file arrays, `gitleaks git --staged --redact`, `bunx`/`uv run` execution, inline-suppression gate, and fast unit test step. |
| **`templates/go-golangci-base.yml`** | `[REWRITE]` | P0-3, P2-1, P2-5, P2-6 | Upgrade to **golangci-lint v2 schema** (`version: "2"`), remove duplicate standalone `gosec`, pair `depguard` with Error-Driven Prompts, delegate comment check to AST scanner. |
| **`templates/py-ruff-base.toml`** | `[REWRITE]` | P1-6, P1-7, P2-3, P2-4 | Add `TID251` (activates `banned-api`), `ERA001`, `RUF100`; drop `D101-103` (forces slop docstrings) and redundant `TD`; add `per-file-ignores` (`S101` in tests). |
| **`templates/ts-eslint-base.mjs`** | `[REWRITE]` | P0-4, P2-2, P2-8, Probe 4D | Migrate to `defineConfig`, add `parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname }`, place boundary injection slot inside a valid comma-terminated array. |
| **Polyglot AST Conversational Comment Scanner** | `[NEW]` | P2-1, P2-2, P2-3, Poteto §1.4 | Add `.guardrails/comment-guard.py` using stdlib lexers (`tokenize` for Py, comment-token parser for Go/TS) to ban Chinese/English conversational narration without string false positives. |
| **On-Demand Language Guardrail Forger Skill** | `[NEW]` | P1-5, User Constraint 3 | Add `.agents/skills/lang-guardrail-forge/SKILL.md` to dynamically probe, synthesize, and red-team test guardrails in `/tmp` for Rust, Swift, C++, Java, Shell, etc. |
| **`GEMINI.md` Workspace Rules** | `[REWRITE]` | Audit §5.1, §6, Constraint 4 | Strip all 10 foreign-repo terms (`porter`, `mygo`, `GOTOOLCHAIN`, `PIN`, etc.); keep Tier 0–3, lifecycle table, and 3-quota-pool routing under a strict $\le 35$-line / $\le 600$-token cap. |
| **`docs/verification-matrix.md` & `docs/source/`** | `[REWRITE]` | P1-15, Audit §4, §5.1 | Quarantine under `docs/human/` with `<!-- HUMAN-ONLY -->` header. Remove all links from AI-facing files so agents never ingest the 16k-token raw transcript or self-anchoring claims. |

---

## 2. AI-vs-Human Context Isolation & Hard Token Budget

Following Lauren Tan's **3-Tier Progressive Disclosure** (`Trigger -> Instruction -> Lazy Reference`), files are physically partitioned so human prose never enters agent context windows.

### 2.1 Target Directory Topology

```text
AllCodeIsSlop/
├── GEMINI.md                                      # [AI-Always] Global swarm routing & tier rules (<=35 lines)
├── ORCHESTRATOR.md                                # [AI-OnDemand] Tiered execution protocol (<=45 lines)
├── README.md                                      # [Human-Only] Quickstart & architecture overview (no links in AI files)
├── .agents/skills/                                # [AI-Trigger/OnDemand] Antigravity auto-discovered workspace skills
│   ├── market-product-gate/SKILL.md               # Phase 1 strip-test & differentiation filter
│   ├── guardrail-forger/SKILL.md                  # Phase 2 Go/Py/TS guardrail injection & rule evolution
│   ├── lang-guardrail-forge/SKILL.md              # [NEW] On-demand AST/SAST/boundary forge + /tmp red-team for other langs
│   └── evidence-audit/SKILL.md                    # Phase 4 SHA-verified report + logic/security adversarial audit
├── .guardrails/                                   # [AI-Lazy / Deterministic Execution]
│   ├── pre-commit                                 # Executable git hook (invokes commit-gate.sh)
│   ├── commit-gate.sh                             # Polyglot NUL-safe pre-commit gate (secrets, AST, boundaries, fast tests)
│   ├── verify.sh                                  # Full verification & SHA-anchored JSON evidence generator (local + CI)
│   └── comment-guard.py                           # Stdlib AST/token conversational comment scanner (Py/Go/TS)
├── templates/                                     # [AI-LazyTemplate] Read ONLY by guardrail-forger during Phase 2
│   ├── .gitleaks.toml                             # Secret scan config with test-fixture allowlist
│   ├── go-golangci-base.yml                       # golangci-lint v2 schema base config
│   ├── py-ruff-base.toml                          # Ruff + mypy strict base config (with TID251 & test S101 ignore)
│   └── ts-eslint-base.mjs                         # ESLint flat defineConfig + projectService base config
└── docs/
    ├── spec/                                      # [AI-Lazy] Active project specs (01-scope.md, 02-arch.md)
    ├── audit/                                     # [Human-Only] Audit & research reports
    ├── learning-roadmap.md                        # [Human-Only] Personalized engineering learning roadmap
    └── human/                                     # [Human-Only Quarantine] Zero references from any AI-facing file
        ├── verification-matrix-v2-archive.md
        └── source/AI时代方法论与代码的关系.md
```

### 2.2 Hard Line & Token Budget Table

| File Path | Audience Tier | Current Tokens | v0.3.0 Max Lines | v0.3.0 Max Tokens | Context Hygiene Enforcement Rule |
| :--- | :--- | ---: | ---: | ---: | :--- |
| `GEMINI.md` | **Tier 1: AI-Always** | ~1,286 | **35 lines** | **$\le 550$** | Zero project-specific lore; pure Tier 0–3 table, lifecycle, 3-pool routing. |
| `ORCHESTRATOR.md` | **Tier 2: AI-OnDemand** | ~1,197 | **45 lines** | **$\le 650$** | State machine table (Inputs, Gate Script, Output); delegates steps to skills. |
| `.agents/skills/*/SKILL.md` (x4) | **Tier 2: AI-OnDemand** | ~1,196 | **30 lines ea** | **$\le 400$ ea** | Frontmatter `description` starts with `"Use when..."` ($\le 25$ words); zero duplication. |
| `templates/*` & `.guardrails/*` | **Tier 3: AI-Lazy** | ~967 | **25–85 lines** | **$\le 900$ tot** | Loaded only by `guardrail-forger` or executed as black-box CLI binaries. |
| `docs/human/**`, `docs/audit/**`, `README.md` | **Quarantined Human** | ~18,386 | Unbounded | **0 in AI** | Line 1 header `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->`; no inbound AI links. |

---

## 3. Tiered Workflow Design (Personal / 1–3 Person High-Velocity)

### 3.1 Tier Routing & Laziness Protocol
Every task starts with the **Laziness Protocol** (*minimize diff, consolidate single source of truth, bias toward deletion over wrapper layers*):
- **Tier 0 (Deterministic Micro-Op)**: Config tweak, single test, doc edit. Direct single-agent execution $\rightarrow$ `commit-gate.sh` $\rightarrow$ done.
- **Tier 1 (Fast Path — Bugfix / Single-Module Feature, $\le 3$ files)**:
  1. Reproduce bug or write 1 failing contract/invariant test.
  2. Implement minimal fix (Coder restricted from touching `.guardrails/` or linter configs).
  3. Pass `.guardrails/commit-gate.sh` + `.guardrails/verify.sh` (emits `artifacts/verify-report.json`).
  4. If touching auth/crypto/concurrency, run ephemeral heterogeneous `evidence-audit`; otherwise ship directly.
- **Tier 2 (Full Gated Path — Greenfield / Cross-Module / Architecture Change)**:
  - **Phase 0 (Bootstrap — fixes P0-6)**: Run `git config core.hooksPath .guardrails`, copy `templates/.gitleaks.toml` to root, initialize `.guardrails/gate2.sha` (`git rev-parse HEAD` or `4b825dc642cb6eb9a060e54bf8d69288fbee4904` empty-tree SHA). Secret scanning is active from commit #1.
  - **Phase 1 (Product Filter & Architecture Freeze — fixes P2-10, P2-11)**:
    1. Run `market-product-gate`: analyze 1–2 real benchmarks first, apply strip-test (`[CUT]` / `[DEFER]` / `[KEEP]`) against self-congratulatory features, output `docs/spec/01-scope.md` ($\le 60$ lines).
    2. Freeze directory DAG, allowed import directions, state transitions, and threat boundaries in `docs/spec/02-arch.md` ($\le 80$ lines). **Gate 1**: Human approval.
  - **Phase 2 (Guardrail Forging & Sandbox Red-Team — fixes P1-10)**:
    1. Run `guardrail-forger` (for Go/Py/TS) or `lang-guardrail-forge` (for other languages) reading `docs/spec/02-arch.md`.
    2. Inject real module boundaries + **Error-Driven Lint Prompts** (every forbidden import/API rule message states *why* and names the exact valid module to use instead).
    3. Automated Red-Team Probe: test-run `.guardrails/commit-gate.sh` against synthetic violations in `/tmp`, verify non-zero exit, then seal `.guardrails/gate2.sha` and `.guardrails/manifest.sha256`.
  - **Phase 3 (Contract-First Coding)**: `builder-verifier` writes boundary/property tests $\rightarrow$ `domain-dev` implements code under `commit-gate.sh`.
  - **Phase 4 (Deterministic Verification & Heterogeneous Audit)**: Execute `.guardrails/verify.sh` $\rightarrow$ spawn ephemeral cross-family `auditor` (`evidence-audit`).
  - **Phase 5 (Runtime Evidence Handoff & Rule Evolution)**: Deliver runnable binary/app + runtime verification artifact (CLI transcript snapshot, state-transition trace, or Playwright/CDP check). Recurring review defects ($\ge 2\times$) are compiled into lint rules via `guardrail-forger` Mode B.

### 3.2 Tamper, `--no-verify`, and Suppression Defenses (Fixes P0-1, P0-2, P1-8)
Because a local Coder agent shares the shell and can run `git commit --no-verify`, **local pre-commit is treated as fast feedback, while `.guardrails/verify.sh` (and CI `.github/workflows/verify.yml`) is the hard gate**:
1. **Hash & SHA Tamper Lock**: `verify.sh` runs `shasum -a 256 -c .guardrails/manifest.sha256` and `git diff $(cat .guardrails/gate2.sha)..HEAD -- .guardrails/ .gitleaks.toml eslint.config.* tsconfig.json pyproject.toml ruff.toml .golangci.yml package.json`. Any unauthorized diff exits `2`.
2. **Inline Suppression Ban**: Both `commit-gate.sh` and `verify.sh` scan added lines (`git diff <base>..HEAD -U0 | grep '^+'`) for `eslint-disable|noqa|type:\s*ignore|//\s*nolint|#nosec|@ts-ignore|@ts-expect-error`. Hits fail the build unless listed in `.guardrails/approved-suppressions.txt` by human/forger.
3. **Cryptographically Bound Evidence**: `verify.sh` (never an LLM) writes `artifacts/verify-report.json` containing `head_sha: $(git rev-parse HEAD)`, `gate2_sha`, `manifest_ok`, `suppression_hits`, `test_exit_code`, and `sast_exit_code`. `evidence-audit` aborts immediately if `jq -r .head_sha artifacts/verify-report.json != $(git rev-parse HEAD)`.

---

## 4. Real Guardrail & Toolchain Specification

### 4.1 Polyglot Whitespace/CJK-Safe `.guardrails/commit-gate.sh` (Fixes P0-5, P1-1..5)
- **Path Extraction**: Uses NUL-delimited Git output so spaces and Chinese characters never break:
  ```bash
  mapfile -d '' STAGED_FILES < <(git -c core.quotePath=false diff --cached --name-only --diff-filter=ACMR -z)
  ```
- **Secret Scan**: `gitleaks git --staged --redact --config=.gitleaks.toml` (replaces deprecated `protect`, `--redact` prevents secret leakage into agent transcripts).
- **Per-Language Partitioning & Execution**:
  - Partitions `STAGED_FILES` into `TS_FILES` (`.ts/.tsx/.mts/.cts/.js/.jsx/.mjs/.cjs`), `PY_FILES` (`.py/.pyi`), `GO_FILES` (`.go`), and `OTHER_CODE` (`.rs/.swift/.c/.cpp/.h/.java/.kt/.rb/.sh/.sql`).
  - Runs `.guardrails/comment-guard.py "${STAGED_FILES[@]}"` across all staged source files.
  - **TypeScript (`bun`)**: If `${#TS_FILES[@]} > 0`, runs `bunx tsc --noEmit` and `bunx eslint --max-warnings=0 "${TS_FILES[@]}"` + `bun test`.
  - **Python (`uv`)**: If `${#PY_FILES[@]} > 0`, runs `uv run ruff check "${PY_FILES[@]}"`, `uv run mypy --strict "${PY_FILES[@]}"`, and `uv run pytest -q`.
  - **Go**: If `${#GO_FILES[@]} > 0`, runs `golangci-lint run --new-from-rev=HEAD ./...` and `go test -short ./...`.
  - **Unguarded Code Trap**: If `${#OTHER_CODE[@]} > 0` and `.guardrails/lang-rules.sh` does not cover the extension, exits `1` with Error-Driven Prompt: `"Unguarded language staged (${OTHER_CODE[*]}). Invoke .agents/skills/lang-guardrail-forge/SKILL.md first."`

### 4.2 AST Conversational Comment Scanner (`.guardrails/comment-guard.py`)
Replaces naive `no-warning-comments` / prefix-only `godox` / missing Python CJK rules (fixes P2-1, P2-2, P2-3):
- **Mechanism**: ~45-line Python 3 stdlib script. For `.py`, uses `tokenize.generate_tokens` to inspect only `tokenize.COMMENT` tokens. For `.go` and `.ts/.js`, uses a minimal state-machine lexer that skips string literals (`"..."`, `'...'`, `` `...` ``) and extracts only `//` and `/* ... */` comment tokens.
- **Pattern Matching**: Flags todo tags (`\b(TODO|FIXME|HACK|XXX)\b`) and conversational AI narration (`(修复了|更新了|解决了|新增了|修改了|改好了|临时方案|按要求|根据反馈|\b(here we|fixed the|updated to|workaround for|as requested)\b)`), while allowing legitimate domain phrases like `// 缓存更新策略: LRU` via verb-complement regex anchoring.
- **Error-Driven Output**: `"file:line: [COMMENT-SLOP] Conversational or escape-hatch comment detected. Delete narration; encode intent in types, function names, or tests."`

### 4.3 Language Template Fixes (`templates/`)

#### A. Go: `templates/go-golangci-base.yml` (v2 Schema — Fixes P0-3, P2-5)
```yaml
version: "2"
linters:
  enable:
    - errcheck
    - govet
    - staticcheck
    - gosec
    - godox
    - depguard
  settings:
    godox:
      keywords: ["TODO", "FIXME", "HACK", "XXX"]
    depguard:
      rules:
        base-security:
          deny:
            - pkg: "unsafe"
              desc: "[BOUNDARY] unsafe is banned. Use safe stdlib types or request Phase 1 architectural exception."
        # [FORGER_INJECTION_SLOT: ARCHITECTURE_BOUNDARIES]
```

#### B. Python: `templates/py-ruff-base.toml` (Fixes P1-6, P1-7, P2-4)
```toml
[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "S", "FIX002", "TID251", "ERA001", "RUF100"]

[tool.ruff.lint.per-file-ignores]
"tests/**/*.py" = ["S101"]
"test_*.py" = ["S101"]
"*_test.py" = ["S101"]

[tool.ruff.lint.flake8-tidy-imports.banned-api]
# [FORGER_INJECTION_SLOT: BANNED_IMPORTS_AND_BOUNDARIES]
```

#### C. TypeScript: `templates/ts-eslint-base.mjs` (Fixes P0-4, P2-8, Probe 4D)
```javascript
import { defineConfig } from "eslint/config";
import tseslint from "typescript-eslint";

export default defineConfig(
  ...tseslint.configs.strictTypeChecked,
  {
    languageOptions: {
      parserOptions: {
        projectService: true,
        tsconfigRootDir: import.meta.dirname,
      },
    },
    rules: {
      "@typescript-eslint/no-explicit-any": "error",
      "@typescript-eslint/no-floating-promises": "error",
      "no-restricted-imports": [
        "error",
        {
          patterns: [
            // [FORGER_INJECTION_SLOT: ARCHITECTURE_BOUNDARIES]
          ],
        },
      ],
    },
  },
);
```

### 4.4 New Skill Specification: `.agents/skills/lang-guardrail-forge/SKILL.md`
- **Frontmatter**: `name: lang-guardrail-forge` | `description: Use when initializing or staging files in any language outside Go/Python/TypeScript (e.g., Rust, Swift, C/C++, Java, Shell) to probe tools, forge AST/boundary/SAST guardrails, and red-team them in /tmp.`
- **Execution Protocol**:
  1. **Probe Host Toolchain**: Detect language toolchain (e.g., Rust: `cargo clippy`; C/C++: `clang-tidy`/`cppcheck`; Swift: `swiftlint`; Shell: `shellcheck`). If missing, halt and present a 1-line user approval request with exact `brew`/toolchain command.
  2. **Synthesize 4 Guardrail Layers**: Write language config + `.guardrails/lang-rules.sh` hook block enforcing: (a) zero-warning compiler/type check, (b) `.guardrails/comment-guard.py` registration for its comment syntax, (c) module/import boundary rules (e.g., `clippy.toml` `disallowed-methods`/`disallowed-types`) with Error-Driven Prompts, (d) SAST/unsafe block ban (e.g., `#[forbid(unsafe_code)]`).
  3. **Mandatory `/tmp` Sandbox Red-Team**: Create `/tmp/lang-forge-$$`, run 3 negative probes (conversational comment, illegal import/API, unsafe block) and 1 positive probe (clean file containing banned keywords inside string literals). Require 3 non-zero exits and 1 zero exit before copying config into workspace.
  4. **Seal Manifest**: Update `.guardrails/manifest.sha256`.

---

## 5. `GEMINI.md` Cleanup Specification (Constraint 4)

- **Purge Target**: Remove all 10 foreign-repo artifacts (`-ldflags`, `gui/`, `service/`, `porter ↔ service ↔ gui`, `backend-dev`, `gui-dev`, `i18n`, `400 行限制`, `真机微调`, `AGENTS.md`, `GOTOOLCHAIN`, `恢复对抗测试`, `PIN / askpass / 恢复交换日志 / -race`, `mygo 渲染/虚拟化`).
- **Replacement Spec (Exact 32-Line Ultra-Lean `GEMINI.md`, ~480 Tokens)**:

```markdown
# GEMINI.md 编排与模型路由宪章

## 1. 分档编排与工作区策略（Tier 0–3）
| 档位 | 适用场景 | 编排与门禁策略 |
| :--- | :--- | :--- |
| **Tier 0：微小确定性操作** | 单处配置、文案、单一定向测试 | 单执行闭环，过 `commit-gate.sh` 即完成 |
| **Tier 1：单模块快速通道** | 1–3 个文件的独立 Bug 或单模块特性 | 复现/契约测试 → 最小改动 → `commit-gate.sh` + `verify.sh`（高危路径加临时 `auditor`） |
| **Tier 2：跨层/新架构全门禁** | 新项目初始化、跨模块联动或核心安全改动 | 完整 Phase 0–5（先冻契约与 `.guardrails/`，并行作者用 `workspace:"share"`，只读/验证用 `inherit`） |
| **Tier 3：批量只读巡检** | 全仓合规审查、慢测试与死代码排查 | `swarm` 分片（`tasks`）显式指定 `Gemini 4 Hydrogen`，严禁触发 `Gemini 3.8 Flash` |

- **编排者边界**：主会话负责架构裁决、契约冻结与汇报；Tier 1/2 编码与全量跑测交由子代理执行。

## 2. 子对话生命周期
| 角色 | 生命周期 | 职责与隔离边界 |
| :--- | :--- | :--- |
| **编排者（`coordinator`）** | 全阶段持久化 | 持有全局进度、架构契约与用户决策 |
| **领域开发（`domain-dev`）** | 特性批次级短期持久化 | 仅写业务与测试代码，**严禁修改 `.guardrails/` 与 Linter 配置**；特性合并后 `kill` |
| **独立审计（`auditor`）** | 严格临时性（审完即 `kill`） | 传入 `artifacts/verify-report.json`、`git diff` 与架构契约，异构交叉审计 |
| **构建验证（`builder-verifier`）** | 验收周期内短期持久化 | 维护契约测试、执行 `.guardrails/verify.sh` 与沙盒对抗探针 |
| **专项调研（`researcher`）** | 严格临时性（用完即弃） | 只读检索外部规范或切分日志，提炼结论后立即结束 |

## 3. 三配额池模型路由
1. **Claude 池**（`Claude Opus 5.5` / `Claude Sonnet 5.5`）：`Opus (Medium/High)` 仅用于高危核心代码（认证/并发/安全边界）与高危审计；常规编码用 `Sonnet (Medium)`。
2. **Gemini 4 Neon/Hydrogen 池**：主控用 `Orchestrator (Neon)`；构建/测试/巡检全程用 `Gemini 4 Hydrogen (Low/Medium)`（零消耗 Claude 池）。
3. **Gemini 4 Argon 独立池**（`Gemini 4 Argon (Medium/High)`）：轮换切入短轮次高杠杆任务（独立架构/安全交叉审计、复杂死锁研判、Claude/Neon 吃紧时分担）。
4. **异构审计与配额铁律**：Claude 写则用 `Gemini 4 Neon/Argon (High)` 审；Gemini 写则用 `Claude Sonnet/Opus 5.5 (High)` 审。**禁用 `Gemini 3.8 Flash`**。遇 `[quota]` 预警必须用 `swarm{action:"model"}` 原地切换并汇报，严禁 `kill` 重建。
```

---

## 6. Minimal Round 2 Tool Install Request (Constraint `1A`)

Nothing has been installed. To execute Round 2 empirical dogfooding across Go, Python (`uv`), and TypeScript (`bun`), approve the following minimal free CLI tools:

| Tool | Install Command | Size / Scope | Why Needed for v0.3.0 Dogfooding | Fallback if Declined |
| :--- | :--- | :--- | :--- | :--- |
| **`gitleaks`** | `brew install gitleaks` | ~15 MB global binary | Stage 0/all-phase secret scanning (`gitleaks git --staged --redact`). | Pure-Python regex entropy scanner in `.guardrails/` (lower recall). |
| **`golangci-lint` (v2)** | `brew install golangci-lint` | ~35 MB global binary | Runs `errcheck`, `govet`, `staticcheck`, `gosec`, `godox`, `depguard` in one v2 binary (eliminates standalone `gosec`). | `go vet ./...` + custom `go/ast` boundary script (loses `gosec`/`errcheck`). |
| **`ruff` & `mypy`** | `uv tool install ruff && uv tool install mypy` | Isolated in `~/.local/bin` via existing `uv` | Python AST lint, Bandit SAST (`S`), import boundaries (`TID251`), and `--strict` typecheck. | `uvx ruff` / `uvx mypy` ephemeral cache per run (slower cold start). |
| **TS Lint Deps** | `bun add -d typescript eslint typescript-eslint` *(in test sandbox only)* | Project-local `/tmp` node_modules via existing `bun` | Enables `bunx tsc --noEmit` and `bun --bun x eslint` without installing global `node`/`npm`. | None required globally (`bun 1.4.4` is already installed on host). |
| **`shellcheck`** *(Optional)* | `brew install shellcheck` | ~8 MB global binary | Static verification of `.guardrails/commit-gate.sh` and `verify.sh`. | `bash -n` syntax check only. |
