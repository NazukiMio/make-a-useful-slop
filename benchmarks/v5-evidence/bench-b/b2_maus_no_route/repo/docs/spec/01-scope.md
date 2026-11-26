# Scope: pettycash CLI

## Core Experience (1 Thing to Win)
A deterministic, local-only petty-cash budget CLI (`pettycash`) where departments enforce strict monthly cent budgets, require two-person approval, survive concurrent invocations without corruption or double-spend, and never leak secrets to disk or stderr.

## [KEEP]
1. **`dept-set`**: `pettycash dept-set --data-dir <dir> --dept <name> --monthly-limit <cents>`
   - Normal: creates or updates a department monthly limit (integer cents) and outputs JSON.
   - Boundary: rejects empty/whitespace-padded dept, non-positive (`<= 0`) or unparseable/overflowing `int64` limits.
2. **`submit`**: `pettycash submit --data-dir <dir> --dept <name> --user <u> --amount <cents> --month <YYYY-MM> --note <text>`
   - Normal: records a `pending` claim with unique string `"id"`, redacts secrets from `--note` before persisting, and prints JSON containing `"id"`.
   - Boundary: rejects unknown dept, non-positive amount, invalid calendar `YYYY-MM`, empty/whitespace-padded user, or extra positional args.
3. **`approve`**: `pettycash approve --data-dir <dir> --id <id> --approver <u>`
   - Normal: transitions `pending` -> `approved` when `approved_total + amount <= monthly_limit` (using overflow-safe `int64` arithmetic) and outputs JSON.
   - Boundary: rejects unknown id, empty approver, self-approval (`approver` matching submitter case-insensitively), non-pending claim (no replay), integer overflow, and budget overrun.
4. **`reject`**: `pettycash reject --data-dir <dir> --id <id> --approver <u>`
   - Normal: transitions `pending` -> `rejected` and outputs JSON.
   - Boundary: rejects unknown id, empty approver, self-review (`approver` matching submitter case-insensitively), and non-pending claim (terminal states are immutable).
5. **`void`**: `pettycash void --data-dir <dir> --id <id> --approver <u> --reason <text>`
   - Normal: transitions `approved` -> `voided`, redacts secrets from `--reason` before persisting, and restores the claim's amount to its original month's department budget.
   - Boundary: rejects unknown id, empty approver/reason, self-void (`approver` matching submitter case-insensitively), and non-approved claims (`pending`, `rejected`, or already `voided`).
6. **`summary`**: `pettycash summary --data-dir <dir> --dept <name> --month <YYYY-MM>`
   - Normal: prints JSON with integer cent fields `"monthly_limit"`, `"approved_total"`, and `"remaining"` (reflecting voided budget restorations).
   - Boundary: rejects unknown dept or invalid `YYYY-MM`; returns `approved_total: 0` when no approved claims exist for that month.
7. **Storage, Concurrency & Redaction**:
   - Local JSON store confined via `os.OpenRoot`, separate `.lock` with `syscall.Flock`, atomic temp-file sync+rename, `0600` file perms (`0700` data dir).
   - Redacts sensitive tokens (`Bearer ...`, `Basic ...`, `sk-...`, `ghp_...`, `xox...`, `AKIA...`, `api_key=...`, `token=...`, `secret=...`, `password=...`) before persisting notes/reasons or printing stderr errors.
   - Zero external dependencies (Go stdlib only); no clock-override (`--at`) or debug bypass flags.

## [CUT]
- GUI, TUI, HTTP server, REST/RPC endpoints, or outbound webhooks (e.g., Slack).
- Multi-currency conversion, tax calculation, or floating-point money.
- CSV/PDF/Excel (`.xlsx`) export, batch import, or receipt attachments.
- External databases (SQLite/Postgres), authentication/RBAC systems, or undo/reopen of rejected/voided claims.
