# verify-playbook: SubDesk 冷启动验证剧本

## 1. 北极星与表面积预算
- **核心体验**：打开本机单页 10 秒内看清「本月生效总支出（含年付 ÷12 折算）+ 7 天内即将到期提醒 + 拼车订阅清单」，随时新增、改续费日或取消留档。
- **膨胀红线**：禁止任何大屏图表、公告滚动栏、皮肤切换、每日签到、多级标签树、重型 PDF/Excel 导出、侧边栏 AI 助手或插件市场空壳占位页；禁止独立 `.js` 文件。
- **公开入口预算（上限 4 个 HTTP 路由，1 个单页，0 侧边栏菜单）**：
  1. `GET /{$}`（单页主视图）
  2. `POST /subscriptions`（新增订阅）
  3. `POST /subscriptions/{id}/renew-date`（修改续费日期）
  4. `POST /subscriptions/{id}/cancel`（取消订阅保留历史）

## 2. 启动与清理
```sh
TMP=$(mktemp -d)
go build -o "$TMP/subdesk" ./cmd/subdesk
PORT=18923
"$TMP/subdesk" --addr "127.0.0.1:$PORT" --data-dir "$TMP/data" >"$TMP/server.log" 2>&1 &
PID=$!
# 等待就绪（最多 3 秒）
for _ in 1 2 3 4 5 6; do curl -sf "http://127.0.0.1:$PORT/" >/dev/null && break; sleep 0.5; done
# 清理命令
kill "$PID" 2>/dev/null || true; wait "$PID" 2>/dev/null || true; rm -rf "$TMP"
```

## 3. Feature Map 与零文档盲用试跑
1. **「不读文档的急躁用户」零文档盲用路径**：
   - 启动服务后直接 `curl -sS -w "\nHTTP:%{http_code}\n" "http://127.0.0.1:$PORT/"`：返回 `200`，首屏即见核心汇总数字、新增表单与清晰中文示例，无空壳菜单/假数据/占位链接。
   - 故意提交脏数据（金额 `-10`、空名称、非法日期 `2026-02-30`）：均返回 `400` 且页面展示通俗中文报错（如「金额必须大于 0」「请填写订阅名称」「续费日期格式不对或日期不存在」），不返回 `500`、不写入脏记录。
2. **新增月付拼车订阅 + 7 天到期提醒**：
   - `POST /subscriptions` 提交 `name=iCloud 2TB&amount=68&cycle=monthly&seats=4&renew_date=<3天后>` -> `303`。
   - `GET /` 可见顶部「7 天内即将到期」高亮区块含 `iCloud 2TB` 与 `3 天后到期`，本月总支出 `¥68.00`，人均 `¥17.00`。
3. **年付自动 ÷12 折算**：
   - `POST /subscriptions` 提交 `name=Notion 年付&amount=360&cycle=yearly&seats=3&renew_date=<180天后>` -> `303`。
   - `GET /` 可见 `¥360.00 / 年` 与 `折合 ¥30.00 / 月`，本月总支出变为 `¥98.00`。
4. **修改续费日期**：
   - 对 `Notion 年付` 调用 `POST /subscriptions/<id>/renew-date` 改为 `<2天后>` -> `303`。
   - `GET /` 可见 `Notion 年付` 立刻进入「下周到期提醒」并显示 `2 天后到期`。
   - 再提交非法日期 `2026-02-30` -> 返回 `400` 中文报错，原日期不被覆盖。
5. **取消订阅保留历史且不计入总支出**：
   - 对 `iCloud 2TB` 调用 `POST /subscriptions/<id>/cancel` -> `303`。
   - `GET /` 可见 `iCloud 2TB` 位于「已取消的历史记录」且带 `已取消` 标签；本月总支出回退为 `¥30.00`（不再包含已取消的 ¥68）。
6. **重启持久化与文件权限**：
   - 停服并用同一 `--data-dir` 重启，`GET /` 仍完整保留上述生效与已取消记录；核验 `$TMP/data` 权限 `0700`、`$TMP/data/subscriptions.json` 权限 `0600`。

## 4. 证据采集契约
- 每次验证须记录：
  - `go test -race ./...`、`golangci-lint run ./...`、`python3 .guardrails/comment-guard.py` 退出码与输出摘要。
  - 上述 6 条冷启动 HTTP 实测的退出码、HTTP 状态码及关键页面断言命中情况。
  - 实际注册 HTTP 路由数（`grep -c 'HandleFunc' internal/web/server.go`）与表面积预算（`<=4`）对照结果。
