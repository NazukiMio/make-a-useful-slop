# security-check

按需安全核查清单：**仅当**项目或改动明确涉及认证鉴权、权限边界、多租户隔离、资金账本、密钥凭据、显式隐私数据或公网写接口，或 `profile_level=strict` / `audit_required=true` 时由只读审稿人叠加执行；普通单机 UI 或无敏感日常工具直接跳过本文件（禁止仅因普通表单有备注框就强行拉起全套封存或隐藏常规报错）。

## 核查项（严禁将实锤安全缺陷降级为 Low/Info 放行）
1. **证据与锁定校验**：仅在 `strict` 或已封存仓核验 `head_sha == git rev-parse HEAD`、`diff_base`、`profile_level`、`manifest_ok`/`worktree_clean`/`overall_pass` 为 `true`、`tamper_files`/`suppression_hits` 为空、`gitleaks_exit == 0`；不符直接 `BLOCK`。
2. **契约与规范一致性**：涉及安全的 `[KEEP]` 条款必须有边界断言测试；若 `01-scope.md` 与 `02-arch.md` 冲突判 `NEEDS_DECISION`。
3. **鉴权与越权（IDOR / Privilege）**：跨租户读写、重复 Key/Token Hash 冲突、空状态首次接管、默认配置 fail-open（如限额 `0` 当无限）。
4. **算术、并发与状态机**：`int64`/金额加法防回绕溢出，负/零边界校验，状态机防跳过与终态重放，锁与原子落盘（如 `0600` 权限）。
5. **精确脱敏（禁反噬普通报错）**：正则匹配含 `:` `.` `/` `+` `=` 的敏感凭据，禁止测试时钟/覆盖参数（如 `--at`）暴露生产入口。**「禁止回显原始输入」仅限认证口令、API Key、Token 及显式隐私字段**；普通业务参数/表单拼写错误必须明说错在哪一栏、怎么改。
