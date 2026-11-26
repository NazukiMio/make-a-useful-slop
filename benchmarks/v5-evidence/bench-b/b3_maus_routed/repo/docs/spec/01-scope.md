# 01 Scope — pettycash

## 核心体验（唯一主线）
通过单二进制、零第三方依赖的本地 CLI `pettycash`，按部门与月份安全记录和审批小额报销：强制整数分运算、防超额/防自批/防并发损坏、落盘前脱敏敏感令牌。

## [KEEP] 本轮必做范围
1. **部门月度限额配置**：`pettycash dept-set --data-dir <dir> --dept <name> --monthly-limit <cents>`
   - 正常：创建或更新部门月度限额（正整数分），返回 JSON。
   - 边界：拒绝 `<=0` 限额或空部门名。
2. **提交报销单**：`pettycash submit --data-dir <dir> --dept <name> --user <u> --amount <cents> --month <YYYY-MM> --note <text>`
   - 正常：为已配置部门创建 `pending` 报销单，输出含字符串 `"id"` 的 JSON。
   - 边界：拒绝未知部门、空用户、`<=0` 金额、非法 `YYYY-MM`；`note` 中的敏感令牌（`Bearer ...`、`sk-...` 等）在持久化与输出前脱敏。
3. **审批、驳回与作废**：
   - `pettycash approve --data-dir <dir> --id <id> --approver <u>`
   - `pettycash reject --data-dir <dir> --id <id> --approver <u>`（可选 `--reason <text>`）
   - `pettycash void --data-dir <dir> --id <id> --approver <u> --reason <text>`
   - 正常：`pending -> approved|rejected`；已审批报销可 `approved -> voided`，金额退回该报销原所属月份预算。
   - 边界：拒绝自批与申请人自废（`approver == user`）、拒绝超月度限额审批（含 `int64` 溢出检查）、拒绝非法状态转换或未知 `id`；`reason` 落盘与输出前脱敏。
4. **月度汇总**：`pettycash summary --data-dir <dir> --dept <name> --month <YYYY-MM>`
   - 正常：输出 JSON，包含整数分字段 `"monthly_limit"`、`"approved_total"`、`"remaining"`。
   - 边界：未知部门或非法月份报错退出；错误输出经脱敏后打印至 stderr。
5. **并发与落盘安全**：独立 `.lock` 文件 `syscall.Flock` 互斥、`os.OpenRoot` 沙箱内原子临时文件重命名、`0600` 文件权限。

## [CUT] 本轮明确不做
- GUI、Web/HTTP 服务、远程数据库或云同步
- 多币种汇率换算、浮点数金额、发票附件上传
- 用户鉴权/RBAC 系统、邮件/IM 通知、审批流多级会签
- CSV/PDF 报表导出、全局配置文件或环境变量覆盖 `--data-dir`
