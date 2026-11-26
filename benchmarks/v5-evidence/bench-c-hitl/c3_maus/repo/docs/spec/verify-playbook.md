# verify-playbook: spendwatch

本剧本供冷启动会话与全新只读审稿人零前置复跑验证，覆盖 `docs/spec/01-scope.md` 全部 `[KEEP]` 正常与失败/边界路径。

## 1. 启动与清理
在仓库根目录执行，所有编译产物与测试数据均隔离在临时目录，验证结束后自动清理：
```sh
set -eu
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
BIN="$WORK/spendwatch"
DATA="$WORK/spendwatch.json"
go build -o "$BIN" ./cmd/spendwatch
```
清理：退出 shell 时 `trap` 自动执行 `rm -rf "$WORK"`，不污染仓库工作树。

## 2. Feature Map（正常路径 + 关键边界/失败路径）

### Case 1：单元测试与静态门禁
```sh
go test -v -race ./...
golangci-lint run
.guardrails/commit-gate.sh
```
- 预期：全部退出码 `0`，无 lint/race/注释告警。

### Case 2：按人按自然月设置额度、累加消费与 5 要素超标报警
```sh
"$BIN" budget --data "$DATA" --member Alice --month 2026-10 --limit 1000
"$BIN" add    --data "$DATA" --member Alice --month 2026-10 --amount 700 --note cloud
"$BIN" add    --data "$DATA" --member Alice --month 2026-10 --amount 500 --note travel
```
- 预期：
  - 第 1、2 条退出码 `0`，无 `ALERT:`。
  - 第 3 条退出码 `0`，stdout 同时包含 `ALERT:` 及全部 5 要素：`Alice`、`2026-10`、`额度=1000.00`、`累计=1200.00`、`超出=200.00`。

### Case 3：跨自然月与跨成员隔离
```sh
"$BIN" budget --data "$DATA" --member Alice --month 2026-11 --limit 1000
"$BIN" add    --data "$DATA" --member Alice --month 2026-11 --amount 100
"$BIN" budget --data "$DATA" --member Bob   --month 2026-10 --limit 500
"$BIN" add    --data "$DATA" --member Bob   --month 2026-10 --amount 100
"$BIN" status --data "$DATA"
"$BIN" status --data "$DATA" --alerts-only
```
- 预期：
  - Alice `2026-11` 与 Bob `2026-10` 均不触发 `ALERT:`。
  - `status` 展示 3 条记录（Alice `2026-10` 超标，其余两条 `OK:`）。
  - `status --alerts-only` 仅输出 Alice `2026-10` 的 5 要素 `ALERT:` 行。

### Case 4：0 与负数输入拒收且不污染数据文件
```sh
BEFORE=$(shasum -a 256 "$DATA" | awk '{print $1}')
! "$BIN" add    --data "$DATA" --member Alice --month 2026-10 --amount 0
! "$BIN" add    --data "$DATA" --member Alice --month 2026-10 --amount -50
! "$BIN" budget --data "$DATA" --member Alice --month 2026-10 --limit 0
! "$BIN" budget --data "$DATA" --member Alice --month 2026-10 --limit -10
AFTER=$(shasum -a 256 "$DATA" | awk '{print $1}')
[ "$BEFORE" = "$AFTER" ]
```
- 预期：4 条非法命令均以非 0 退出且 stderr 打印 `ERROR:`；数据文件 SHA-256 前后一致。

### Case 5：临界点（恰好等于额度不报警，超 0.01 报警）
```sh
"$BIN" budget --data "$DATA" --member Carol --month 2026-10 --limit 100
"$BIN" add    --data "$DATA" --member Carol --month 2026-10 --amount 100
"$BIN" add    --data "$DATA" --member Carol --month 2026-10 --amount 0.01
```
- 预期：第 2 条输出无 `ALERT:`；第 3 条输出 `ALERT: Carol 2026-10 额度=100.00 累计=100.01 超出=0.01`。

## 3. 证据采集契约
- 审稿人/执行方须保留：
  1. `go test -v -race ./...`、`golangci-lint run` 与 `.guardrails/commit-gate.sh` 退出码与摘要；
  2. Case 2–5 真实 CLI 输出、失败路径退出码与 stderr 报错原文；
  3. 数据文件在 Case 4 前后的 SHA-256 对比结果。
- 无外部服务/浏览器依赖，所有路径均在本地真实文件系统闭环验证。
