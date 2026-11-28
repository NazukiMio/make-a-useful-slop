# 严格档（Strict；也叫重度 / heavy）

账号、资金账本、多租户、隐私数据与核心公共库。先按 `profiles/standard.md` 做，本档再多出下面几条。

- **开工即锁定门禁设置**：初始化走 `bootstrap.md`（`preset=heavy`），强制 `gitleaks`；按 `guardrail-forger.md` 第 5 步在 `mktemp -d` 跑 1 反例 + 1 正例，再锁定 `gate2.sha`、`gate2-init.sha` 与含 `profile` 的 `manifest.sha256`。远端防篡改推荐受保护分支 CI + `CODEOWNERS` 锁定 `.guardrails/`。
- **开工前多一步**：`02-arch.md` 要写威胁边界；为 `[KEEP]` 建边界测试；单点小修也先写边界失败测试。
- **每次代码改动都双审**：交付前重跑 `.guardrails/verify.sh`（小修可带 `--since`），报告须 `profile_level == "strict"`、`overall_pass == true`；再做全新只读的可用性 + 安全双审（默认 `security:full`；用户把 `security` 降为轻度或退订时按 `slop-audit.md` 处理，变更记在 `decisions.md`），不能口头自查放行。
- **审稿跨家族**：做不到时写明降级并提示用户换另一个工具复审；交付附审稿模型披露。
- **不回显的要求只针对凭据与隐私字段**，不影响常规报错。
