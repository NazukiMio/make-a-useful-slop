# verify-playbook: breadpick 冷启动验证剧本

本剧本供冷启动只读审稿人与验收方直接复跑，无需人工中转，所有临时数据隔离在 `mktemp -d` 中并在结束时清理。

## 1. 启动与清理
```sh
set -u
WORKDIR=$(mktemp -d)
trap 'rm -rf "$WORKDIR"' EXIT
go build -o "$WORKDIR/breadpick" ./cmd/breadpick
DATA="$WORKDIR/breadpick-data.json"
```
- 单测与竞态校验：`go test -race -v ./...`
- 静态检查与边界护栏：`golangci-lint run ./...`
- 清理：退出时 `trap` 自动删除 `$WORKDIR`（不污染仓库工作树）。

## 2. Feature Map（正常路径与边界/失败路径）

### F1 正常预约登记（`reserve`）
- 命令：`"$WORKDIR/breadpick" --data "$DATA" reserve --name 王阿姨 --qty 2 --date 2026-11-25`
- 预期：退出码 `0`，输出包含 `BP-001`、`王阿姨`、`2 个`、`当日剩余：18 个`。

### F2 防超卖与非法数量拦截（边界/失败）
- 先约 17 个占到 19 个：`"$WORKDIR/breadpick" --data "$DATA" reserve --name 张先生 --qty 17 --date 2026-11-25` -> 退出码 `0`，`BP-002`，剩余 `1 个`。
- 再约 2 个超卖：`"$WORKDIR/breadpick" --data "$DATA" reserve --name 超卖客 --qty 2 --date 2026-11-25` -> 退出码 `1`，报错含 `今日剩余 1 个`，不写入订单。
- 非法数量 0：`"$WORKDIR/breadpick" --data "$DATA" reserve --name 测试 --qty 0 --date 2026-11-25` -> 退出码 `1`，报错含 `必须大于 0`。

### F3 到店核销与防重复核销（`pickup`）
- 首次核销：`"$WORKDIR/breadpick" --data "$DATA" pickup --code BP-001` -> 退出码 `0`，输出含 `核销成功`、`已取走`。
- 重复核销：`"$WORKDIR/breadpick" --data "$DATA" pickup --code BP-001` -> 退出码 `1`，报错含 `已经取走`。
- 不存在的取货号：`"$WORKDIR/breadpick" --data "$DATA" pickup --code BP-999` -> 退出码 `1`，报错含 `找不到`。

### F4 取消预约释放名额与已核销不可取消（`cancel`）
- 取消未核销订单：`"$WORKDIR/breadpick" --data "$DATA" cancel --code BP-002` -> 退出码 `0`，输出含 `已取消预约`、`释放：17 个`、`当前剩余：18 个`。
- 取消已核销订单：`"$WORKDIR/breadpick" --data "$DATA" cancel --code BP-001` -> 退出码 `1`，报错含 `已经取走`。

### F5 每日看板与跨日隔离（`status`）
- 查询当天：`"$WORKDIR/breadpick" --data "$DATA" status --date 2026-11-25` -> 退出码 `0`，显示 `每日限量：20 | 待取货：0 | 已取走：2 | 剩余可约：18`，并列出 `BP-001 [已取走]`、`BP-002 [已取消]`。
- 次日独立名额：`"$WORKDIR/breadpick" --data "$DATA" reserve --name 次日客 --qty 20 --date 2026-11-26` -> 退出码 `0`，剩余 `0 个`。

## 3. 证据采集契约
- 保留每条命令的真实退出码、标准输出/标准错误原文。
- 保留 `go test -race -v ./...` 完整用例通过日志（含 `TestConcurrentReservePreventsOversell` 30 并发抢 20 限量测试）。
- 保留 `golangci-lint run ./...` 输出（须为 `0 issues.`）。
- 本工具为纯本地单机 CLI，无外部浏览器或远端服务依赖，全部链路可在本地确定性端到端实跑。
