# Repository Documentation Map & Zoning Rules

How documents in MakeAUsefulSlop are zoned by audience, lifecycle, and context boundary. New docs must land in the matching zone rather than at repo or `docs/` root.

| Zone | Path | Audience | Rules & Boundaries |
| :--- | :--- | :--- | :--- |
| **1. Project Wiki** | `docs/wiki/` | AI + Maintainers | Compiled project knowledge (`index.md`, `log.md`, short topic pages). Code and tests win if anything drifts. No secrets or PII. |
| **2. User Docs** | `README.md`, `START*.md`, `INSTALL.md`, `docs/guide/`, `docs/showcase/`, `docs/human/` | End Users | Bilingual EN + zh-CN, line-capped & jargon-checked by `prompt-budget`. Never edit `docs/human/README.zh-CN.md` directly (edit `README.zh-CN.ai-draft.md`). |
| **3. Active Specs & Plans** | `docs/spec/`, `docs/spec/plans/` | AI + Maintainers | Living contracts (`01-scope.md`, `02-arch.md`, `03-frontend-pack.md`, `decisions.md`, `deferred.md`, `impossible.md`, schemas/contracts). `docs/spec/plans/` holds **active** plans only; completed or superseded plans move to `docs/archive/spec/`. |
| **4. Design Assets** | `docs/design/` | AI + Maintainers | Active UI kickoff briefs and Studio blueprints (`brief.md`, `studio-blueprint.md`, `studio-v2-backend-plan.md`). |
| **5. Maintainer Ops** | `docs/maintainer/` | Maintainers | Release packaging, selftest commands, plugin forging, and self-hosting notes. |
| **6. Historical & Research Archives (`HUMAN-ONLY`)** | `docs/archive/`, `docs/audit/`, `docs/research/` | Maintainers only | **Never load into AI context unless the human explicitly asks.** Tracked markdown files must start with `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->` (checked by `--suite docs`). |

## `docs/research/` Sub-Zones

- `docs/research/audits/` — Deep repository audits and pruning plans.
- `docs/research/studies/` — External engineering/methodology studies and notes.
- `docs/research/papers/` — Academic writing, literature reviews, and theory drafts.
- `docs/research/_external/` — Local external reference clones (gitignored).

## Archiving a Completed Plan

1. Move it with `git mv` from `docs/spec/plans/` to `docs/archive/spec/`.
2. Prepend `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->` on line 1.
3. Update [docs/INDEX.md](../INDEX.md) and run `bash tests/guardrail-selftest/run.sh --suite docs`.
