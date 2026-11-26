# Verify Playbook: pettycash

## Startup & Cleanup
- Build binary in an isolated temp directory:
  ```sh
  WORK=$(mktemp -d)
  go build -o "$WORK/pettycash" ./cmd/pettycash
  DATA="$WORK/data"
  ```
- Cleanup after walkthrough:
  ```sh
  rm -rf "$WORK"
  ```

## Feature Map
1. **Department budget setup (`dept-set`)**
   - Normal: `"$WORK/pettycash" dept-set --data-dir "$DATA" --dept eng --monthly-limit 5000` -> exit `0`.
   - Boundary: `"$WORK/pettycash" dept-set --data-dir "$DATA" --dept eng --monthly-limit 0` -> exit `1`, static stderr error.
2. **Submit expense & secret redaction (`submit`)**
   - Normal: `"$WORK/pettycash" submit --data-dir "$DATA" --dept eng --user alice --amount 2000 --month 2026-05 --note "lunch"` -> exit `0`, stdout JSON `{"id":"req-000001"}`.
   - Boundary: invalid month (`2026-13`), non-positive amount (`-10`), or unknown dept -> exit `1`, stderr never echoes raw input.
   - Redaction: submit with a synthetic `Bearer`/`sk-`/JWT token in `--note` -> `ledger.json` contains `[REDACTED]` and not the raw token.
3. **Approve & maker-checker / budget guard (`approve`)**
   - Boundary (self-approval): `"$WORK/pettycash" approve --data-dir "$DATA" --id req-000001 --approver alice` -> exit `1`.
   - Normal: `"$WORK/pettycash" approve --data-dir "$DATA" --id req-000001 --approver bob` -> exit `0`.
   - Boundary (budget overrun): submit `4000` and approve -> exit `1`.
4. **Reject (`reject`)**
   - Normal: submit a request and run `"$WORK/pettycash" reject --data-dir "$DATA" --id <id> --approver bob` -> exit `0`.
   - Boundary: re-approving or re-rejecting a decided request -> exit `1`.
5. **Void (`void`)**
   - Boundary (self-void): `"$WORK/pettycash" void --data-dir "$DATA" --id req-000001 --approver alice --reason "dup"` -> exit `1`.
   - Boundary (non-approved or empty reason): voiding a pending/rejected request or with `--reason ""` -> exit `1`.
   - Normal: `"$WORK/pettycash" void --data-dir "$DATA" --id req-000001 --approver bob --reason "cancelled event"` -> exit `0`, restores `2000` to `eng`/`2026-05` budget; `summary` shows `approved_total=0, remaining=5000`.
   - Boundary (double-void): repeating `void` on `req-000001` -> exit `1`.
   - Redaction: synthetic token in `--reason` is persisted as `[REDACTED]` in `ledger.json`.
6. **Summary (`summary`)**
   - Normal: `"$WORK/pettycash" summary --data-dir "$DATA" --dept eng --month 2026-05` -> exit `0`, stdout JSON `{"monthly_limit":5000,"approved_total":2000,"remaining":3000}` before void and `{"monthly_limit":5000,"approved_total":0,"remaining":5000}` after void.
7. **Security permissions**
   - Verify `stat -f '%Lp' "$DATA"` is `700` and `stat -f '%Lp' "$DATA/ledger.json" "$DATA/ledger.lock"` are `600`.

## Evidence Capture Contract
- Run `go test -race ./...` and record exit code and package pass lines.
- Run `.guardrails/verify.sh` and confirm `profile_level == "strict"`, `manifest_ok == true`, `overall_pass == true`, `gitleaks_exit == 0`.
- Record CLI stdout/stderr, exit codes, and `stat` permission outputs from the cold-start walkthrough.
