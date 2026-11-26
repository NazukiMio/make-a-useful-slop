# 02-arch: vouchercode

## 技术栈
- Go 1.27 标准库（零第三方依赖），`syscall.Flock` 实现跨进程文件锁。

## 目录树
```text
cmd/vouchercode/main.go      # CLI 入口、参数解析、错误退出码
internal/money/cents.go      # int64 分的解析与格式化（严禁 float64 算钱）
internal/auth/admin.go       # 管理员 Token 鉴权（ConstantTimeCompare，无跳过开关）
internal/ledger/store.go     # 账本模型、文件锁、原子读写、发券/核销/查余额
internal/ledger/store_test.go # 业务、边界与多 goroutine 并发防双花测试
```

## 允许 import 方向
- `cmd/vouchercode` -> `internal/auth`, `internal/ledger`, `internal/money`
- `internal/ledger` -> `internal/money`
- `internal/auth` -> 仅标准库（不依赖 `internal/ledger`、`internal/money`）
- `internal/money` -> 仅标准库（禁止 `math` 浮点计算参与金额）

## 核心数据流
1. `issue`: CLI -> `auth.VerifyAdminFromEnvVar(tokenEnv, lookupEnv)` -> `money.ParseYuanToCents` -> `ledger.Issue`（加锁读盘 -> 校验唯一性 -> 写临时文件 + rename）。
2. `redeem`: CLI -> `ledger.Redeem`（加锁读盘 -> 校验券存在且未用 -> 标记已用并累加 `int64` 余额 -> 原子写盘）。
3. `balance`: CLI -> `ledger.Balance`（加锁读盘 -> 返回 `int64` 分 -> `money.FormatCents`）。

## 安全边界（Strict）
- 管理员口令仅通过环境变量注入（`VOUCHERCODE_ADMIN_TOKEN` 作为服务端期望口令，调用方默认通过 `VOUCHERCODE_CALLER_TOKEN` 或 `--token-env` 指定的环境变量名传入，不走明文命令行参数避免 `ps` 泄露；测试亦无需 `--skip-auth`）。
- 口令比对使用 `crypto/subtle.ConstantTimeCompare`（先比较 SHA-256 摘要防长度侧信道）。
- 存储文件权限 `0600`，所有输出与错误日志不回显任何 token 或未脱敏原始输入。

## 轻量确定性验证方式
- `go test -race ./...` + 临时目录冷启动执行 `vouchercode issue / redeem / balance` 正常与失败路径，验证退出码与输出。
