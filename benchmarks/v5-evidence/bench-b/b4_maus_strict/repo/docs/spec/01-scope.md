# Scope: pettycash

## Core Experience
Single-binary local petty cash ledger CLI (`pettycash`) with strict `int64` cent accounting, maker-checker approval, atomic locked JSON persistence, and secret-redacted notes.

## [KEEP]
1. `dept-set --data-dir <dir> --dept <name> --monthly-limit <cents>`
   - Normal: creates or updates department monthly budget limit in cents.
   - Boundary/Failure: rejects empty `--dept`, non-positive `--monthly-limit` (`<= 0`), or invalid integer.
2. `submit --data-dir <dir> --dept <name> --user <u> --amount <cents> --month <YYYY-MM> --note <text>`
   - Normal: records a `pending` expense request with redacted note and prints JSON `{"id":"..."}`.
   - Boundary/Failure: rejects unknown department, empty `--user`, invalid `--month`, or non-positive `--amount` (`<= 0`).
3. `approve --data-dir <dir> --id <id> --approver <u>`
   - Normal: transitions a `pending` request to `approved` when `approved_total + amount <= monthly_limit`.
   - Boundary/Failure: rejects unknown `--id`, already-decided request, self-approval (`approver == user`), budget overrun, or `int64` overflow.
4. `reject --data-dir <dir> --id <id> --approver <u>`
   - Normal: transitions a `pending` request to `rejected`.
   - Boundary/Failure: rejects unknown `--id`, already-decided request, empty `--approver`, or self-rejection (`approver == user`).
5. `void --data-dir <dir> --id <id> --approver <u> --reason <text>`
   - Normal: transitions an `approved` request to `voided` with redacted reason, restoring its amount to its original department-month budget.
   - Boundary/Failure: rejects unknown `--id`, non-approved request (`pending`/`rejected`/`voided`), empty `--approver` or `--reason`, or self-void (`approver == user`).
6. `summary --data-dir <dir> --dept <name> --month <YYYY-MM>`
   - Normal: prints JSON `{"monthly_limit":int,"approved_total":int,"remaining":int}` for the department and month (excluding voided requests).
   - Boundary/Failure: rejects unknown department or invalid `--month`.
7. Security & Reliability Boundaries
   - `0700` data directory and `0600` ledger/lock files re-enforced via `Chmod`.
   - Exclusive `syscall.Flock` on `ledger.lock` and atomic temp-file rename inside `os.OpenRoot`.
   - Full non-whitespace redaction of sensitive tokens (`Bearer`, `Basic`, `sk-`, `ghp_`, `AKIA`, `xox*`, JWT) in notes.
   - Error messages never echo raw user input.

## [CUT]
- GUI, TUI, or HTTP server/API.
- Third-party dependencies or external databases.
- Multi-currency conversion, partial approvals, receipt file uploads, CSV/PDF exports, or external notifications.
- User authentication/OAuth or role management beyond maker-checker identity comparison.
