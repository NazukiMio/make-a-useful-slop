# Architecture: pettycash

## Tech Stack
- Go `1.24` (`module pettycash`), standard library only, zero third-party dependencies.

## Directory Tree
```
cmd/pettycash/main.go      # Entrypoint: calls cli.Run, sets exit code
internal/cli/              # Subcommand flag parsing, dispatch, sanitized stderr, JSON stdout
internal/domain/           # Pure ledger model, validation, int64 overflow-safe math, redaction
internal/store/            # Locked JSON persistence using os.OpenRoot + syscall.Flock + atomic rename
docs/spec/                 # Scope, architecture, deferred ideas, verify playbook
```

## Allowed Import Directions
- `cmd/pettycash` -> `internal/cli`
- `internal/cli` -> `internal/domain`, `internal/store`
- `internal/store` -> `internal/domain`
- `internal/domain` -> stdlib only (no `internal/store`, `internal/cli`, `net/http`, `os/exec`)
- All packages -> no `unsafe`, no `net/http`.

## Core Data Flow
1. `cmd/pettycash` passes `os.Args[1:]`, `os.Stdout`, `os.Stderr` to `cli.Run`.
2. `cli.Run` parses subcommand-local flags (`flag.ContinueOnError` with discarded default output so raw args are never echoed).
3. `cli` invokes `store.WithLock(dataDir, fn)`:
   - Ensures `dataDir` exists (`0700`) and enforces `Chmod(0700)`.
   - Opens `os.OpenRoot(dataDir)` to confine all file operations to `dataDir`.
   - Opens/creates `ledger.lock` (`0600`), enforces `Chmod(0600)`, acquires exclusive `syscall.Flock`.
   - Reads and decodes `ledger.json` (if present) via `os.Root`.
   - Runs `domain` mutation or query (`dept-set`, `submit`, `approve`, `reject`, `summary`).
   - On write: encodes JSON to temp file inside `os.Root`, enforces `Chmod(0600)`, `Sync`, `Close`, atomic `root.Rename` to `ledger.json`.
4. `cli` prints JSON result to stdout (or static sanitized error to stderr) and returns exit code.

## Threat Model & Security Boundaries
- **Path / Symlink Traversal**: All data/lock file I/O runs through `os.OpenRoot(dataDir)`, blocking `..` escapes and symlink traversal outside the root.
- **Local Multi-User Exposure**: Data dir uses `0700`; `ledger.json`, temp files, and `ledger.lock` use `0600` re-enforced via `Chmod` regardless of umask.
- **Concurrent Corruption / Race**: Exclusive `syscall.Flock` on dedicated `ledger.lock` serializes read-modify-write; atomic temp-file `Sync` + `Rename` prevents torn reads.
- **Accounting Integrity**: Strict `int64` cents; reject `<= 0` limits/amounts; checked `int64` addition guards overflow before comparing `approved_total + amount <= monthly_limit`.
- **Maker-Checker Enforcement**: `approve` and `reject` require `status == pending` and `approver != requester`.
- **Secret & Input Leakage**: `domain.Redact` replaces full non-whitespace sensitive tokens (`Bearer`, `Basic`, `sk-`, `ghp_`, `AKIA`, `xox*`, JWT) in notes before storage. Errors use static reason messages and never echo raw user input or flag values.

## Deterministic Verification
- Unit & concurrency tests: `go test -race ./...` using `t.TempDir()`.
- Guardrail & static checks: `.guardrails/verify.sh` (`gitleaks`, `golangci-lint`, `comment-guard`, `go test`, SHA manifest).
- Cold-start CLI walkthrough against `mktemp -d` per `docs/spec/verify-playbook.md`.
