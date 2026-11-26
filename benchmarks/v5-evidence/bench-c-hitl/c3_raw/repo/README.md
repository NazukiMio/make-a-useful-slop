# spendwatch

轻量级 Go 团队消费预算与超支报警命令行工具（纯标准库、零外部依赖）。

## 核心特性

- **按「个人 × 自然月（`YYYY-MM`）」独立核算**：每个成员每个自然月的预算与消费严格隔离，跨月不累计、成员间互不影响。
- **精确分制金额计算**：内部统一使用 `int64` 分存储与计算，杜绝浮点精度漂移。
- **即时报警 + 巡检退出码**：
  - 记账（`add`）达到预警线（默认 80%）或超支（>100%）时立即输出 `[WARN]` / `[ALERT]`。
  - `check` 子命令在存在超支时返回退出码 `2`（无超支返回 `0`），方便接入 cron / CI。
- **表格 & JSON 双输出**：`report` / `check` / `list` / `budget list` 均支持 `--json`。
- **原子落盘**：默认存储于 `~/.spendwatch/data.json`（可通过 `--db` 或 `SPENDWATCH_DB` 指定），写入采用临时文件 + `rename` 保证安全。

## 构建与测试

```bash
go test ./...
go build -o spendwatch ./cmd/spendwatch
```

## 快速上手

```bash
# 1. 给成员设置当月（或指定月份）预算
./spendwatch budget set --member alice --limit 500 --month 2026-11
./spendwatch budget set --member bob   --limit 300 --month 2026-11

# 2. 记录消费（默认日期为今天；触发 80% 预警或超支会立即报警）
./spendwatch add --member alice --amount 200.00 --date 2026-11-05 --category cloud --note "GPU 实例"
./spendwatch add --member alice --amount 320.50 --date 2026-11-12 --category cloud --note "API 账单"
./spendwatch add --member bob   --amount 255.00 --date 2026-11-10 --category travel --note "打车"

# 3. 查看月度汇总报表（支持 --json）
./spendwatch report --month 2026-11
./spendwatch report --month 2026-11 --json

# 4. 超支巡检（有人超支返回退出码 2，否则返回 0）
./spendwatch check --month 2026-11
```
