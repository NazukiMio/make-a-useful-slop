# structure-check

Structure check (module `structure`, independent of `critique`): AI writes the Feature-Module tables and translates results into advice; the bundled script computes dependency graphs and cycles deterministically. Advisory only on all tiers (never forces edits).

## 1. Tables (read `docs/spec/02-arch.md`; if absent, explain what is missing and propose tables without starting product critique)
```
## Feature-Module Table
| Feature | Primary Module | Also Uses |
| :--- | :--- | :--- |
| Record entry | entry | store |
| Persist data | store | - |

## Module-Path Table
| Module | Path |
| :--- | :--- |
| entry | src/entry/** |
| store | src/store/** |
| (shared) | src/utils/** |
```
- Max 7 feature rows; each module is Primary for at most 1 feature (foundational modules like `store` get their own row). Put shared helpers/types under `(shared)`—never invent fake features. Paths are repo-relative dirs or globs (`src/store` == `src/store/**`).
- Repeat a module in the path table or separate paths with commas. Paths merge without duplicates.
- Inspect `coverage.top_unmapped_dirs` and `unresolved` before proposing exclusions. Map product files, fix broken imports, and exclude only confirmed non-product inputs (fixtures, copies, templates). Never hide a real dependency to raise the score.
- Append exclusions to `.maus/mitignore`, one repo-relative rule per line. Use `templates/` for a root directory, `src/generated.js` for one file, `**/fixtures/**` for any depth. Blank lines and lines starting with # are ignored. `*` and `?` stay within a path component. No negation. Explicit exclusions override mappings. Re-run and report `coverage.ignored`. Default skips include benchmarks, fixtures and examples unless mapped.

## 2. Run Script (zero tokens)
- Path: `<skill-dir>/tools/structure_check.py` (markdown-only fallback: `$MAKEAUSEFULSLOP_HOME/skills/make-a-useful-slop/tools/`; if missing, tell user "structure check requires a full install" and skip—never fail silently).
- Command: `python3 <skill-dir>/tools/structure_check.py --repo .` -> emits JSON. Exit 2 = malformed tables -> fix per `errors` and re-run.
- When to run: once after writing tables (design mode); during `review` or before feature delivery if `review` unsubscribed (code mode); skip on small fixes; run once to diagnose when an issue is reworked >=2 times.

## 3. Interpret `verdict`
- `independent` / `ordered`: No import cycles found / acyclic build order (`order` suggests sequence). Never claim "zero coupling"—note the script's `note` caveats.
- `tangled`: Modules in `cycles` mutually depend on each other (`edges` give `file:line` evidence). Explain "changing A forces changes in B" in user's report tier, propose 1 split (e.g., extract shared module), and put in Decisions.
- `incomplete`: Unresolved internal imports, low file coverage, `empty_modules`, or overlapping paths. Report "incomplete scan" with reasons and fix tables/aliases before drawing conclusions.
- `type_only_edges`: Type-only imports (`import type`, `if TYPE_CHECKING:`) do not count as cycles; mention separately. `coverage.skipped_by_default_dirs` counts skipped tests/build/dist files—add them to the table if tracking is desired.
- `drift`: `code_only` = import absent from table; `table_only` = table dep unused in code. Report only and ask whether to update the table or refactor code—never auto-edit the table.
