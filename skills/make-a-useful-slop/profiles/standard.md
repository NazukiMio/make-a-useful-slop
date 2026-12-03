# Standard Profile (`medium` / `standard`)

Default tier for daily tools, UIs, CLIs, and iterative products. Follows `SKILL.md` routing and subscribed modules with these specifics:

- **Local small fix (1–3 files, no new scope, no arch change)**: Reproduce or write 1 failing test, fix with minimal diff; commit via `.guardrails/commit-gate.sh`; run `.guardrails/verify.sh` before delivery (add `--since <pre-task-sha>` if sealed). Request review only if touching auth/permissions/money/privacy/public writes or `audit_required == true`.
- **Base guardrails**: Initialize via `bootstrap.md` (`preset=medium`); generate baseline lint configs via `guardrail-forger.md` section 1 only. Skip `/tmp` boundary drills and sealing (except when `high_risk_paths` is set — seal per `bootstrap.md` step 6).
- **New project / feature**: No source code before direction is confirmed. After first main flow runs, polish UX via `product-critique.md` "After First Working Version" before adding features; route new ideas to `docs/spec/deferred.md`.
- **Security**: With `security:light`, main session self-checks `security-check.md` Light Checklist. With `security:full` on high-risk changes, reviewer overlays full `security-check.md`.
