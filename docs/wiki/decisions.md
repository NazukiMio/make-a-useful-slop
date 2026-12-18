# Key Architectural Decisions

Full chronological ledger: [docs/spec/decisions.md](../spec/decisions.md). Active v1.0 roadmap: [docs/spec/plans/v1.0-slim-harness-plan.md](../spec/plans/v1.0-slim-harness-plan.md).

- **2026-12-12 — Frozen Runtime Architecture**: Package guardrails, templates, tools, shared hooks, and Studio into one user-local frozen runtime (`~/.local/share/maus/runtime/`) shared by Antigravity, Claude Code, and Codex, avoiding duplicate copies and protecting active sessions from in-progress repo edits.
- **2026-12-13 — Positive-Framing Spec Hygiene**: Rebut rejected ideas in chat or `decisions.md`, never as "never do X" bans inside coder-facing specs unless bounding an existing feature, to avoid diluting model attention.
- **2026-12-17 / 2026-12-18 — v1.0 Slim Harness Direction (`refactor/v1.0-slim-harness`)**:
  - **Two-speed Explore / Ship modes**: Zero-friction prototyping in Explore (only secret protection active, no Stop-hook bounce); deterministic gates & evidence-first review in Ship.
  - **Single-agent first**: Removed default `/swarm` and cheap-model delegation from adapters and `team.md`.
  - **Unpacked prose & ambiguity-gated questions**: Relaxed artificial 32/35-line caps that forced compressed pseudo-DSL; only pause to ask 1–2 questions on material ambiguity or irreversible high-cost forks.
  - **Pruned 9 obsolete tools/procedures** (Batch 2): Removed `harness_probe`, `maus_debug`, `ui_audit_board`, `profile_bundle`, `model-routing`, `lang-forge`, `plugin-forge`, `peo-walkthrough`, `dev-debug`; turned `prompt-check` into an on-demand auditor/trimmer.
  - **Reframe & Ambition Spells** (Batch 3): Inverted `spokesperson` into a minimal domain-terminology Reframe guard (no buzzword inflation, keep premise critique); rebuilt `ambition-boost` into 4 concrete, verifier-gated operators.
  - **UI Dual Pillars** (Batch 4): Kept physical runtime checks (`ui_runtime_check.py`) + Artboard/Canvas spatial coordinate annotation as core strengths; split aesthetic anti-slop bans into optional `procedures/ui-anti-slop-taste.md`; removed retired debug/routing/profile_bundle MCP handlers (-254 lines in `maus_mcp_server.py`).
  - **Zero-Config Erosion Radar & External Hard Runner** (Batch 5–6): Added `tools/maus_erosion.py` (god functions, source-level circular imports, test-tampering detector), `procedures/graduate.md` (prototype-to-production graduation), and `tools/hard_verify_runner.py` (deterministic external verification runner for open-weight models and persistent loops).
  - **Studio UI Sync (`4bc1756`)**: Removed retired `#top-backup`/`#m-backup`, `#s-routing-fold`, and `#s-dev-fold`/`#m-debug` UI + store/adapter dead code (-608 lines), renamed overview card to 「工作台概览」 showing live Reframe status, aligned `light`/`explore` label to 「探索」, and rebuilt `src/studio/studio.html` to `433.1 KiB`.
