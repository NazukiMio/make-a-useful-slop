# slop-audit

Independent review rests on real execution and usage evidence. The main session finishes mechanical verification first; the read-only reviewer focuses exclusively on product usability, sustained-use gaps, and real code defects. AI fixes reproducible defects autonomously and escalates only product trade-offs.

**Audit of an existing repo (the user asked for an opinion, not a change)**: report only and change no code; fix after the user decides. There is no diff, so skip `review_pack.py` and the diff steps; run the main flow, then apply Section 2 to the entry points and core files, and name the parts you did not open. The main session may do this itself; say so in the report. Record the score with `scope: repo`. The log and `review.json` steps below do not apply.

**Review of a change (default)**: covers this change only, committed or not. Never ask the user to commit first. A result belongs to the content id of the files (`maus-gate content`, or `content_id` in `artifacts/verify-report.json`): committing them unchanged keeps it, any later edit ends it. Record the score with `scope: change`. When the user only asks for the review ("check this before I commit"), change no code, and the main session may review it alone; say so. Still run `maus-gate verify`, write `artifacts/review.json` and record the score: these are MAUS's own records in `artifacts/` and `.maus/`, not code changes, and without them the result cannot follow the files into the commit.

## 1. Triage & Non-Overlapping Roles

1. **Existing repo / scope creep triage**: On an existing repo with visible bloat (or lacking scope clarity), run `procedures/product-critique.md` "Existing Project" before auditing code.
2. **Main-session verification (run first, directly in main session)**:
   - Run full tests, linters, `maus-gate verify` (when required), and normal playbook flows (`docs/spec/verify-playbook.md` when present) directly in the main session — never spawn a separate test-runner subagent.
   - Start the review only when `artifacts/verify-output.log` is for the current files (`artifacts/review-pack.md` says so under Evidence). Require a matching `artifacts/verify-report.json` too only when `delivery` is active or `maus-gate verify` was run.
   - Run `python3 <skill-dir>/tools/review_pack.py --repo . --base <pre-task-sha>` (covers uncommitted and new files; writes `artifacts/review-pack.md` strictly as a factual index, with zero coder commentary) before spawning review. Under markdown-only installs, locate changes via `git diff --stat <pre-task-sha>` and `git status --short`.
3. **Read-only reviewer (strict order)**:
   - Read `artifacts/review-pack.md` (or `git diff --stat <pre-task-sha>` plus `git status --short` when there is none), verify `artifacts/verify-output.log` (and `artifacts/verify-report.json`, when required above) is for the current files, and **skip re-running already-passed normal-flow checks**.
   - Complete Section 2 **before** reading `docs/spec/decisions.md` so prior rationale never biases defect discovery.

## 2. Five UX Checks + Substance Audit (UX First, Then Diff)

1. **Five UX checks (reproducible failure = `BLOCK`)**:
   - **Edit & undo mistakes**: Misentered values or dirty records can be edited, undone, or cleanly deleted.
   - **Sustained / repeat use**: Verify repeat-use flows (empty state, rollover, cancel-and-restore, many records).
   - **First-screen visibility (real viewport for UI)**: Core actions and summary sit above the fold, not pushed down by banners or long forms.
   - **Actionable errors**: Normal errors name the field and fix while keeping typed values.
   - **Cut bloat, not core CRUD**: Cap top-level concepts and dead stubs without stripping edit/delete.

2. **Substance & instruction-compliance check**:
   - Compare delivered changes against user goals and hard constraints.
   - Flag shell-swapped toy previews, parenthetical defensive-excuse copy echoing AI rules, and redundant card "View Detail" buttons as `BLOCK` (not `NEEDS_DECISION`).

3. **Inspect `git diff <diff_base>`, new untracked files & tests (read `decisions.md` last)**:
   - Include `git diff --stat` and line counts.
   - Flag useless wrappers, stealth aliases/shims/fallbacks left behind from refactors, architecture violations, swallowed errors, N+1 queries, shallow or weakened/mocked tests, and workaround comments; filter intentional trade-offs against `docs/spec/decisions.md` only after collecting raw findings.
   - For high-impact regressions, run an **adversarial disprove check**: ask the reviewer specifically to try to disprove the proposed root-cause diagnosis before shipping the fix.
   - For visual bugs, verify that the before-fix view/interaction was saved and the exact same interaction was repeated after the fix.

4. **On-demand overlays**:
   - `security:full` (when touching auth/permissions/money/privacy/public writes or `audit_required == true`): overlay `procedures/security-check.md`.
   - `prompt` (when editing prompt/skill files): run its machine check and read for clashes and dead pointers (`procedures/prompt-check.md` sections 1 and 2).
   - `ui` (when `docs/spec/03-frontend-pack.md` exists): cross-check visual review (`procedures/frontend-visual-review.md`) against `decisions.md` and inspect `frontend-craft.md` captures.

## 3. Compact Output, Self-Fix & Max 2 Review Rounds

- **Findings first, score last**: Output `verdict`, the content id and base, then one bullet per finding (`[severity] location — steps or command that reproduce it -> expected vs actual; who it hurts; smallest fix`), and **one explicit line on what the review/checks did not cover**.
- **Suspected**: what you could not reproduce goes in its own list, says what would settle it, and never lowers the score or blocks.
- **`BLOCK`** (must attach executable repro or real-viewport coordinates): Main session fixes and re-submits round-2 to the same reviewer with a fresh review pack and `artifacts/verify-output.log` (and `verify-report.json`, when required above). Round 2 reruns the same reproduction steps for each finding and answers fixed or not fixed, then checks what the fixes touched; it does not start a new score from scratch.
- **`NEEDS_DECISION`**: Missing env or product trade-offs -> format as Decisions for the user.
- **`PASS`**: Zero `BLOCK` and zero `NEEDS_DECISION`. Record `track: eng` score via `record_review_score` when available.
- **Engineering score (0–10)**: covers code, tests and safety only, never whether the product is worth having (`procedures/product-score.md`). 6 = passes, main flow really run. 7–8 = edge cases, repeat use and failure recovery run too. 9–10 = also held up in long real use. Start at 6 and add only for evidence you name. A round that does not pass is recorded below 6.
- **Review record**: After the final round, the main session writes `artifacts/review.json` as `{"content_id": "<maus-gate content>", "reviewer": "<agent or tool>", "verdict": "PASS|BLOCK|NEEDS_DECISION"}`. Any reviewer or review tool counts; the end-of-turn check only looks for a record of the current files.
