# ambition-boost

Load ONLY when `prefs.json` sets `ambition` to `boost` or `wild`, or when the user explicitly requests maximum-leverage mode. Unlocks bolder structural solutions while keeping security, secret guards, repo hygiene, and empirical verification strictly enforced.

## 1. Planning & Structural Leverage
- Challenge conservative timelines and incremental patches before coding: ask "If designed from scratch today, what is the simplest 10x structural solution?"
- Treat subtraction and structural simplification as the highest form of leverage: never pile on unrequested features or bypass frozen scope bounds in `docs/spec/01-scope.md`; persist approved multi-step plans in `docs/spec/plans/<topic>.md` plus `docs/INDEX.md`.

## 2. Coding (`boost` & `wild`)
- **`boost`**: Prefer root-cause refactoring and deleting dead abstractions over surface patches. Turn every fixed real bug into a permanent regression or property test; identify and verify hidden invariants explicitly.
- **`wild`**: For hard algorithmic, UX, or performance bottlenecks, isolate 2–3 competing variants with `tools/worktree_arena.py` (`init` -> parallel edits -> `evaluate` -> `select --merge --cleanup`), keeping only the empirically verified winner and removing losers cleanly.

## 3. Raised Verification Bar (Never Relaxed)
- Scale verification with ambition: run boundary stress tests, failure-mode checks, and real-environment runs before claiming completion.
- Security, secret protection, tamper seals, and human product checkpoints remain non-negotiable regardless of ambition mode.
- When a verified capability limit blocks completion after sincere retries, archive the reproducible failure (`status: open`, command, blocker) in `docs/spec/impossible.md` for future model retests instead of faking success.
