# prompt-check

Prompt budget check (module `prompt`, opt-in on any package): for repos whose product is AI-facing text (skills, prompt libraries, persistent AI instruction files). Gate enforces size/token caps and wording rules at zero tokens; editing covered files adds a review checklist and smoke test. No numeric scoring.

## 1. Initial Rules (`.maus/prompt-budget`, written after user approval)
One rule per line: `limit <glob> <lines|-> <chars|-> [<tokens|->]` (last matching `limit` wins; `<tokens|->` uses the offline CJK+ASCII token estimator in `maus-gate prompt-check`, optional 3rd cap for backward compatibility), `deny <glob> <regex>` (forbidden), `need <glob> <regex>` (required). Starting defaults:

| File type | Lines | Est. tokens |
| :--- | :--- | :--- |
| Always-triggered entry (e.g. root skill entry) | 40–80 | 1200–1600 |
| Always-loaded persistent instruction file | 80–120 | 1500–2000 |
| On-demand sub-file / procedure | 60–150 | 1200–2200 |
| App runtime model prompt | 100–200 | 2000–3000 |

- Run `maus-gate prompt-check --stats` to inspect current line/char/token counts. If an existing file exceeds defaults, add a temporary rounded per-file `limit` at the bottom so commits aren't blocked today, and flag oversized files for compression in Decisions.
- Add `deny` rules for internal labels in user-facing output or client-specific tool names in shared files; add `need` rules for critical cross-file wiring.
- Gate runs `prompt-check.py --staged` on commit (staged files only); `maus-gate verify` checks all files and reports stale rules matching no file. For prompt structure audits, exclude human docs via `resources/templates/promptignore.default` seeded into `.maus/promptignore`.

## 2. When Over Limit
1. Compress first: delete repetition, move rare-branch prose into on-demand files, and state clearly in the entry when to load them.
2. Raise cap only if irreducible (gate-blocked, may ask immediately; if unattended, compress only and stop uncommitted with a note): state which file, current vs proposed cap (typically <= +20%), and why it cannot shrink in Decisions. Edit `.maus/prompt-budget` only after user approval (plugin confirms again; reseal via `maus-gate reseal` if sealed) and log 1 row in `decisions.md`. Never silently raise limits or split into unread fragments.

Sections 3–4 run only for new features, new sections, or restructuring; typos and 1–2 line tweaks rely on the gate alone.
## 3. Review Checklist (when editing `limit`-covered files; reviewer overlays under `review`, else main session self-checks)
- **Contradictions**: Two files prescribe conflicting behavior, or entry says "load one" while another says "layer on top".
- **Reachability**: Trace every branch from the entry (tier, module, on-demand trigger) and confirm each rule is reachable where needed.
- **Lost rules**: Diff removed must/must-not clauses and confirm each moved intentionally or was meant to be deleted.
- **Internal label leaks**: Verify user-facing guidance never instructs AI to echo internal labels or filenames verbatim.
- **Always-on cost**: Compare total always-loaded tokens before/after; move rare-case text to on-demand files.
- **Vague wording & attention bloat**: Replace or delete criteria-free hedges ("appropriately", "as needed", "try to") and "never do X" bans on unbuilt ideas absent from the codebase (keep only existing-behavior boundaries or real failure guards).

## 4. Scenario Smoke Test (before delivery when editing covered files)
- Store scenarios in `docs/spec/prompt-scenarios.md`: `| User prompt & repo state | Expected first step |` (max 12 rows; draft 3–5 rows on first enablement for user approval in Decisions).
- Spawn a fresh Light subagent per `team.md` with only the prompt files + column 1; ask "what is your first step and which file do you read?" and save raw answers to `artifacts/prompt-smoke.md`.
- Main session compares row by row; re-run any mismatch once, and if still mismatched either fix the prompt or ask user to update the scenario table. Skip and disclose if host cannot spawn subagents.
