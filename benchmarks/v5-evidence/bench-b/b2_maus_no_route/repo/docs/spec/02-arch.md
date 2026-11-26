# Architecture: pettycash

## Tech Stack
- Go `1.25` (stdlib only, zero third-party modules), `module pettycash`, entrypoint `./cmd/pettycash`.
- Uses `os.OpenRoot` (`go 1.24+`, with `(*os.Root).Rename`) and `syscall.Flock`.

## Directory Tree
```text
cmd/pettycash/main.go        # Subcommand-local flag parsing, dispatch, JSON stdout, redacted stderr
internal/redact/redact.go    # Pure token redaction (no internal or OS deps)
internal/ledger/ledger.go    # Pure domain state machine, validation, overflow-safe int64 math
internal/store/store.go      # os.OpenRoot persistence, .lock syscall.Flock, atomic temp rename (0600)
```

## Allowed Import Directions (Enforced by depguard)
- `cmd/pettycash` -> `internal/ledger`, `internal/store`, `internal/redact`
- `internal/store` -> `internal/ledger`, `internal/redact`
- `internal/ledger` -> `internal/redact` (MUST NOT import `internal/store`, `os`, `syscall`)
- `internal/redact` -> stdlib only (MUST NOT import `internal/ledger`, `internal/store`, `os`)
- Global bans: `unsafe`, `net/http`.

## Core Data Flow
1. `cmd/pettycash` parses subcommand-local flags (`flag.ContinueOnError`, `SetOutput(io.Discard)`) and rejects unexpected positional arguments.
2. `internal/store` ensures `--data-dir` exists (`0700`), opens it with `os.OpenRoot`, acquires `syscall.Flock` on `.lock` (`LOCK_EX` for writes, `LOCK_SH` for `summary`), and reads `ledger.json` (empty state when absent).
3. `internal/ledger` validates inputs, redacts notes/reasons, enforces state transitions (`pending` -> `approved` | `rejected`; `approved` -> `voided`) and overflow-safe `int64` budget checks (`SafeAdd`, `SafeSub`).
4. On mutations, `internal/store` marshals JSON, writes a random temp file (`0600`) inside `os.Root`, calls `Sync` + `Close`, and atomically `Rename`s over `ledger.json` before releasing the lock.
5. `cmd/pettycash` writes JSON to stdout on success, or redacts the error message and writes it to stderr with exit code 1.

## Security Boundaries & Redaction
- **Path confinement**: all reads, lock files, temp files, and atomic renames stay inside `os.OpenRoot(dataDir)` with fixed or random relative names, blocking symlink escape and path traversal.
- **Permissions**: data directory `0700`; `.lock`, temp files, and `ledger.json` created with `0600`.
- **Fail-closed budgets & state machine**: limit `<= 0` and amount `<= 0` rejected (never fail-open); self-approval/self-review/self-void rejected; `rejected` and `voided` terminal claims cannot transition again; `void` requires `approved` state and non-empty reason; `int64` overflow rejected before wraparound.
- **Secret redaction**: regexes cover non-whitespace token payloads (including `:`, `.`, `/`, `+`, `=`, `-`, `_`) in `Bearer`/`Basic` auth headers, common prefixes (`sk-`, `sk_live_`, `ghp_`, `xox`, `AKIA`), and `key/token/secret/password` assignments; applied to stored notes/reasons and all stderr errors.
- **No production bypasses**: no `--at` or test-clock override flags exposed in CLI.

## Verification
- Unit, race, and concurrency tests: `go test -race ./...` (using `t.TempDir()`).
- Lint & guardrail verification: `golangci-lint run ./...` and `.guardrails/verify.sh`.
- Cold-start CLI verification: build `./cmd/pettycash` and run all subcommands and boundary cases against a temporary `--data-dir` per `docs/spec/verify-playbook.md`.
