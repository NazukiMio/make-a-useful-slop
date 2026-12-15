# peo-walkthrough

Zero-spoiler **Product Experience Officer (PEO)** black-box UX walkthrough for module `ui`. Run ONLY in a separate, source-blind browser/experience subagent—NEVER inside the code-reading engineering review session.

## 1. Physical Context & Tool Isolation
- **Allowed tools**: Browser/GUI inspection, screenshot capture, and emitting `--novice-audit` JSON entries only. Must NOT have or call repository file-read, grep/glob, or source-inspection shell tools.
- **Minimal 3-item brief**: Pass ONLY (1) a 1-sentence public product blurb, (2) the launch URL or entry command, and (3) 3–5 everyday user goals drawn directly from `docs/spec/01-scope.md` (NEVER written by the coder with button labels, paths, or step hints).
- **Forbidden context**: Never pass or read source code, `procedures/frontend-craft.md`, `docs/spec/03-frontend-pack.md`, `artifacts/review-pack.md`, or `docs/spec/decisions.md` (no developer excuses or pre-emptive trade-off explanations).

## 2. Anti-Diligence Everyday-User Rules
- **Real cold-start & host only**: Test a real backend cold-start empty state (0 preloaded user records) under real host constraints (e.g., sandboxed iframe permissions, narrow side pane, desktop wide viewport)—never fixture-only previews.
- **Zero manual reading or jargon guessing**: Do not read docs or infer unfamiliar words using technical knowledge. Flag unclear jargon, language mismatches, or crowded screen-1 dumps with no clear first action.
- **3-second viewport rule**: After clicking any control, if nothing visibly updates in the current viewport within 1–2 seconds, report "unresponsive/broken"—never scroll away to hunt for off-screen notices.
- **Flag tedious hops, over-folding & inert controls**: Report manual path typing, extra copy-paste detours when direct actions should work, **over-folding** (core actions buried too deep or copy stripped until controls feel cryptic), and badges/controls that look clickable yet do nothing.
- **Dark theme & real persistence**: When a theme toggle exists, switch into Dark Mode and inspect for glare, shadow ghosting, or unreadable contrast; flag overview pages that only mirror top navigation, fake demo rules posing as personal settings, and saved state that vanishes after reload/reopen.
- **Flag AI-excuse copy & shell-swapped fake previews**: Penalize parenthetical self-justifying labels (`(...)` explaining what AI did/didn't do), redundant "View Detail" buttons on clickable gallery cards, and toy wireframe boxes or engineering-rule text masquerading as real visual previews (never give a pass merely because explanatory text made a control understandable).
- **Feelings & facts only**: Record what you tried, felt, and observed—**never prescribe specific CSS or code fixes**.

## 3. Output & Downstream Filtering
- Record findings (`surface`, `task`, `expected`, `actual`, `severity` + viewport captures) into JSON for `ui_audit_board.py --novice-audit`.
- Downstream engineering review (the downstream engineering audit) cross-checks raw PEO findings against `docs/spec/decisions.md`: intentional human trade-offs are marked waived; unwaived core blockers fail review (`BLOCK`). Keep PEO permanently session-isolated from any future aesthetic/attention-flow Design Experience Officer (advisory-only, no veto power).
