# verify-forge

Create a repeatable from-scratch verification playbook at `docs/spec/verify-playbook.md` for iterative repos: guards core UX against dead stubs and lets main-session verification finish normal flows so the reviewer focuses on destructive edge cases.

## 1. Generate Playbook (<=120 lines)
1. **Inspect before asking**: Check launch scripts, entry points, ports, CLI/Web flags, and data init; never ask if already clear from the repo.
2. **Write 4 sections into `docs/spec/verify-playbook.md`**:
   - **Core experience & feature caps (<=8 lines)**: 1-sentence core experience, non-negotiable guardrails, and caps on **top-level concepts / top nav pages / heavy external deps / dead UI stubs (must be 0)**. **Never cap basic CRUD (create, edit, delete, undo)** on core data.
   - **Start & cleanup**: One-line start/stop commands with isolated temp ports/data dirs and cleanup.
   - **Main flow, zero-doc first use, sustained use**:
     1. **Zero-doc first use (real viewport for UI)**: Launch with defaults from a **real backend cold-start (0 preloaded records)** under real host constraints (never mock-only fixtures); confirm core actions work above the fold within 10s, zero dead stubs, navigation fits the task without fighting core content, errors/toasts stay perceivable in-viewport, continuous typing keeps focus, primary actions trigger real side effects (or usable in-viewport fallbacks), and bad input shows plain actionable guidance;
     2. **Edit & undo + sustained use**: Exercise edit-correction, delete/undo, rollover/state-recovery, and persistence across restart;
     3. **`[KEEP]` boundary flows**: Normal and critical edge steps for remaining agreed core features.
   - **Evidence capture**: Record exit codes, HTTP/CLI output, and viewport screenshots/coordinates; explicitly note any unavailable environment.
3. **Self-test from scratch**: Run the playbook once in a clean temp environment and clean up. Optional host-local pointer (<=15 lines) links to the playbook path without duplicating steps.

## 2. Keep in Sync
Update `docs/spec/verify-playbook.md` in the same task whenever adding features, applying "After First Working Version" UX fixes, changing entry points, or updating acceptance examples.
