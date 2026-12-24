# 决策日志

2026-12-15 及更早的 95 条在维护者档案 `docs/research/history/decisions-v0.5-v0.9.md`，仍然有效的部分已体现在代码和 [wiki](../wiki/decisions.md)。

| 日期 | 决定 | 原因 | 推翻第几行 |
| :--- | :--- | :--- | :--- |
| 2026-12-18 | `package=light`（按 `.maus/requested-tier.json` 从 `custom` 临时切为轻量/探索态，移除 `.maus/profile` 与本地 `.git/hooks/pre-commit`） | 在 `refactor/v1.0-slim-harness` 分支对门禁与插件内核做大刀阔斧重构期间，避免旧门禁与 Stop 强弹阻塞批次改造；v1.0 收官后重新挂回 | 临时替代此前 `custom` 档位 |
| 2026-12-24 | MAUS 力度随模型强度变化，不同模型给不同力度 | 其他设备可能用 DeepSeek、Gemini 等，不是所有模型都一样强 | — |
| 2026-12-24 | 给模型看的流程全部先实测再砍 | 现在用得少是因为 MAUS 没做完整、没带进更多项目 | — |
| 2026-12-24 | Studio 全留，只砍说明文字 | 用户选定 | — |
| 2026-12-24 | 活文档合并，档案归一处 | 文档太多太乱 | — |
