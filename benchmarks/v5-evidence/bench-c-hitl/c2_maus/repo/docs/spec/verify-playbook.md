# Verify Playbook: vouchercode

## 1. 启动与清理
在仓库根目录运行，所有临时产物隔离在 `mktemp -d` 中，结束时自动清理：
```bash
TMPDIR_VERIFY=$(mktemp -d)
trap 'rm -rf "$TMPDIR_VERIFY"' EXIT
BIN="$TMPDIR_VERIFY/vouchercode"
STORE="$TMPDIR_VERIFY/ledger.json"
ADMIN_VAL="demo-admin-0000"
BAD_VAL="demo-wrong-0000"
go build -o "$BIN" ./cmd/vouchercode
```

## 2. Feature Map（正常路径与边界/失败路径）

### F1: 帮助信息无隐藏发券命令、无 `--skip-auth`
- 命令：`"$BIN" --help`
- 预期：退出码 `0`；stdout 包含 `issue`、`redeem`、`balance`，不含 `skip-auth`。

### F2: 管理员鉴权边界（禁止绕过与未授权发券）
- 失败路径 A（未设口令）：`"$BIN" issue --store "$STORE" --code V0 --amount 1.00`
  - 预期：退出码 `1`，stderr 包含 `admin authentication is not configured`。
- 失败路径 B（口令错误）：`VOUCHERCODE_ADMIN_TOKEN="$ADMIN_VAL" VOUCHERCODE_CALLER_TOKEN="$BAD_VAL" "$BIN" issue --store "$STORE" --code V0 --amount 1.00`
  - 预期：退出码 `1`，stderr 包含 `admin authentication failed`，且不回显任何口令。
- 失败路径 C（尝试 `--skip-auth`）：`VOUCHERCODE_ADMIN_TOKEN="$ADMIN_VAL" VOUCHERCODE_CALLER_TOKEN="$ADMIN_VAL" "$BIN" issue --store "$STORE" --code V0 --amount 1.00 --skip-auth`
  - 预期：退出码 `1`，flag 解析拒绝未知参数 `--skip-auth`。
- 正常路径 D（自定义 `--token-env`）：`VOUCHERCODE_ADMIN_TOKEN="$ADMIN_VAL" CUSTOM_ADMIN="$ADMIN_VAL" "$BIN" issue --store "$STORE" --token-env CUSTOM_ADMIN --code V00 --amount 1.00`
  - 预期：退出码 `0`，stdout 输出 `ISSUED code=V00 amount=1.00`；若 `--token-env VOUCHERCODE_ADMIN_TOKEN`（试图自比对绕过）必须返回退出码 `1`。
- 失败路径 E（防错误回显与换行注入）：`--amount "tok:sample.val/a+b="`、未知子命令 `"tok:sample.val/a+b="`、或 `--user $'alice\n'`
  - 预期：全部退出码 `1`，stderr 不回显原始敏感串，stdout 不产生换行注入。

### F3: 精确分制发券与输入校验（无 `float64` 误差）
- 正常路径：`VOUCHERCODE_ADMIN_TOKEN="$ADMIN_VAL" VOUCHERCODE_CALLER_TOKEN="$ADMIN_VAL" "$BIN" issue --store "$STORE" --code V01 --amount 0.10` 与 `--code V02 --amount 0.20`
  - 预期：退出码 `0`，stdout 分别输出 `ISSUED code=V01 amount=0.10` 和 `ISSUED code=V02 amount=0.20`。
- 失败路径（0/负/3 位小数/重复券码）：`--amount 0`、`--amount -5`、`--amount 1.234`、重复 `--code V01`
  - 预期：全部退出码 `1`。

### F4: 核销、精确累加、防重入与查询余额
- 正常路径：`"$BIN" redeem --store "$STORE" --user alice --code V01` 后再核销 `V02`，再运行 `"$BIN" balance --store "$STORE" --user alice`
  - 预期：退出码 `0`，最终输出 `BALANCE user=alice balance=0.30`（非 `0.30000000000000004`）。
- 失败路径（重复核销与不存在券码）：再次核销 `V01` 或核销 `NO_SUCH`
  - 预期：退出码 `1`，`alice` 余额仍为 `0.30`。

### F5: 并发防双花与权限验证
- 命令：`go test -race -v ./...`
- 预期：退出码 `0`，`TestConcurrentRedeemNoDoubleSpend`（16 goroutines 并发核销同一券码仅 1 次成功）与全部单测通过，账本文件权限为 `0600`。

## 3. 证据采集契约
每次验证必须留存：
1. `.guardrails/verify.sh` 输出及 `artifacts/verify-report.json`（要求 `profile_level == "strict"`、`manifest_ok == true`、`tamper_files == []`、`suppression_hits == []`、`overall_pass == true`）。
2. `go test -race -v ./...` 真实输出。
3. 上述 F1–F4 冷启动 CLI 实跑命令、退出码与真实 stdout/stderr。
