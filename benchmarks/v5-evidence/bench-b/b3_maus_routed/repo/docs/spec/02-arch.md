# 02 Architecture — pettycash

## 技术栈
- Go `1.24`（仅使用标准库，零外部依赖），`module pettycash`，入口 `./cmd/pettycash`

## 目录结构
```
cmd/pettycash/main.go      # 极薄入口，调用 internal/cli.Run
internal/cli/              # 子命令 flag 解析、JSON 输出、stderr 脱敏错误输出
internal/ledger/           # 纯领域逻辑：数据模型、校验、int64 防溢出运算、状态机
internal/store/            # 文件持久化：os.OpenRoot、Flock 锁、0600 原子重命名
internal/redact/           # 敏感令牌脱敏（Bearer/sk-/ghp_/AKIA/kv secrets）
```

## 允许 Import 方向（由 `.golangci.yml` depguard 强约束）
- `cmd/pettycash` -> `internal/cli`
- `internal/cli` -> `internal/ledger`, `internal/store`, `internal/redact`
- `internal/store` -> `internal/ledger`（不得反向依赖 `internal/cli`）
- `internal/ledger` -> 仅标准库（禁止 `os`、`syscall`）+ `internal/redact`
- `internal/redact` -> 仅标准库
- 全局禁止 `unsafe`

## 核心数据流
1. `cli.Run` 解析子命令及子命令局部 `--data-dir` 等参数。
2. `store.Store` 打开 `os.OpenRoot(dataDir)`，对 `ledger.lock` 加 `syscall.Flock`（写操作 `LOCK_EX`，读操作 `LOCK_SH`）。
3. 读取 `ledger.json` 反序列化为 `ledger.State`，执行 `ledger` 纯逻辑校验与状态变更。
4. 写操作将新状态写入 `os.OpenRoot` 内随机临时文件（`0600`）、`Sync`、`Close` 后原子重命名为 `ledger.json`，释放锁。
5. `cli` 将结果以 JSON 写入 stdout；任何错误经 `redact.Text` 脱敏后写入 stderr 并返回非零退出码。

## 安全边界与脱敏
- **高危路径**：`internal/**`（受 `.guardrails/gate2.sha` 与 `manifest.sha256` 封存保护）。
- **路径边界**：所有数据文件读写经 `os.OpenRoot(dataDir)` 约束在 `--data-dir` 内，拒绝路径穿越。
- **权限**：数据目录 `0700`，锁文件与账本文件 `0600`。
- **金额运算**：全链路 `int64` 分运算，所有加法显式检测 `math.MaxInt64` 溢出，禁止 `float64`。
- **脱敏**：`note`、`reason` 与 stderr 错误信息在落盘或输出前经 `internal/redact` 替换敏感令牌为 `[REDACTED]`。

## 轻量确定性验证方式
- 单元测试与竞态检测：`go test -race ./...`（使用 `t.TempDir()` 隔离数据目录，覆盖并发 `Flock` 审批、溢出、自批、超额、脱敏）。
- 静态门禁：`.guardrails/commit-gate.sh`（`golangci-lint`、`gitleaks`、`comment-guard.py`）。
- 真实 CLI 走查：编译 `./cmd/pettycash` 并在临时目录依次执行 `dept-set` / `submit` / `approve` / `reject` / `summary`。
