# slop-audit

Critique must rest on real execution and usage evidence. Main session finishes mechanical verification first; read-only reviewer focuses exclusively on product usability, sustained-use gaps, and code defects. AI fixes bugs itself and escalates only product trade-offs.

## 1. Triage & Non-Overlapping Roles
1. **Existing repo / scope creep triage**: On an existing repo lacking `docs/spec/01-scope.md`, or when scope is visibly bloating, run `procedures/product-critique.md` "Existing Project" before auditing code.
2. **No duplicate work between verification and review**:
   - **Main-session verification**: Follow `docs/spec/verify-playbook.md` (generate via `verify-forge.md` if missing) to run full tests, linters, `.guardrails/verify.sh` (when required), and normal playbook flows directly in the main session (do not spawn a separate test-runner subagent). Start each verification run by overwriting `artifacts/verify-output.log` with header `HEAD <git rev-parse HEAD> clean|dirty` (avoiding unbounded multi-run growth), then pipe commands via `cmd 2>&1 | tee -a artifacts/verify-output.log` (never hand-write log summaries). Inspect tail + `artifacts/verify-report.json`, and pass paths to the reviewer. Never fake E2E with custom in-memory mocks; note any missing real environment explicitly.
   - **Review pack**: Before spawning review, run `python3 <skill-dir>/tools/review_pack.py --repo . --base <pre-task-sha>` (fallback: `$MAKEAUSEFULSLOP_HOME/skills/make-a-useful-slop/tools/`; zero tokens, writes `artifacts/review-pack.md` with version, diff stats, touched functions, tests, run info, and evidence status) and pass its path to the reviewer. Under markdown-only installs, skip and instruct reviewer to locate changes via `git diff --stat`. Pack is an index only—never include coder commentary.
   - **Read-only reviewer**: Read `artifacts/review-pack.md`, verify `artifacts/verify-output.log` matches current `HEAD` (don't trust summaries blindly), **skip re-running already-passed normal-flow checks**, and focus on the 5 UX checks + destructive edge cases + code defects below.

## 2. Five UX Checks + Code Audit (Order: UX First, Then Diff)
1. **5 UX checks (hard as security bugs; reproducible failure = `BLOCK`)**:
   - **Edit & undo mistakes**: Can a misentered amount/date/param or dirty record be edited, undone, or cleanly deleted (no orphaned "cancelled" junk)?
   - **Sustained / repeat use**: Test beyond first creation—week 2 / month 2 flows (rollover, cancel-and-restore, empty state, many records).
   - **First-screen visibility (real viewport required for UI)**: Verify in a real browser/desktop viewport that core actions and summary sit above the fold, not pushed down by empty charts, banners, decorative cards, or optional long forms.
   - **Actionable errors**: Normal input errors must state which field failed + how to fix it while preserving typed values (never hide normal errors in the name of security).
   - **Cut bloat, not core CRUD**: Cap top-level concepts, nav menus, heavy external deps, and dead UI stubs—never strip basic edit/delete to shrink route counts.
2. **Inspect `git diff <diff_base>..HEAD` & tests**: Include `git diff --stat` and line counts. Flag useless wrapper abstractions, `02-arch.md` dependency violations, swallowed errors, N+1 queries, missing idempotency, ASCII/normal-flow-only tests, shallow tests masking stubs, and misleading/workaround comments.
3. **On-demand overlays**: Overlay `procedures/security-check.md` **only** when touching auth/permissions/money/privacy/public writes with `security:full` subscribed, or `audit_required == true` (with `security:light` only, main session self-checks the Light Checklist; reviewer skips it). If `prompt` is subscribed and `prompt-budget`-limited files changed, overlay `prompt-check.md` section 3. If `ui` is subscribed with `docs/spec/03-frontend-pack.md` and screenshots, check style drift, crowding/whitespace, and AI-sounding UI copy on those captures and build `artifacts/audit-board.html` via `<skill-dir>/tools/ui_audit_board.py`.

## 3. Self-Fix & Max 2 Review Rounds (AI-only labels; translate per user's report tier before replying)
- **`BLOCK` (must attach executable repro evidence or real-viewport screenshot/coordinates; never speculation)**: AI fixes and re-submits for round-2 re-review (may continue/message the same reviewer with incremental `git diff <prev_sha>..HEAD` + fresh `artifacts/verify-output.log` and `verify-report.json`); do not bother user with half-baked fixes.
- **`NEEDS_DECISION`**: Unreproducible disagreements, missing environment, or product/scope trade-offs -> format as Decisions for the user.
- **`PASS`**: Zero `BLOCK` and zero `NEEDS_DECISION`. State reviewed SHA/range, evidence verified, and UX findings.
