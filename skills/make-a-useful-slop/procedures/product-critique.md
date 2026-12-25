# product-critique

Keep products focused and prevent human scope creep without slowing down clear work. At real milestones, diagnose first and present **1–3 focused Decisions** with recommended options.

## 1. Ambiguity-Gated Start (Before Coding)

Do **not** force a questionnaire when the user's goal is already clear.

- **Start building immediately** when:
  - The user gave a clear direction or concrete specification, OR
  - The user is exploring/prototyping an idea ("a working prototype is the fastest spec").
- **Pause and ask 1–2 Decisions first** ONLY when:
  - There is **material ambiguity** (two reasonable interpretations would produce completely different software), OR
  - There is an **irreversible high-cost fork** (data schema/storage choice, auth/money/privacy boundary, or destructive action).
- **Worth building at all?** Before the first build of a new project or major feature, answer `edge` and `script` from `procedures/product-score.md` for yourself, looking outside first (`procedures/research.md`). If a ready tool, or a short script the agent writes plus a schedule, would cover the need, say so up front with the link or a sketch, as one Decision. If the user still wants to build, do not ask again.
- When pausing to clarify (`critique:brief` or `critique:full`):
  - Restate the real problem and core workflow in 3–5 plain sentences.
  - Run a 10-second security screen (skip security checks if there is no auth, permissions, money, privacy, or public writes).
  - Flag obvious vanity/fake requirements (`[KEEP]` / `[CUT]`) and ask at most 1–2 concrete Decisions.
- **Inline Task Brief (for non-trivial Ship work — replaces heavy upfront spec files)**:
  - Before editing on a non-trivial task, print a concise 6-part inline brief (skip for trivial 1-line fixes):
    - **Goal**: desired outcome in 1–2 sentences (result, not intermediate steps).
    - **Non-goals & Constraints**: explicit paths/systems not to touch, plus **Autonomous choices** (decisions allowed without interrupting the user).
    - **Done when**: observable conditions (with numbers where possible).
    - **Proof command**: the exact command that proves `Done when` (never generic "run the tests").
  - Save **Done when** and **Proof command** to `artifacts/brief.json` as `{"goal": "...", "done_when": ["..."], "proof": ["<command>"]}`. `maus-gate verify` runs exactly these commands plus `.maus/policy.json` `verify` defaults; it no longer guesses how the repo tests itself. Add `"proof_labels": {"<command>": "<what it proves, in the user's words>"}` so the user can read the result.
    - **If blocked**: change approach within scope and continue; finish unblocked parts and report blockers; ask before substituting a different deliverable.
- **Lightweight persistence (no mandatory 5-doc upfront ceremony)**:
  - Always log settled product/scope choices in `docs/spec/decisions.md`.
  - **Code and tests win**: if docs disagree with current code, fix the docs; skip doc updates on small tasks that teach nothing durable.
  - Only create `docs/spec/plans/<topic>.md` (and register in `docs/INDEX.md`) for multi-step or cross-session work.
  - Keep `docs/spec/01-scope.md` and `docs/spec/02-arch.md` optional/on-demand for larger projects (maintain `02-arch.md` tables when `structure` is subscribed).
  - **Plan hygiene**: Rebut rejected ideas in chat (or `decisions.md`), never as "never do X" bans inside coder-facing specs unless bounding an existing feature.

## 2. Three High-Leverage Checkpoints

1. **First Working Version**:
   - Before reporting it, test the main flow like an impatient user who skipped the docs: check first-screen core action visibility, plain actionable errors, and edit/undo recovery. Fix what falls inside the requested scope.
   - Keep working through the requested scope; include how to try it plus 1–3 highest-impact UX suggestions (with recommendations) in the delivery report.

2. **Scope Creep (mid-build)**:
   - When an unplanned top-level concept, heavy dependency, or "while we're here" settings page pops up before the core flow works smoothly, pause briefly, show the impact on the main flow in <=5 lines, and ask:
     - `A (Recommended)`: Park it in `docs/spec/deferred.md` (`<!-- COLD-STORAGE: DO NOT LOAD UNLESS HUMAN EXPLICITLY ASKS -->`)
     - `B`: Build it now instead.

3. **Same Issue Reworked >=2 Times**:
   - Stop applying one-line patches. Turn the recurring failure into a permanent regression/property test, type boundary, or lint rule (see `procedures/guardrail-forger.md` §2) rather than adding prose notes.

## 3. Existing Project Audit

When auditing an existing repo (or before a major expansion):
- If the user explicitly asked for an audit/review, proceed directly without re-asking. Otherwise ask once whether to inspect direction and bloat first.
- Restate what the repo does and its core workflow in 3–5 plain sentences (label code-inferred guesses explicitly).
- Inspect real entry points and live runs; classify findings into `[KEEP]`, `[BROKEN_CORE]`, or `[CUT_CANDIDATE]` as `NEEDS_DECISION` (translate to plain words for the user). Never delete or alter code before the user decides.

### Is it worth having?

Follow `procedures/product-score.md`: eight questions with evidence, a strict score and advice for every weak answer.

## 4. Decisions, Reporting & Unattended Mode

- **Hard question cap**: Ask 1–3 product multiple-choice Decisions max, each with consequences and a recommended option so the user can reply "use recommendations". Never paste raw lint or SHA logs.
- **Plain impact first**: Lead with user impact. Translate internal tags (`BLOCK`, `NEEDS_DECISION`, `PASS`, `[KEEP]`/`[CUT_CANDIDATE]`) into plain language per `prefs.json`. Rewrite reviewer output into the user's tone — never forward raw internal tags.
- **Decision log** (`docs/spec/decisions.md`): Append `| Date | Decision | Reason | Supersedes Row |` for product/scope decisions; supersede by appending rather than editing past rows.
- **Unattended mode** (when the user is away): Fix reproducible `BLOCK` defects autonomously, never delete agreed features or add unplanned ones, park scope creep in `docs/spec/deferred.md`, and batch `[CUT_CANDIDATE]` / direction choices into Decisions for when the user returns.
