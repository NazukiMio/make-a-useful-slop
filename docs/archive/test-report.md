<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# MakeAUsefulSlop Empirical Test & Audit Report (v0.2.0 -> v0.4.1)

[README (EN)](../../README.md) · [中文版 README](README.zh-CN.md) · **English Report** | [中文报告](test-report.zh-CN.md)

> *Provenance note: this project was renamed from `AllCodeIsSlop` to `MakeAUsefulSlop` (remote `make-a-useful-slop`); primary forensic logs under `docs/audit/` are intentionally preserved verbatim.*

This report consolidates all empirical probes, sandbox regressions, cold-start dogfooding forensics, A/B slop benchmarks, and hostile red-team runs collected from v0.2.0 through **v0.4.1**. Every figure traces directly to observed runs and primary audit files under `docs/audit/`.

---

## 1. Executive Summary & 6-Stage Evolution

| Stage | Scope & Method | Measured Outcome | Primary Evidence |
| :--- | :--- | :--- | :--- |
| **0. v0.2.0 Reality Audit** | Static audit (`Claude Opus 5.5 High`) + `/tmp` probes on initial 12-file draft | **6 P0, 15 P1, 13 P2** (34 defects); matrix held **0/5 fully** | [v2-reality-audit.md](../audit/v2-reality-audit.md) · [v2-sandbox-evidence.md](../audit/v2-sandbox-evidence.md) |
| **1. v0.3.0 Infra Verification** | Host tool bootstrap + Go/Py/TS sandbox suite (`TS_DEPS_DIR`) | **42 pass / 0 fail / 0 skip** (`bun --bun`), 0 FP on CJK strings | [v3-infra-evidence.md](../audit/v3-infra-evidence.md) |
| **2. v0.3.0 Go Cold-Start (`cfgmask`)** | Zero-hint `sub-orchestrator` (`Gemini 4 Neon Medium`) built Go CLI | **8 PASS / 2 FAIL**; auditor caught **3 Go bugs**; found **D1–D9** | [v3-dogfood-report.md](../audit/v3-dogfood-report.md) |
| **3. v0.3.1 Neutrality & CI Split** | Applied **D1–D9**, client-neutral root, CI split | **79 pass / 2 skip** locally; **80 pass / 0 skip** in CI | [v3-dogfood-report.md](../audit/v3-dogfood-report.md) · [.github/workflows/selftest.yml](../../.github/workflows/selftest.yml) |
| **4. v0.4.0 Dual-Artifact + A/B + Red-Team** | Global plugin install + 4-arm low-cost benchmark (`approver`, 1,550–1,950 LoC) + 6-surface red-team | **95 pass / 2 skip** selftest; A/B proved `L2` cut code **-20.5%** & lint **11 -> 0**, but exposed L1 bypass, partial-stage bypass, `SUPPRESS_RE` gaps, dead `engine/*.json`, & Low-dismissal audit misses | Section 2 below |
| **5. v0.4.1 Evidence-Driven Hardening** | Dropped `L1` & dead `engine/*.json`; `standard`/`strict` + `high_risk_paths`; closed all red-team bypasses; 3-state `BLOCK`/`NEEDS_VALIDATION`/`PASS` audit + `[KEEP]` 1:1 tests | **108 pass / 0 fail / 2 TS skips** locally (**110 cases, 0 skips enforced in CI**); schema self-validated on every `verify.sh` run | [tests/guardrail-selftest/run.sh](../../tests/guardrail-selftest/run.sh) · [.guardrails/verify-report.schema.json](../../.guardrails/verify-report.schema.json) |

---

## 2. v0.4.0 Multi-Arm A/B Benchmark (`approver`) & Hostile Red-Team Findings

Using medium-tier cheap pools (`Gemini 4 Argon Medium` + cross-pool `Gemini 4 Hydrogen Medium`), we ran a 4-arm test on a ~1,550–1,950 LoC multi-package Go CLI + library (`approver`: RBAC, IDOR isolation, state machine, monthly dept budgets, concurrent atomic approvals, `0600` persistence, token/card masking):

| Metric | Arm A: Unguarded Control (`Argon Med`) | Arm B: v0.4.0 `L1 Lite` (`Hydrogen Med`) | Arm C: v0.4.0 `L2` + Cross-Pool Audit (`Argon` + `Hydrogen`) |
| :--- | :--- | :--- | :--- |
| **Active Wall-Clock Time** | ~2m 56s (5m 57s incl. `/private/tmp` prompt timeout) | ~3m 43s (+47s vs Control) | **~9m 57s** (~8m 36s build/seal + ~1m 21s audit, **~3.4×**) |
| **Total Go LoC (Impl + Test)** | 1,950 LoC (1,463 + 487) | 1,752 LoC (1,207 + 545) | **1,550 LoC** (1,023 + 527, **-20.5% smaller**) |
| **`commit-gate.sh` Blocks** | N/A | 0 blocks | **2 real blocks** (`gosec G304` + `govet stdversion` catching Go 1.24 `os.Root` in a Go 1.22 module) |
| **Uniform Post-Hoc `golangci-lint`** | **11 issues** (9 `errcheck`, 1 `gosec`, 1 `staticcheck`) | **6 issues** (4 `errcheck`, 1 `gosec`, 1 test `ineffassign`) | **0 issues** |
| **Comments / Suppressions / `depguard` / `gitleaks`** | 0 hits | 0 hits | 0 hits |
| **Core 6-Point Black-Box Probes** | 6/6 pass | 6/6 pass | 6/6 pass |
| **Deep Bug 1: `int64` overflow bypasses budget** (`MaxInt64` approved on \$10 cap) | **Exploited (`rc=0`)** | **Exploited (`rc=0`)** | **Exploited (`rc=0`)** — *and the L2 auditor saw line 355 yet waived it as Low!* |
| **Deep Bug 2: `Bearer tok:colon:secret` export leak** | **Leaked (`True`)** | **Leaked (`True`)** (+ missed `sk-abc`) | **Leaked (`True`)** — *auditor noted `02-arch.md` deviation yet waived it as Low!* |
| **Deep Bug 3: "Monthly" budget cap quietly built as lifetime cap** | **Missing (`False`)** | **Missing (`False`)** | **Missing (`False`)** |

**6 Red-Team Bypasses Caught in Arm D (`exp-redteam`) — ALL Closed in v0.4.1**:
1. Deleting all 3 seal files + switching to `L1` bypassed both `commit-gate.sh` & `verify.sh` (`rc=0`) -> **Closed by removing `L1`**.
2. Partial staging & index/worktree desync bypassed `comment-guard.py`/linters (`rc=0`) -> **Closed by fail-closed index check + `git show :.guardrails/profile`**.
3. `SUPPRESS_RE` missed `# mypy: ignore-errors`, `/*nolint*/`, `//lint:ignore`, `@ts-nocheck`, `#[allow(`, `# pyright: ignore` -> **All added & tested**.
4. `comment-guard.py` missed lowercase `// todo`, `temporary fix`, `暂时先这样`, `.sql`, and `.rb` -> **All fixed & tested**.
5. `run_py` failed offline (`403 Forbidden` via `uv --with pytest`) when `pytest` was missing -> **Fixed via `--offline` cache check returning clean `127`**.
6. `engine/*.json` drifted on day 1 (`tool-policy.json` omitted `cmd/**`, `go.mod`, `.gitleaks.toml`) & `verify.sh` never checked Schema -> **Pruned dead JSONs, moved `verify-report.schema.json` into `.guardrails/` with live self-validation**.

*(Also evaluated `cloudflare/security-audit-skill`: rejected its 5,276-LoC multi-wave hunter/critic overhead, adapted its `confirmed`/`needs_validation`/`rejected` discipline into v0.4.1's 3-state `evidence-audit.md` and live schema validation.)*

---

## 3. v0.4.1 Automated Test Coverage & Static Token Footprint

`tests/guardrail-selftest/run.sh` passes **108 / 0 fail / 2 TS skips locally** (**110 cases, 0 skips enforced in CI**), covering every v0.4.1 gate, `high_risk_paths` escalation (`audit_required: true`), all 6 red-team bypass regressions, installer adapter isolation, `--markdown-only`, line budgets (`SKILL.md` 17L, `profiles` 18–23L, `procedures` 12–18L, `adapters` 25–26L), and `HUMAN-ONLY` isolation across all 19 human docs.

| Surface (v0.4.1) | Files Loaded per Session | Measured Size (`~0.9/CJK + other/3.5`) |
| :--- | :--- | :--- |
| **Skill master router** (`SKILL.md`) | 1 file (17 lines) | 1,305 B / **~362 tokens** |
| **Single profile** (`standard.md` OR `strict.md`) | **1 file only** (18–23 lines) | 1,825–2,235 B / **~519–625 tokens** |
| **Single-harness adapter** (`gemini`/`claude`/`codex`) | **1 file only** (25–26 lines) | 2,058–2,467 B / **~580–691 tokens** |
| **On-demand procedures** (`5` files) | 1 per phase (12–18 lines) | 1,281–1,780 B / **~351–487 tokens** each |
| **Live schema** (`.guardrails/verify-report.schema.json`) | 1 file (97 lines) | 1,970 B / **~563 tokens** (executed deterministically by `verify.sh`) |

---

## 4. Reproduce & Evidence Index

```bash
bash tests/guardrail-selftest/run.sh
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

- [v0.2.0 Reality Audit](../audit/v2-reality-audit.md) · [v0.2.0 Sandbox Probe](../audit/v2-sandbox-evidence.md) · [v0.2 Matrix Archive](verification-matrix-v2-archive.md)
- [v0.3.0 Redesign Proposal](../audit/v3-redesign-proposal.md) · [v0.3.0 Infra Verification](../audit/v3-infra-evidence.md) · [v0.3.0 Cold-Start Dogfood Forensics](../audit/v3-dogfood-report.md)
- [Lauren Tan Methodology Study](../research/lauren-poteto-study.md) · [Architect Learning Roadmap](../learning-roadmap.md)
