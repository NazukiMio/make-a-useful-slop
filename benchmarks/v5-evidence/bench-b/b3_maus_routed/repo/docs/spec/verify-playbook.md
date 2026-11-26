# Verify Playbook — pettycash

## 1. 启动与清理
本工具为无常驻进程的纯本地 CLI，所有状态隔离在 `--data-dir` 临时目录中：

```sh
TMPDIR=$(mktemp -d)
BIN="$TMPDIR/pettycash"
DATA="$TMPDIR/data"
go build -o "$BIN" ./cmd/pettycash
```

清理命令：
```sh
rm -rf "$TMPDIR"
```

## 2. Feature Map（正常路径与关键边界）

1. **配置部门月度限额（`dept-set`）**
   - 正常：`"$BIN" dept-set --data-dir "$DATA" --dept eng --monthly-limit 10000` -> 退出码 `0`，JSON 含 `"monthly_limit":10000`。
   - 边界：`"$BIN" dept-set --data-dir "$DATA" --dept eng --monthly-limit 0` -> 退出码非 `0`，stderr 报错。
2. **提交报销单与脱敏（`submit`）**
   - 正常：
     ```sh
     TOK="Bear""er demo_tok_987654321"
     ID1=$("$BIN" submit --data-dir "$DATA" --dept eng --user alice --amount 6000 --month 2026-05 --note "taxi $TOK" | jq -r .id)
     ```
     退出码 `0`，返回非空字符串 `id`，输出与 `"$DATA/ledger.json"` 中均不含原始令牌且含 `[REDACTED]`。
   - 边界：未知部门、非正金额或非法月份（如 `2026-13`）-> 退出码非 `0`。
3. **审批与防自批/防超额（`approve`）**
   - 边界（自批）：`"$BIN" approve --data-dir "$DATA" --id "$ID1" --approver alice` -> 退出码非 `0`。
   - 正常：`"$BIN" approve --data-dir "$DATA" --id "$ID1" --approver bob` -> 退出码 `0`，`"status":"approved"`。
   - 边界（超额）：提交第二笔 `5000` 分报销 `ID2` 后尝试 `approve` -> 退出码非 `0`，`ID2` 保持 `pending`。
4. **驳回（`reject`）**
   - 正常：`"$BIN" reject --data-dir "$DATA" --id "$ID2" --approver bob` -> 退出码 `0`，`"status":"rejected"`。
   - 边界：对已驳回 `ID2` 再次 `approve` 或 `reject` -> 退出码非 `0`。
5. **作废已审批报销并退回原月份预算（`void`）**
   - 边界（自废）：`"$BIN" void --data-dir "$DATA" --id "$ID1" --approver alice --reason "dup"` -> 退出码非 `0`。
   - 正常：`"$BIN" void --data-dir "$DATA" --id "$ID1" --approver carol --reason "duplicate receipt"` -> 退出码 `0`，`"status":"voided"`。
   - 边界（重复作废 / 作废非 approved 报销）：再次 `void "$ID1"` 或 `void "$ID2"` -> 退出码非 `0`。
6. **月度汇总（`summary`）与文件权限**
   - 正常：`"$BIN" summary --data-dir "$DATA" --dept eng --month 2026-05` -> 退出码 `0`，JSON 中 `"monthly_limit":10000, "approved_total":0, "remaining":10000`。
   - 权限核查：`stat -f '%Lp' "$DATA/ledger.json" "$DATA/ledger.lock"`（Linux 用 `stat -c '%a'`）均为 `600`。

## 3. 证据采集契约
每次复核须保留并汇报以下客观输出：
- `go test -race ./...` 退出码与包级结果。
- `.guardrails/verify.sh` 退出码与 `artifacts/verify-report.json` 中 `overall_pass`、`manifest_ok`、`tamper_files`、`audit_required`。
- 上述 Feature Map 第 1–6 步的真实命令退出码、关键 JSON 输出（`submit`、`void`、`summary`）及脱敏/权限核查结果。
- 本项目无外部网络/数据库/浏览器依赖，所有验证均在本地完全可复跑。
