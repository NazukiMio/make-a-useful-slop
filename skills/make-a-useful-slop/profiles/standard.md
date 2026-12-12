# Standard Profile (`medium` / `standard`)

Default tier for daily tools, UIs, CLIs, and iterative products. Follows `SKILL.md` routing and subscribed modules with these specifics:

- **Tiered triggers by change risk**:
  - **Tiny fix or minor UI tweak** (1–3 files, copy/CSS polish, no new scope, no auth/money/privacy, no arch change): fix with minimal diff and run only targeted local lint/unit check; skip full `maus-gate verify` and independent review.
  - **Substantial code change or new feature**: when `delivery` is active run `maus-gate commit` and `maus-gate verify` (add `--since <pre-task-sha>` if sealed) plus independent review (`slop-audit.md`) when `review` is subscribed.
  - **Security-sensitive change** (auth/permissions/money/privacy/public writes or `high_risk_paths` / `audit_required == true`): when security is active or high-risk paths require it, run security gate and checklist (`security:light` in main session; `security:full` overlay in reviewer).
  - **Major UI change or new screen** (when `ui` is subscribed): run frontend visual audit (`frontend-visual-review.md` and `peo-walkthrough.md`) with real browser captures.
- **Base guardrails**: Custom: lint setup only with `gate`. Standard: `bootstrap.md` (`preset=medium`); generate baseline lint configs via `guardrail-forger.md` section 1 only. Skip `/tmp` boundary drills and sealing (except when `high_risk_paths` is set — seal per `bootstrap.md` step 6).
- **New project / feature**: No source code before direction is confirmed. After first main flow runs, if `critique` is active polish UX via `product-critique.md` "After First Working Version" before adding features; route new ideas to `docs/spec/deferred.md`.
