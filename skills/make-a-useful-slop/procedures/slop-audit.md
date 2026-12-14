# slop-audit

Critique must rest on real execution and usage evidence. Main session finishes mechanical verification first; read-only reviewer focuses exclusively on product usability, sustained-use gaps, and code defects. AI fixes bugs itself and escalates only product trade-offs.

## 1. Triage & Non-Overlapping Roles
1. **Existing repo / scope creep triage**: On an existing repo lacking `docs/spec/01-scope.md`, or when scope is visibly bloating, run `procedures/product-critique.md` "Existing Project" before auditing code.
2. **No duplicate work between verification and review**:
   - **Main-session verification**: Follow `docs/spec/verify-playbook.md` (generate via `verify-forge.md` if missing) to run full tests, linters, `maus-gate verify` (when required), and normal playbook flows directly in the main session (do not spawn a separate test-runner subagent). If `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/habits.json` contains enabled user rejection-habit rules, self-check and rework obvious violations before reporting (never skipping human product or security checkpoints). Start each verification run by overwriting `artifacts/verify-output.log` with header `HEAD <git rev-parse HEAD> clean|dirty` (avoiding unbounded multi-run growth), then pipe commands via `cmd 2>&1 | tee -a artifacts/verify-output.log` (never hand-write log summaries). Inspect tail + `artifacts/verify-report.json`, and pass paths to the reviewer. Never fake E2E with custom in-memory mocks; note any missing real environment explicitly.
   - **Review pack**: Before spawning review, run `python3 <skill-dir>/tools/review_pack.py --repo . --base <pre-task-sha>` (fallback: `$MAKEAUSEFULSLOP_HOME/skills/make-a-useful-slop/tools/`; writes `artifacts/review-pack.md` with stats, touched functions, and evidence status—strictly an index, never include coder commentary). Under markdown-only installs, locate changes via `git diff --stat`.
   - **Read-only reviewer (strict order)**: Read `artifacts/review-pack.md`, verify `artifacts/verify-output.log` matches current `HEAD` + `artifacts/verify-report.json`, **skip re-running already-passed normal-flow checks**, and follow section 2 BEFORE reading `docs/spec/decisions.md` so prior rationale never biases defect discovery.

## 2. Five UX Checks + Substance Audit (Order: UX First, Then Diff)
1. **5 UX checks (hard as security bugs; reproducible failure = `BLOCK`)**:
   - **Edit & undo mistakes**: Misentered values or dirty records can be edited, undone, or cleanly deleted.
   - **Sustained / repeat use**: Verify week-2 flows (empty state, rollover, cancel-and-restore, many records).
   - **First-screen visibility (real viewport for UI)**: Verify core actions and summary sit above the fold, not pushed down by banners or long forms.
   - **Actionable errors**: Normal errors name the field + fix while keeping typed values.
   - **Cut bloat, not core CRUD**: Cap top-level concepts and dead stubs without stripping edit/delete.
2. **Substance & instruction-compliance check**: Compare delivered changes directly against user goals and negative constraints; mark shell-swapped toy previews, parenthetical defensive-excuse copy echoing AI rules, and redundant card "View Detail" buttons as `BLOCK` (not `NEEDS_DECISION`).
3. **Inspect `git diff <diff_base>..HEAD` & tests (read `decisions.md` last)**: Include `git diff --stat` and line counts. Flag useless wrappers, `02-arch.md` violations, swallowed errors, N+1 queries, shallow tests, and workaround comments; filter intentional trade-offs against `docs/spec/decisions.md` only after collecting raw findings.
4. **On-demand overlays**: Overlay `procedures/security-check.md` **only** when touching auth/permissions/money/privacy/public writes with `security:full` subscribed, or `audit_required == true`. If `prompt` is subscribed and `prompt-budget`-limited files changed, overlay `prompt-check.md` section 3. If `ui` is subscribed with `docs/spec/03-frontend-pack.md`, cross-check BOTH source-blind reports (`procedures/frontend-visual-review.md` visual vetoes and `procedures/peo-walkthrough.md` UX walkthrough) against `decisions.md`, inspect `frontend-craft.md` section 8 captures/copy, and build `artifacts/audit-board.html` via `ui_audit_board.py`.

## 3. Compact Output, Self-Fix & Max 2 Review Rounds (AI-only labels; translate for user)
- **Compact structured findings only**: Omit prose recaps; output only `verdict`, `commit/range`, and compact bullets (`[severity] location — repro command/evidence -> expected vs actual`).
- **`BLOCK` (attach executable repro or real-viewport coordinates; never speculate)**: AI fixes and re-submits for round-2 by **continuing/messaging the same reviewer session** with incremental `git diff <prev_sha>..HEAD` + fresh `artifacts/verify-output.log` and `verify-report.json`.
- **`NEEDS_DECISION`**: Unreproducible disagreements, missing env, or product trade-offs -> format as Decisions for the user.
- **`PASS`**: Zero `BLOCK` and zero `NEEDS_DECISION`. Record `track: eng` score (0–10, evidence-based) via `record_review_score` when available.
