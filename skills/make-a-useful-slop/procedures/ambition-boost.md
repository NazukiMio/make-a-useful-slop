# ambition-boost (On-Demand Ambition Spells)

Load **on demand** when the user explicitly wants to break out of conservative local patching and push a module's structural ceiling — never as a noisy background pep-talk on routine edits.

**Core principle**: Extreme goals ("delete half the code without breaking anything", "make it 10x faster") are **search-direction amplifiers**, not blind acceptance criteria. **Hard prerequisite**: never run an autonomous extreme loop unless there is a **real, read-only verifier that can fail** (tests, benchmarks, or invariant checks).

## Four Concrete Ambition Spells

Pick the specific operator that fits the problem:

1. **Half-Codebase Subtraction (Structural Simplification)**
   - Goal: *"Delete redundant abstractions, wrappers, and dead paths — cut complexity sharply while keeping every real user flow and test passing."*
   - Rule: **`Simpler wins`** — deleting code while keeping behavior and metrics equal or better is the highest-leverage win. Never leave behind stealth aliases, shims, or legacy fallbacks.

2. **Invariant Blast & Property Tests**
   - Goal: *"Identify every implicit invariant in this module, convert past bugs into permanent regression/property tests, and either prove each edge case holds or produce a concrete failing counterexample."*
   - Rule: Never mock away the core invariant or weaken an assertion to turn a test green.

3. **Metric-Driven Optimization Loop (Single-Number Push)**
   - Fit **only** when one command prints one comparable number (latency, bundle size, test time, benchmark score) and each try takes minutes. **Never** use for subjective visual/copy work or production/real-money targets.
   - Setup:
     - Lock a **read-only judge** (the metric script, scoring tests, and benchmark data must never be edited by the loop).
     - Work on an isolated branch from a clean tree; log tries to an untracked `results.tsv` (`commit`, `metric`, `seconds`, `status`, `description`).
     - Run baseline first (`keep`), then iterate: **one hypothesis -> one commit -> run judge to `run.log` -> keep ONLY if metric improves (or stays equal with simpler code), otherwise `git reset --hard` to the last kept commit**.
   - End with full test suite verification on the winning commit.

4. **Worktree Arena Bake-Off (Parallel Isolated Candidates)**
   - For hard architectural, algorithmic, or performance bottlenecks where two radically different designs compete, use `tools/worktree_arena.py` (`init` -> isolated edits -> `evaluate` -> `select --merge --cleanup`).
   - Keep only the empirically verified winner and delete losing worktrees cleanly.

## Non-Negotiable Boundaries & Capability Log

- Security, secret protection, tamper seals, and human product checkpoints are never relaxed during extreme runs.
- When a verified capability limit blocks completion after sincere retries, record the reproducible failure (`status: open`, exact command, blocker) in `docs/spec/impossible.md` for future model retests instead of faking success.
