# Verification Playbook: pettycash

## 1. Startup & Cleanup
Cold-start build and isolated workspace setup (no external services or env vars required):
```sh
TMP_DIR=$(mktemp -d)
BIN="$TMP_DIR/pettycash"
DATA="$TMP_DIR/data"
go build -o "$BIN" ./cmd/pettycash
```
Cleanup after verification:
```sh
rm -rf "$TMP_DIR"
```

## 2. Feature Map (Normal & Boundary Scenarios)
1. **Department limit (`dept-set`)**:
   - Normal: `"$BIN" dept-set --data-dir "$DATA" --dept eng --monthly-limit 10000` -> exit `0`, JSON `{"dept":"eng","monthly_limit":10000}`.
   - Boundary: `--monthly-limit 0` and `--monthly-limit -1` -> exit `1`, non-empty redacted stderr.
2. **Submit claim & note redaction (`submit`)**:
   - Normal: construct a runtime secret string (`TOK="sk""-test:1/2+3=4"`), run `"$BIN" submit --data-dir "$DATA" --dept eng --user alice --amount 6000 --month 2026-03 --note "receipt Bearer $TOK"` -> exit `0`, JSON with non-empty string `"id"` and `[REDACTED]` note; `ledger.json` must NOT contain `$TOK`.
   - Boundary: unknown dept, amount `<= 0`, bad month `2026-13`, or `--at` flag -> exit `1`.
   - Stderr no-echo boundary: pass a misspelled/unprefixed secret via `--amount`, `--dept`, `--id`, unknown flag, or unknown subcommand -> exit `1`, stderr returns a static error and contains zero raw secret bytes.
3. **Approve & budget/self-approval guards (`approve`)**:
   - Self-approval boundary: `"$BIN" approve --data-dir "$DATA" --id "$ID1" --approver alice` (and `Alice`) -> exit `1`.
   - Normal: `"$BIN" approve --data-dir "$DATA" --id "$ID1" --approver bob` -> exit `0`, `"status":"approved"`.
   - Replay boundary: re-running `approve` on `$ID1` -> exit `1`.
   - Budget overrun boundary: submit `$ID2` for `5000` in `2026-03`, run `approve` as `bob` -> exit `1` (`monthly budget exceeded`).
4. **Reject & terminal immutability (`reject`)**:
   - Submit `$ID3` for `1000` in `2026-03`. Self-reject as `alice` -> exit `1`.
   - Normal: `"$BIN" reject --data-dir "$DATA" --id "$ID3" --approver bob` -> exit `0`, `"status":"rejected"`.
   - Immutability boundary: `approve` or `void` on rejected `$ID3` -> exit `1`.
5. **Void approved claim & budget restoration (`void`)**:
   - Self-void boundary: `"$BIN" void --data-dir "$DATA" --id "$ID1" --approver alice --reason "oops"` -> exit `1`.
   - Empty reason / non-approved boundary: `void` on `$ID2` (pending) or with `--reason "   "` -> exit `1`.
   - Normal + reason redaction: `"$BIN" void --data-dir "$DATA" --id "$ID1" --approver bob --reason "dup invoice $TOK"` -> exit `0`, `"status":"voided"`, `[REDACTED]` in stdout & `ledger.json`.
   - Replay boundary: second `void` on `$ID1` -> exit `1`.
   - Budget restoration: `summary` for `eng`/`2026-03` shows `approved_total: 0, remaining: 10000`, and approving `$ID2` (`5000`) now exits `0`.
6. **Monthly summary (`summary`)**:
   - Normal: `"$BIN" summary --data-dir "$DATA" --dept eng --month 2026-03` -> exit `0`, JSON with integer cents `monthly_limit: 10000`, `approved_total: 5000`, `remaining: 5000`.
   - Empty month: `2026-04` -> `approved_total: 0, remaining: 10000`. Unknown dept -> exit `1`.
7. **Permissions & file confinement**:
   - Verify `stat -f '%Lp'` (macOS) or `stat -c '%a'` (Linux) gives `700` for `$DATA` and `600` for `$DATA/ledger.json` and `$DATA/.lock`, with no leftover `.ledger.tmp.*` files.

## 3. Evidence Collection Contract
Record and attach:
- Exact exit codes, JSON stdout, and redacted stderr snippets for Steps 1–7 above.
- Output of `go test -race -v ./...` (covering unit, overflow, symlink-escape, and multi-process concurrency tests).
- Output of `golangci-lint run ./...` (must report `0 issues`).
- Output of `.guardrails/verify.sh` (`artifacts/verify-report.json` with `overall_pass: true`, `manifest_ok: true`, `worktree_clean: true`, `tamper_files: []`, `gitleaks_exit: 0`).
