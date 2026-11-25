# security-check

按需安全核查清单：**仅当**项目或改动涉及认证鉴权、权限边界、资金/账本、密钥、隐私数据、公网写接口，或 `artifacts/verify-report.json` 标明 `audit_required=true` 或 `profile_level=strict` 时由只读审稿人叠加执行；普通纯 UI 或本地无敏感小工具跳过本文件。

## 核查项（严禁将实锤安全缺陷降级为 Low/Info 放行）
1. **证据与锁定校验**：在已锁定/`strict` 仓核验 `head_sha == git rev-parse HEAD`、`diff_base` 匹配任务基线、`profile_level` 一致、`manifest_ok`/`worktree_clean`/`overall_pass` 为 `true`、`tamper_files`/`suppression_hits` 为空、`gitleaks_exit == 0`；不符直接 `BLOCK`。
2. **契约与规范一致性**：涉及安全的 `[KEEP]` 条款（金额/额度/时间窗口/权限/脱敏）必须有边界断言测试；若 `01-scope.md` 与 `02-arch.md` 自相矛盾判 `NEEDS_DECISION`。
3. **鉴权与越权（IDOR / Privilege）**：跨租户读写、重复 Key/Token Hash 映射冲突、空状态首次引导接管、默认配置 fail-open（如限额 `0` 当无限）。
4. **算术与状态机**：`int64`/金额/额度加法先防回绕溢出，负/零边界校验，状态机防跳过与终态防重放，锁与原子落盘（如 `0600` 权限）。
5. **脱敏与生产入口防误暴露**：正则匹配任意非空白敏感 token（含 `:` `.` `/` `+` `=`），错误日志禁止回显未脱敏原始输入（如误拼密钥）；**禁止把测试时钟/覆盖参数（如不受信任的 `--at`）暴露在生产 CLI/API 给普通调用方绕过限额**。
