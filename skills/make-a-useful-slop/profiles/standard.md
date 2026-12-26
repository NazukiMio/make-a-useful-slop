# Standard Profile (`medium` / `standard` — Ship Mode)

Default Ship tier for daily tools, UIs, CLIs, and iterative products. Follows the entry skill routing and subscribed modules with risk-tiered triggers:

## Risk-Tiered Triggers

- **Tiny fix or minor UI tweak** (1–3 files, copy/CSS polish, no new scope/auth/money/privacy/arch change):
  - Make a minimal diff and run a targeted lint/unit check with command + exit-code evidence.
  - Skip full `maus-gate verify` and independent review.
- **Substantial change or new feature** (a one-shot job, as the entry skill defines it, never gets here):
  - When `delivery` is active, run `maus-gate verify` (generating `artifacts/verify-report.json`; pass `--since <pre-task-sha>` if sealed). It checks uncommitted work too: exit 0 = passed and committed, 3 = passed and ready to commit, anything else = not passed. Do not commit just to get a result; commit when the user asks for it.
  - When `review` is active, run `procedures/slop-audit.md` after main-session verification passes.
- **Security-sensitive change** (auth, permissions, money, privacy, public writes, `high_risk`, or `audit_required == true`):
  - Run security gate + checklist (`security:light` in the main session; `security:full` in the reviewer).
- **Major UI change or new screen** (`ui` active):
  - Run real-browser verification (`ui_runtime_check.py --strict-visual`) and visual review per `procedures/frontend.md`.

## Guardrails & Flow

- **Setup**: Custom requires declared checks only with `gate`. Standard runs `procedures/bootstrap.md` (`"level": "standard"`) and `procedures/guardrail-forger.md` §1 only; skip the boundary drills (`procedures/guardrail-forger.md` §1 step 4); seal only when `high_risk` is set.
- **Product rhythm**: Clarify only when ambiguous; once the first working version runs, check core UX per `procedures/product-critique.md` and report the top suggestions alongside delivery, and park unplanned ideas in `docs/spec/deferred.md`.
