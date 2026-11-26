# 02-arch: spendwatch

## 技术栈
- Go（仅使用标准库，零第三方依赖），模块名 `spendwatch`。
- 静态检查：`golangci-lint` v2（`.golangci.yml`）。

## 目录树
```text
cmd/spendwatch/main.go       # 进程入口，把 os.Args 与 std io 交给 internal/cli
internal/domain/
  money.go                   # 正金额解析（分 int64）与格式化
  month.go                   # YYYY-MM 校验
  ledger.go                  # 额度、花费、按 (member, month) 聚合与超标判定
  ledger_test.go             # 领域单测（正常、跨月/跨人隔离、0/负数、临界点）
internal/store/
  store.go                   # JSON 本地文件读写与原子替换（temp + rename）
  store_test.go              # 持久化与损坏/拒写保护测试
internal/cli/
  cli.go                     # budget / add / status 子命令解析与输出（含 5 要素报警）
  cli_test.go                # 端到端 CLI 命令与退出码测试
```

## 允许 Import 方向（由 `.golangci.yml` `depguard` 强制）
- `cmd/spendwatch` -> `spendwatch/internal/cli`
- `internal/cli` -> `spendwatch/internal/domain`, `spendwatch/internal/store`
- `internal/store` -> `spendwatch/internal/domain`
- `internal/domain` -> 仅 Go 标准库纯计算包；**禁止**导入 `internal/store`、`internal/cli`、`os`、`net/http`、`unsafe`。
- `internal/store` -> **禁止**导入 `internal/cli`。

## 核心数据流
1. CLI 解析参数与 `--data` 路径 -> 调用 `domain.ParseMonth` / `domain.ParsePositiveCents` 校验输入。
2. `store.Load(path)` 读取 JSON（文件不存在时返回空账本）。
3. `domain.Ledger` 执行 `SetBudget` / `AddExpense` / `Evaluate`（按 `member + month` 独立聚合，判断是否 `spent > limit`）。
4. 写操作经 `store.Save(path, ledger)` 原子落盘；`cli` 渲染状态与 5 要素报警文案。

## 轻量确定性验证方式
- 单测与竞态检测：`go test -v -race ./...`
- 静态门禁：`golangci-lint run` 与 `.guardrails/commit-gate.sh`
- 冷启动真机 CLI 验证：按 `docs/spec/verify-playbook.md` 编译二进制并在 `mktemp -d` 独立目录跑完所有 `[KEEP]` 正常与失败路径并核对退出码和输出。
