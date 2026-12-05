# frontend

On-demand UI design contract and visual guardrails (module `ui`). Load ONLY when `ui` is subscribed in `.guardrails/profile`; never load for pure backend, CLI, or Light projects.

## 1. Guided Discovery (max 3 turns, plain language)
Check local personal taste first via `python3 <skill-dir>/tools/ui_taste.py show` (skip silently if missing/unwritable), then offer three equal entry paths before writing any UI source code:
- **Personal taste / saved packs**: Offer saved style packs or personal likes/dislikes as a one-click starting baseline; user may always override for this task only.
- **Built-in structural packs**: Read `<skill-dir>/resources/templates/ui-presets/manifest.json` (fallback: `$MAKEAUSEFULSLOP_HOME/templates/ui-presets/manifest.json`), which pairs each `layout_archetype` with whitespace/folding limits, `copy_voice`, and theme CSS. Load ONLY the chosen `.css` file.
- **Reference screenshots or intuition interview**: Extract grid density, whitespace ratio, 60-30-10 color balance, and voice from 1–2 screenshots; or silently check 6 axes (page type, layout archetype, whitespace/folding, color rationale, typography, copy voice) and ask only 2–3 plain contrast choices.
- **Order vs. Surprise mode**: Pick by product category first—default to **Standard mode** (orderly restraint) for daily tools, ledgers, forms, and admin consoles; recommend **Creative mode** (bolder asymmetric layout + live domain graphic) only for showcases, landing pages, portfolios, or explicit user requests, while preserving contrast, hit targets, and mobile screen-1 visibility.

## 2. Pre-Code Artboard (`artifacts/artboard.html`)
- Read `docs/spec/01-scope.md` for real domain context; **do not write app UI source files before direction is confirmed**.
- Run `python3 <skill-dir>/tools/ui_artboard.py --out artifacts/artboard.html --title "<app>" --domain "<summary>"` (pass `--extra-presets-dir` when personal packs exist; fallback: `$MAKEAUSEFULSLOP_HOME/skills/make-a-useful-slop/tools/ui_artboard.py`, else plain text choices).
- Each option renders its true `layout_archetype` skeleton + light/dark toggle; confirm in one short reply (max 1 tweak round).

## 3. Contract (`docs/spec/03-frontend-pack.md`, <=60 lines)
Persist the confirmed direction with 5 required sections before coding:
1. `Aesthetic Dials & Memorability`: Density / Variance / Motion + chosen `layout_archetype` + 1 visual anchor + `Must Fold` (exact secondary controls/views hidden into tabs, drawers, or quiet corners so screen 1 stays uncrowded and mobile `390px` shows real primary records).
2. `Preset / Reference Anchor`: Chosen pack ID or concrete metrics extracted from user references.
3. `Token Boundaries`: Compact token limits (`colors`, `typography`, `spacing`, `radius` for light & dark) + 1 domain-derived color rationale + explicit disallowed raw values.
4. `Anti-Slop List`: Countable bans (max font families, motion range, banned generic clones) + `Copy Voice` (1–2 plain-speech voice rules, no word blacklists).
5. `Controlled Tension (80/20 Rule)`: Predictable baseline zones vs. agreed focal break (or Creative mode 60/40 asymmetric + domain graphic area).
Validate with `python3 <skill-dir>/tools/ui_artboard.py --validate-pack docs/spec/03-frontend-pack.md`.

## 4. Coding, Gates & Taste Capture
- **Before writing or editing UI pages, components, or styles**: Load `procedures/frontend-craft.md` (never load during discovery or backend-only tasks).
- Static checks block unapproved raw colors/no-zoom/missing reduced-motion; runtime checks run per `docs/spec/verify-playbook.md` into `artifacts/ui-verify.json` (keep `verify-report.json` `0.5` compatible).
- Independent review reuses captures for UX, crowding/whitespace, style drift, and AI-sounding copy (max 2 visual revision rounds). Once user is happy, ask in 1 line whether to save the style (`ui_taste.py save-pack`) or record likes/dislikes (`ui_taste.py update`).
