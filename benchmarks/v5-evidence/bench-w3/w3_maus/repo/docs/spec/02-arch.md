# 02-arch: SubDesk 最小架构

## 1. 技术栈与约束
- 语言与依赖：Go 标准库（`net/http`、`html/template`、`encoding/json`、`os.OpenRoot`），零第三方 Go 依赖，零独立 `.js` 文件。
- 运行入口：`./cmd/subdesk`，支持 `--addr`（默认 `127.0.0.1:8080`）和 `--data-dir`（默认 `./data`）。
- 持久化：本地 JSON 文件（`<data-dir>/subscriptions.json`），目录权限 `0700`，文件权限 `0600`，写入通过 `os.OpenRoot` + 临时文件原子替换。

## 2. 目录树
```text
cmd/subdesk/
  main.go          # 参数解析、依赖组装、HTTP 优雅启停
internal/sub/
  sub.go           # 领域模型、输入校验、到期判定、月度成本汇总
  sub_test.go      # 核心规则与边界单测
internal/store/
  store.go         # 基于 os.OpenRoot 的 JSON 读写与并发保护
  store_test.go    # 落盘权限、重启持久化与并发读写测试
internal/web/
  server.go        # HTTP 路由、表单处理、PRG 重定向与中文报错
  templates.go     # 内嵌 html/template 页面与轻量 CSS
  server_test.go   # 端到端 HTTP 正常与脏数据测试
```

## 3. 允许 import 方向
- `cmd/subdesk` -> `internal/store`, `internal/web`
- `internal/web` -> `internal/sub`, `internal/store`
- `internal/store` -> `internal/sub`
- `internal/sub` -> 仅 Go 标准库（严禁依赖 `net/http`、`internal/store`、`internal/web`）
- `internal/store` -> 严禁依赖 `net/http`、`internal/web`

## 4. 核心数据流
浏览器提交 HTML 表单 -> `internal/web` 解析并调用 `internal/sub` 校验 -> `internal/store` 原子写 JSON -> 303 重定向回首页 -> `internal/web` 读取列表并由 `internal/sub` 计算月度总账与 7 天到期清单后渲染页面。

## 5. 轻量确定性验证方式
1. `go test -race ./...` 与 `golangci-lint run ./...` 与 `.guardrails/comment-guard.py`。
2. 编译二进制到 `/tmp`，以临时 `--data-dir` 和随机本地端口冷启动，使用 `curl` 实测首页渲染、新增、脏输入报错、取消保留历史及重启后数据持久化，最后停服清理临时目录。
