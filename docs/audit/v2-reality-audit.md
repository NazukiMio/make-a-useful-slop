<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# v0.2.0 Reality Audit

- **Scope:** every v0.2.0 file in the repo (`git status`: all untracked, `main` has 0 commits). Read-only. Nothing was installed and no file was modified.
- **Host evidence (2026-11-19):** present: `git`, `python3`, `uv`, `bun`, `go`, `jq`, `bash 5.3` (`/opt/homebrew/bin/bash` is first on `PATH`). Missing: `gitleaks`, `ruff`, `mypy`, `node`, `npx`, `tsc`, `eslint`, `golangci-lint`, `gosec`, `shellcheck`, `lefthook`, `pre-commit`. Also missing: `~/.agent-blueprint/`.
- **Static checks run:** `bash -n templates/commit-gate.sh` passes. The file has its exec bit set and no CRLF line endings. No linter could run, because none is installed.
- **Tags:** `P0` blocker, `P1` high, `P2` medium. Categories: `[FAKE] [BROKEN] [THEATER] [IMMATURE] [BLOAT]`.

## 0. Verdict

The blueprint presents itself as "physical guardrails". In practice it is **prompt-level etiquette with a pre-commit hook that anyone can skip using `--no-verify`**.

On the current host, three of the four language paths fail before any check runs:
- gitleaks is missing.
- TS calls `npx`, which is missing.
- Go needs `golangci-lint` plus a config in the v1 schema.
- Python needs `ruff` and `mypy`.

The one path that does run (docs-only commits) is not installed until Phase 2.

The 5 self-certification claims in `verification-matrix.md`: **0 hold fully, 1 holds partially, 4 are false**.

## 1. P0 Blockers

| # | Cat | Location | Finding | Evidence / Fix |
|---|---|---|---|---|
| P0-1 | [IMMATURE] | ORCHESTRATOR.md:7-9,38; skills/02:13 | The "物理隔离" (physical isolation) is a prompt instruction only. The Coder agent has the same shell and repo as everyone else. It can run `git commit --no-verify`, `rm .git/hooks/pre-commit`, `git -c core.hooksPath=/dev/null commit`, or edit `.guardrails/`. Nothing enforces anything outside the hook: no CI, no branch protection, no CODEOWNERS, no FS ACL. | Fix: re-run the same gate in CI or a server-side check, and fail merges on a mismatch. Treat the local hook as a convenience only. |
| P0-2 | [IMMATURE] | skills/03:13-14 | The tamper check is trivially bypassable. (a) `git log -n 5` misses any change older than 5 commits. (b) Watched name `golangci.yml` ≠ the real default `.golangci.yml/.yaml/.toml`. (c) Unwatched config: `tsconfig.json` (e.g. `"strict": false`), `ruff.toml`/`.ruff.toml`, `mypy.ini`, `setup.cfg`, the `package.json` scripts, `.git/hooks/*` (untracked, so invisible to `git log`). (d) **Inline suppressions are not checked at all:** `// eslint-disable`, `# noqa`, `# type: ignore`, `//nolint`, `#nosec`. | Fix: diff against the last Gate-2 SHA (`git diff <gate2-sha>..HEAD -- <list>`). Grep the diff for suppression tokens. Compare a hash of the hook. |
| P0-3 | [BROKEN] | templates/go-golangci-base.yml:2-26 | The config is in the golangci-lint **v1 schema**: top-level `linters-settings` and no `version: "2"`. Current golangci-lint is v2.x (what `brew` installs). v2 rejects a config without `version: "2"`, and expects `linters.settings.*`. | Fix: run `golangci-lint migrate`, or rewrite to the v2 schema. |
| P0-4 | [BROKEN] | templates/ts-eslint-base.mjs:4-8 | The template spreads `strictTypeChecked` but sets no `languageOptions.parserOptions.projectService` / `tsconfigRootDir`. Every typed rule then throws "requires type information", so ESLint fails on the first file. | Fix: add `parserOptions:{projectService:true,tsconfigRootDir:import.meta.dirname}`. |
| P0-5 | [BROKEN] | templates/commit-gate.sh:17,30,35-36 | The single `STAGED_CODE_FILES` list (ts/js/py/go/rs) is fed **unfiltered** to `eslint`, `ruff` and `mypy`. In a polyglot repo (Go+TS, Py+TS — common) ESLint gets `.py`/`.go` files, warns "no matching configuration", and fails because of `--max-warnings=0`. ruff and mypy are handed `.ts`/`.go` paths. | Fix: build one filtered list per language. |
| P0-6 | [BROKEN] | commit-gate.sh:9-14; ORCHESTRATOR.md:18; skills/02:12-13 | Phase 1 is supposed to "激活基础门禁" (activate the basic gate), but the hook and `.gitleaks.toml` are only installed by the Forger in **Phase 2**. So Phase 1 has no gate. If someone installs it early, `--config=.gitleaks.toml` points at a missing file. On this host gitleaks is absent, so **every commit exits 1 in every phase** (a real deadlock, which the matrix's claim #1 denies). | Fix: specify a Phase-0 bootstrap step (install the hook plus the config). Install gitleaks, or use a `uvx`/`bunx`-runnable alternative. |

## 2. P1 High

| # | Cat | Location | Finding |
|---|---|---|---|
| P1-1 | [FAKE] | ORCHESTRATOR.md:37 vs commit-gate.sh:24-48 | The protocol promises 5 steps: secret scan → AST/type → **architecture boundary** → SAST → **unit tests**. The script has **no test step**, and its "boundary" step is an empty injection slot. The gate does less than the protocol says. |
| P1-2 | [BROKEN] | commit-gate.sh:29-30,35-36,41 | Only gitleaks and gosec are pre-checked. A missing `npx`/`ruff`/`mypy`/`golangci-lint` dies with a bare `command not found` (exit 127) under `set -e`. On this host there is no node/npx; `bun`/`uv` exist, but the script never uses `bunx` or `uv run`. This contradicts verification-matrix.md:14 ("工具链预检机制", a toolchain pre-check mechanism). |
| P1-3 | [BROKEN] | commit-gate.sh:17,30,35-36 | Word-splitting runs on unquoted `$STAGED_CODE_FILES`, and git's default `core.quotePath=true` octal-escapes non-ASCII paths (`"src/\344\270\255.ts"`). Paths with spaces or Chinese characters reach the linters as wrong paths. Fix: `git -c core.quotePath=false diff --cached --name-only -z` + `mapfile -d ''`. |
| P1-4 | [IMMATURE] | commit-gate.sh:10 | `--verbose` prints the matched secret to stdout, i.e. **into the agent transcript and its logs**. A leak-prevention tool ends up leaking the secret. Fix: add `--redact`. Also, `protect` has been deprecated since gitleaks v8.19; use `gitleaks git --staged`. |
| P1-5 | [IMMATURE] | commit-gate.sh:17-22 | There is no "phase awareness" (verification-matrix.md:14). The script only checks file extensions. Any commit touching only unlisted types passes after gitleaks alone: `.mjs/.cjs/.mts/.pyi/.vue/.svelte/.sh/.sql/Dockerfile/.yaml`. `.rs` is in the list, but no Rust check exists, so Rust code passes on gitleaks alone. |
| P1-6 | [BROKEN] | templates/py-ruff-base.toml:7-10 | `banned-api` (the Forger's architecture-boundary slot) only takes effect when rule **`TID251`** is selected. It is not in `select`, so any boundary rule the Forger injects is dead config. |
| P1-7 | [BROKEN] | py-ruff-base.toml:7 | `S` includes `S101` (assert), which flags **every pytest assertion**. Phase 3 TDD (ORCHESTRATOR.md:36) is blocked on its first test file. There are no `per-file-ignores` for tests. |
| P1-8 | [IMMATURE] | skills/03:11; ORCHESTRATOR.md:42 | The "fresh evidence" check compares file **mtime** to commit time. `touch` defeats it, and nothing produces `artifacts/*.json`: no schema, no generator script, no coverage tool. The evidence is never tied to a commit SHA. Fix: the report must embed `git rev-parse HEAD` plus the exit code, and be produced by a script, not by an agent. |
| P1-9 | [FAKE] | skills/03:10; ORCHESTRATOR.md:9 | The "auditor uses a different model family" check is a one-vote veto, but it cannot be verified. A model cannot reliably attest its own family or the Coder's, and no step records which model the Coder used. |
| P1-10 | [FAKE] | skills/02:12-13; README.md:29 | The Forger copies from `~/.agent-blueprint/templates/`, which does not exist on this host. README gives no install or symlink step. The Forger's very first action fails. |
| P1-11 | [BROKEN] | skills/* location; ORCHESTRATOR.md:22,28,43 | The skills sit in repo-root `skills/`. Antigravity discovers workspace skills only under `.agents/skills/` (or `~/.gemini/config/`). ORCHESTRATOR also calls them by directory name (`01-market-product-gate`), while their frontmatter names are `market-product-gate` etc. The calls will not resolve without manual mounting. |
| P1-12 | [IMMATURE] | ORCHESTRATOR.md:3,6,18 vs GEMINI.md:9-14 | Rigid "严禁跨阶段跳跃" (no skipping phases) plus "no source files before Phase 2" leaves no path for brownfield repos or small fixes. GEMINI.md defines Tier 0–3 and scales by task size. The two "highest" authorities contradict each other. |
| P1-13 | [IMMATURE] | ORCHESTRATOR.md:30; skills/02:13 | `.git/hooks/pre-commit` is not versioned. A clone or a second collaborator gets no gate. Fix: use `core.hooksPath=.guardrails` (zero-dependency) and record it in the repo. |
| P1-14 | [THEATER] | ORCHESTRATOR.md:11; skills/02:18-22 | "Every defect → new AST/Linter rule" does not work. Most defects (logic, IDOR, races) cannot be expressed as lint rules, so the rule set balloons with ad-hoc regexes. Better: add a rule only when the defect is syntactic and recurs (≥2 occurrences). |
| P1-15 | [IMMATURE] | verification-matrix.md:18 | It tells external auditor agents to verify its own pre-written claims, which anchors them to the conclusion. This is self-certification, the opposite of an independent audit. Keep it out of auditor context. |

## 3. P2 Medium

| # | Cat | Location | Finding |
|---|---|---|---|
| P2-1 | [IMMATURE] | go-golangci-base.yml:12-19 | godox matches keywords only as a **prefix** of the comment. `// 这里修复了…` (keyword mid-comment) is not caught, and the list is a 3-word Chinese blacklist (`改了`, `修好了` and English `Fixed`, `Updated` pass). |
| P2-2 | [IMMATURE] | ts-eslint-base.mjs:13-14 | The "conversational comment" ban is just a `no-warning-comments` keyword list. CJK terms get no word boundary, so legitimate `// 缓存更新了N行` is blocked, while `// 改好了` passes. Calling this "AST-level semantics" is marketing. |
| P2-3 | [FAKE] | py-ruff-base.toml:6-7 | Python has **no Chinese/conversational comment rule at all**. `FIX`/`TD` cover only TODO/FIXME/XXX/HACK, yet verification-matrix.md:22 implies parity with the other languages. |
| P2-4 | [THEATER] | py-ruff-base.toml:7 | `D101-103` force docstrings on every public symbol, which makes agents emit exactly the filler (`"""Get user."""`) the blueprint wants to ban. `TD` is redundant with `FIX002`. |
| P2-5 | [THEATER] | go-golangci-base.yml:7 + commit-gate.sh:42-47 | gosec runs twice: once via golangci and again as a standalone binary. The standalone copy is mandatory and blocks Go commits when missing, for no added coverage. |
| P2-6 | [IMMATURE] | commit-gate.sh:29,36,41 | Linters read working-tree content, not the staged blob, so partial staging is checked wrong. `tsc`/`golangci ./...` scan the whole project, so legacy debt blocks every commit (use `--new-from-rev=HEAD`). |
| P2-7 | [FAKE] | ORCHESTRATOR.md:37 vs ts template | TS/JS has **no SAST** at all; `strictTypeChecked` is not security. No path has dependency/SCA scanning (`govulncheck`, `pip-audit`, `bun audit`). |
| P2-8 | [BROKEN] | ts-eslint-base.mjs:2,4 | `tseslint.config()` is deprecated in favour of `defineConfig` (eslint/config). The template also needs `eslint`, `typescript` and `typescript-eslint` installed, and declares none of them. |
| P2-9 | [IMMATURE] | ORCHESTRATOR.md:29 vs skills/02:9 | "缺失则自动安装" (auto-install if missing) contradicts "提示人类授权安装" (ask the human to approve). Silently installing with `brew` is a mutating action. |
| P2-10 | [IMMATURE] | verification-matrix.md:9 vs ORCHESTRATOR.md:21-22; skills/01:7 | The matrix orders "需求过滤 → 竞品解构" (requirements filter → competitor analysis). The protocol runs benchmark first, and skill 01 *reads* the benchmark doc. Also, line 12 says "03-guardrail-forger", which is stale numbering (it is 02). |
| P2-11 | [THEATER] | ORCHESTRATOR.md:24,31,46-50 | For a 1–3 person team: 4 mandatory docs plus external peer review per gate, a "测试部门 Agent 组" (test-department agent group), and screen recordings per milestone. There is no size threshold, so a CLI tool costs as much ceremony as a SaaS product. |
| P2-12 | [FAKE] | templates/.gitleaks.toml:4-7 | `useDefault=true` behaves the same as having no config. There is no allowlist for test fixtures or docs, so Gate 2's "fake secret" test leaves findings that need manual cleanup. |
| P2-13 | [IMMATURE] | skills/01:3 etc. | Skill `description`s say *what* but not *when* ("Use when…"), which weakens progressive loading. |

## 4. Verification Matrix — claim by claim (docs/verification-matrix.md:20-24)

| Claim | Verdict | Where it fails |
|---|---|---|
| 1 No deadlock | **FALSE** | Docs-only commits on this host: gitleaks missing → exit 1 (commit-gate.sh:12-13). In Phase 1 there is neither hook nor `.gitleaks.toml` (skills/02:12-13), so the claim is either moot or a missing-config error. Polyglot repos deadlock on ESLint (P0-5); TS dies on missing `npx`; Go dies on the v1 config (P0-3); Python tests die on S101 (P1-7). |
| 2 No fictional deps | **FALSE** | Hard-coded nonexistent `~/.agent-blueprint/` (skills/02:12-13). `artifacts/*.json` has no producer (ORCHESTRATOR.md:42). Missing required keys: `TID251`, `projectService`, `version:"2"`. Undeclared npm packages. Skills are not in a discovery path. |
| 3 No string/doc false positives | **PARTIAL** | Strings are safe. But: (a) the script does *not* strictly filter per language: it feeds every language's files to every linter (P0-5); (b) the CJK keyword list blocks legitimate comments (P2-2); (c) Python has no CJK coverage, so "consistent coverage" is false (P2-3); (d) godox only matches prefixes (P2-1). |
| 4 Full-cycle security | **FALSE** | `--no-verify` skips everything (P0-1). gitleaks is absent on the host and leaks secrets via `--verbose` (P1-4). TS has 0 SAST, Rust 0 checks, no SCA anywhere (P2-7, P1-5). No CI re-run. "Phase 4 auditor reviews logic" is an LLM read, not a control. |
| 5 Permission loop | **FALSE** | Both "locks" are plain text (ORCHESTRATOR.md:8, skills/03:13). Detection covers 5 commits and the wrong golangci filename, and misses inline suppressions, `tsconfig`, and hooks (P0-2). Calling two text documents a "双向锁定" (two-way lock) is circular. |

## 5. Token / Context Hygiene

### 5.1 Footprint (estimated tokens ≈ 0.9 per CJK character + other characters / 3.5)

| File | Audience (should be) | Bytes | ~Tokens | Bold pairs | Problem |
|---|---|---|---|---|---|
| GEMINI.md | AI, **always loaded** | 5143 | ~1.5k | 24 | Auto-loaded into *every* agent in this workspace (it is visible inside this auditor's system prompt). About 40% of its content describes another repo (§6). Largest always-on cost. |
| ORCHESTRATOR.md | AI (orchestrator) | 4787 | ~1.4k | 20 | Rhetoric ("最高宪章" / supreme charter, "确定性" / deterministic, "物理") and 16 occurrences of `严禁/必须/强制` (must / never / mandatory) across ORCHESTRATOR+skills. Uniform emphasis means no priority signal. |
| skills/01–03 | AI (on demand) | 4782 | ~1.4k | 16 | Acceptable size. They duplicate ORCHESTRATOR content (see 5.2). |
| verification-matrix.md | **Human only** | 2594 | ~0.8k | 11 | Self-praise ("彻底解决" / completely solved, "绝不误杀" / never a false positive). Line 18 invites AI ingestion, which causes anchoring (P1-15). |
| README.md | Human | 3490 | ~1.0k | 8 | Fine as a human document. Line 3 links the 19k-token source. |
| docs/source/…md | Human archive | 64857 | **~19k** | 298 | Linked from README.md:3 and verification-matrix.md:3. One agent following the link costs 13× the whole AI-facing set (~4.3k tokens). |

### 5.2 Redundancy (same rule stated N times)

| Rule | Occurrences |
|---|---|
| Coder may not edit guardrails | ORCHESTRATOR.md:8, :38; skills/03:13-14; matrix:13, :24 → **5×** |
| Heterogeneous auditor model | ORCHESTRATOR.md:9, :43; skills/03:10; GEMINI.md:44 → **4×** |
| Toolchain pre-check / install | ORCHESTRATOR.md:29; skills/02:9; matrix:14 → **3×**, with contradictions (P2-9) |
| Phase 2 forging steps | ORCHESTRATOR.md:28-30 ≈ skills/02:9-14 → ORCHESTRATOR should just say "run 02" |
| Fresh evidence requirement | ORCHESTRATOR.md:10, :42; skills/03:11 → **3×** |

### 5.3 Hygiene actions (budget-bounded)

1. **GEMINI.md ≤ 25 lines / ≤ 600 tokens.** Delete everything foreign (§6) and keep only the model-pool routing table. Anything project-specific belongs in ORCHESTRATOR, which is loaded on demand.
2. **ORCHESTRATOR.md ≤ 30 lines.** Per phase, keep only the input, output and gate. Phase internals go into the skills. Drop adjectives and bold, and use `MUST` for at most 3 true invariants.
3. **Physically separate human documents:** move README, `verification-matrix.md` and `source/` under `docs/human/`. Add a single first line, `<!-- not for agent context -->`, and remove the links pointing to `source/` from AI-reachable files.
4. Skills: move them to `.agents/skills/`, make each `name` equal its directory name, and add "Use when …" to each `description`.

## 6. GEMINI.md — leftover cross-repo contamination

| Line | Foreign term | Why it is foreign here |
|---|---|---|
| 11 | `-ldflags` | Go build flags. This repo has no Go build. |
| 12 | `gui/`, `service/` | These directories do not exist. |
| 13 | `porter ↔ service ↔ gui`, `backend-dev`, `gui-dev` | Layer names from another project. |
| 14 | `i18n`, `400 行限制` (400-line limit) | Neither rule exists in this repo. |
| 23 | `真机微调` (on-device tuning) | This repo has no device target. |
| 24 | `AGENTS.md` red-line list | The file does not exist, so the reference dangles. |
| 25 | `GOTOOLCHAIN`, `-ldflags`, `恢复对抗测试` (recovery adversarial tests) | From another project. |
| 42 | `PIN / askpass / 恢复交换日志 / -race` (PIN, askpass, recovery exchange log, -race) | Domain of another project. |
| 43 | `mygo 渲染/虚拟化` (mygo rendering / virtualization) | A GUI framework from another project. |
| 5 | "工程门禁" (engineering gates) | Promised, but the file has no gates section. |

## 7. Minimum fix order

1. P0-1 / P1-13: `core.hooksPath=.guardrails`, plus the same script re-run in CI (or at least a `make verify` that the auditor runs itself).
2. P0-3, P0-4, P1-6, P1-7: make the 3 language templates actually load (v2 schema, `projectService`, `TID251`, test ignores).
3. P0-5, P1-2, P1-3, P1-4: per-language file lists, NUL-safe paths, a pre-check for every tool with a `uvx`/`bunx` fallback, `--redact`, and an added test step.
4. P0-2, P1-8: SHA-based tamper diff plus a suppression grep, and evidence reports carrying the HEAD SHA, generated by a script.
5. P0-6, P1-10, P1-11: a Phase-0 bootstrap with real paths, skills moved to `.agents/skills/`.
6. §5 / §6: shrink GEMINI.md and ORCHESTRATOR.md, quarantine the human documents, and rewrite or retire `verification-matrix.md`.
