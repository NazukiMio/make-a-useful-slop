---
name: evidence-audit
description: Use when independently auditing a finished change after verify.sh has produced artifacts/verify-report.json for the current HEAD.
---
# evidence-audit

只信脚本产出的证据，不信 Coder 的自述。输入仅限：`artifacts/verify-report.json`、`git diff <init_sha or feature_base>..HEAD`（发生过重封时必须从 `init_sha` 起算）、`docs/spec/02-arch.md`。

## 步骤
1. 绑定检查：`jq -r .head_sha artifacts/verify-report.json` 必须等于 `git rev-parse HEAD`，否则立即中止并要求重跑 `verify.sh`。
2. 读报告字段：`manifest_ok` 必须为 true；`tamper_files` 与 `suppression_hits` 必须为空；`overall_pass` 必须为 true。任一不符即阻塞。
3. 架构漂移：对照 `02-arch.md` 的目录、import 方向与状态迁移，检查 diff 是否新增了未声明的模块、跨层依赖或第三方依赖。
4. 业务逻辑对抗审查（lint 抓不到的部分）：
   - IDOR：每个按 ID 取资源的入口是否校验调用者所有权；
   - 并发：共享可变状态是否有锁或原子操作，检查-使用之间是否有竞态；
   - 状态绕过：能否跳过状态机的中间步骤直达终态，或重放已完成操作。
5. 输出：每条发现带 `文件:行`、复现输入、严重度。无阻塞缺陷则明确写「通过」；有则打回 Phase 3。

## 约束
- 由全新的只读审计者执行，产出结论后结束；模型隔离与降级披露遵循当前客户端的档位规范。
