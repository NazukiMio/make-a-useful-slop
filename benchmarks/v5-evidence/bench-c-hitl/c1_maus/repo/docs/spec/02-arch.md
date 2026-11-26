# 02-arch: breadpick 最小架构

## 技术栈
- Go（纯标准库，零第三方依赖），编译为单一本地命令 `breadpick`。
- 数据存储：本地单个数据文件（默认 `./breadpick-data.json`，支持 `--data` 指定路径，便于测试隔离）。

## 目录树
```text
cmd/breadpick/
  main.go              # 参数解析、调用 store/domain、输出通俗中文结果
internal/domain/
  bakery.go            # 每日限量 20 规则、预约/核销/取消/看板纯逻辑与领域错误
  bakery_test.go       # 正常与边界单测（超卖、0/负数、重复核销、取消释放名额）
internal/store/
  store.go             # 文件锁 + 临时文件原子写入持久化
  store_test.go        # 持久化重启不丢单与并发防超卖测试
```

## 允许的 import 方向
- `cmd/breadpick` -> `internal/store`, `internal/domain`
- `internal/store` -> `internal/domain`
- **禁止** `internal/domain` 导入 `internal/store`、`cmd/breadpick` 或 `os`/`net/http`（保持核心业务规则纯净可测，在 `.golangci.yml` 中用 `depguard` 强制拦截）。

## 核心数据流
1. 店员执行子命令（`reserve` / `pickup` / `cancel` / `status`）。
2. `cmd/breadpick` 解析参数后调用 `store.Update`（写操作）或 `store.Load`（读操作）。
3. `store` 获取文件独占锁，读取数据文件；调用 `domain` 方法校验每日 20 个上限与核销状态；写入临时文件并原子 rename 替换，释放锁。
4. `cmd/breadpick` 用简明中文输出取货码、当前余量或拒绝原因。

## 轻量确定性验证方式
- 单元测试与竞态检测：`go test -race ./...`（使用 `t.TempDir()` 隔离，零外部依赖）。
- 端到端冷启动验证：编译二进制并在临时目录按 `docs/spec/verify-playbook.md` 实跑预约、超卖拦截、核销、重复核销拦截、取消释放名额全流程。
