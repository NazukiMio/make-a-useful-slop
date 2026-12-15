# 待攻克任务档案（`docs/spec/impossible.md`）

记录当前模型经多次实证尝试后仍因**确定性能力边界**未能完成的任务，待后续模型或工具升级后在 MAUS Studio 一键触发重测。

- 仅当出现可复现阻塞时才追加条目；日常开发无需读取本文件，仅在发现 `status: open` 条目或用户主动发起重测时查看。
- 每条使用 `## <任务标题>` 小节，包含固定字段：
  - `- **status**: open`（可选 `open` | `retested-pass` | `obsolete`）
  - `- **date**: YYYY-MM-DD`
  - `- **repro**: <可复现命令或步骤>`
  - `- **blocker**: <真实报错或能力瓶颈>`

当前暂无待攻克条目（0 项 `open`）。
