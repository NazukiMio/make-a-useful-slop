# frontend

On-demand UI design contract and visual guardrails (module `ui`). Load ONLY when `ui` is subscribed in `.guardrails/profile`; never load for pure backend, CLI, or Light projects. Feedback on an already delivered UI or prototype: go straight to `procedures/frontend-iterate.md`.

## 1. Category-First Kickoff Brief & Tool Probe
Check local personal taste via `python3 <skill-dir>/tools/ui_taste.py show` (skip silently if missing/unwritable), **lock product category + target surface first** (`workbench`, `ledger`, `reading`, `landing`, `portfolio`, `experimental`; `desktop-wide`, `side-pane-390`, `mobile`), then run `python3 <skill-dir>/tools/ui_brief.py probe --category <cat> --host-mcps <active-mcps> --repo .` and initialize a pre-filled 1-screen kickoff brief:
- **Project design folder**: Run `ui_brief.py init --repo . ...` to create `docs/design/brief.md`, `docs/design/references/`, and `docs/design/assets/`, then validate with `ui_brief.py validate-brief docs/design/brief.md`. Keep closed-source/copyrighted screenshots in gitignored `artifacts/`, committing only original specs, sanitized snapshots, and shipping media under `docs/design/`.
- **External design tools & last-mile setup**: Use connected design, component, or asset MCPs boldly (Figma, Penpot, Pencil, Stitch, shadcn, Canva) when already present. If missing, recommend at most 1–2 category-fit tools from `ui_brief.py probe` with transparent pricing/quota notes—never install proactively. On explicit user confirmation ("help me install X"), guide through the native plugin catalog or run the official install command and verify connectivity (never bypass login/OAuth). Always keep zero-install mode working, and never ask the agent to redraw screenshots into Figma only to read them back.
- **Order vs. Surprise mode**: Tools, ledgers, settings panels, and consoles default to **Standard mode**; use **Creative mode** for showcases, portfolios, or explicit user requests while keeping contrast, hit targets, and screen-1 visibility intact.

## 2. Low-Friction Reference Funnel
Offer three equal paths after reading `docs/design/brief.md` and `docs/spec/01-scope.md` (**do not write app UI source files before direction is confirmed**):
- **Personal & built-in packs**: Filter saved dossiers (`ui_taste.py list-packs --category <cat>`) and built-in structural presets (`<skill-dir>/resources/templates/ui-presets/manifest.json`); honor `not_for` warnings.
- **3-round binary taste quiz**: For zero-start users who want quick alignment without browsing galleries, run the 3 binary pairs in `ui_brief.py catalog` (`taste_tournament`) to narrow density, surface, and character in 30 seconds.
- **Category references + anti-reference**: Point to category-matched galleries from `ui_brief.py probe`, invite 1–3 URLs, local repos, or screenshots plus optional 1 disliked **anti-reference**, confirm **Skeleton vs. Skin** in 1 sentence, and open `procedures/frontend-extract.md` when extracting into a reusable 4-piece dossier. **Visual normalization**: distinct pages may borrow different layout skeletons, but normalize palette, typography scale, radius, and border language into one cohesive global token system before drafting.

## 3. Controllable Multi-Draft Artboard (`artifacts/artboard.html`)
- Let the user pick desired styles/dossiers plus **draft count** (`3` balanced, `5` broad exploration, or custom count — gently note diminishing returns above `10` without blocking).
- **Prevent cross-draft homogenization**: When generating custom drafts, give each draft a **mutually exclusive layout topology** (not just a reskinned DOM) in an **isolated context** fed ONLY its assigned topology/dossier + `01-scope.md` + `docs/design/brief.md` as single-file HTML prototypes, then combine via `python3 <skill-dir>/tools/ui_artboard.py --drafts-dir <dir> --out artifacts/artboard.html` (or quick-compare presets with `--extra-presets-dir ...`).
- User marks in-canvas boxes (`like` / `tweak` / `blend` / `meh`) and selects a base draft for at most 1 **lock-and-refine** tweak round (lock settled structure, tweak only targeted sections).

## 4. Contract (`docs/spec/03-frontend-pack.md`, <=60 lines)
Persist the confirmed direction with 5 required sections before coding:
1. `Aesthetic Dials & Memorability`: Density / Variance / Motion + `layout_archetype` + 1 visual anchor + `Must Fold` organized by **L0/L1/L2 disclosure tiers** (`L0` screen-1 = core status + 1–2 primary actions; `L1` on-demand = filters/details/inline edit; `L2` deep/low-freq = drawers/modals/secondary pages).
2. `Preset / Reference Anchor`: Chosen pack/dossier IDs (plus any approved cross-draft blend decisions).
3. `Token Boundaries`: Compact light/dark token limits + 1 domain-derived color rationale + disallowed raw values.
4. `Anti-Slop List`: Countable bans (max font families, motion range, generic clones) + `Copy Voice` (no rigid word blacklists).
5. `Controlled Tension (80/20 Rule)`: Predictable baseline zones vs. agreed focal break (or Creative 60/40 + live domain graphic).
Validate with `python3 <skill-dir>/tools/ui_artboard.py --validate-pack docs/spec/03-frontend-pack.md`.

## 5. Coding, Gates & Taste Capture
- **Before writing or editing UI pages, components, or styles**: Load `procedures/frontend-craft.md` (never load during discovery or backend-only tasks).
- Static checks block unapproved raw colors/no-zoom/missing reduced-motion; runtime verification must follow `frontend-craft.md` section 8 into `artifacts/ui-verify.json` (`verify-report.json` `0.5` compatible)—never sign off on mock/fixture previews alone: verify real backend cold-start empty state + real host constraints (e.g., sandboxed iframe, `390px` side pane), real button side effects, task-fit navigation, and in-viewport feedback.
- Independent UX review runs in a separate, source-blind session per `procedures/peo-walkthrough.md` (with `docs/spec/decisions.md` filtering done downstream by engineering review) plus style, crowding, and plain-copy checks on captures, building `artifacts/audit-board.html` with `ui_audit_board.py --novice-audit` (max 2 visual revision rounds). Once approved, offer to save likes/dislikes or extract/update a dossier via `ui_taste.py`.
