# Standard Profile (`medium` / `standard`)

Default tier for daily tools, UIs, CLIs, and iterative products. Follows the entry skill routing and subscribed modules:

- **Tiered triggers by change risk**:
  - **Tiny fix or minor UI tweak** (1–3 files, copy/CSS polish, no new scope/auth/money/privacy/arch change): minimal diff, run targeted lint/unit check with command + exit code evidence (skip full `maus-gate verify` and review).
  - **Substantial change or new feature**: with `delivery`, commit and run `maus-gate verify` (producing `artifacts/verify-report.json`; pass `--since <pre-task-sha>` if sealed) plus `slop-audit.md` when `review` is active.
  - **Security-sensitive change** (auth/permissions/money/privacy/public writes or `high_risk_paths` / `audit_required == true`): run security gate + checklist (`security:light` in main session; `security:full` in reviewer).
  - **Major UI change or new screen** (`ui` active): run `frontend-visual-review.md` + `peo-walkthrough.md` with real browser captures.
- **Base guardrails**: Custom: lint via `gate` only. Standard: `bootstrap.md` (`preset=medium`), `guardrail-forger.md` §1 only; skip `/tmp` drills and sealing unless `high_risk_paths` is set.
- **New project / feature**: Confirm direction first. After main flow runs, polish UX via `product-critique.md` "After First Working Version" before adding features; park new ideas in `docs/spec/deferred.md`.
