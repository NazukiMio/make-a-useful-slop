# MAUS 文档地图

全仓文档只有这一张地图。新文档先在下表找到位置再写；同一件事只写一处。

| 你要找 | 去哪 | 规矩 |
| :--- | :--- | :--- |
| 怎么用 MAUS | [README](../README.md)、[START](../START.md)（[中文](../START.zh-CN.md)）、[INSTALL](../INSTALL.md)、[docs/guide/](guide/plugins.md)、[案例](showcase/valisememo-one-prompt-frontend.md)（[中文](showcase/valisememo-one-prompt-frontend.zh-CN.md)） | 给用户看，中英双语、有行数上限。中文 README 终稿在 [docs/human/](human/README.zh-CN.md)，AI 只改旁边的 `README.zh-CN.ai-draft.md` |
| 现在做到哪、下一步 | [v1.2 计划](spec/plans/v1.2-honest-bilingual-plan.md)；暂停中：[v1.1 计划](spec/plans/v1.1-model-strength-plan.md) | `docs/spec/plans/` 只放进行中的计划 |
| 怎么跑、为什么这样、踩过的坑 | [docs/wiki/index.md](wiki/index.md) | 接手的 AI 先读这里；代码和测试与它冲突时改它 |
| 产品边界与结构 | [01-scope](spec/01-scope.md)、[02-arch](spec/02-arch.md)、[03-frontend-pack](spec/03-frontend-pack.md) | 门禁和工具会读，文件名不能改 |
| 用户拍过的板 | [decisions.md](spec/decisions.md) | 按时间追加；技术决策的来由写在 wiki |
| 数据格式约定 | [记忆外接](spec/memory-provider-contract.md)、[风格档案](spec/ui-taste-schema.md) | 改格式时同步改 |
| 搁置的想法、做不到的事 | `docs/spec/deferred.md`、[impossible.md](spec/impossible.md) | 前者只在用户点名时读 |
| 改 MAUS 本身、打包插件 | [docs/maintainer/](maintainer/README.md) | 给维护者 |
| 历史、审计、调研 | `docs/research/` | 档案。用户没点名就不读；首行必须是 `HUMAN-ONLY` 标记 |

`docs/research/` 里：`history/` 是旧计划、旧设计和旧决策原文，`audits/` 是审计与实测，`studies/` 是方法研究，`papers/` 是论文材料，`_external/` 是本地参考仓（不进 git）。

计划做完或被取代时：用 `git mv` 移到 `docs/research/history/plans/`，首行加 `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->`，更新本页，再跑 `bash tests/guardrail-selftest/run.sh --suite docs`。
