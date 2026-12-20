# MAUS 文档与知识库地图

进仓库不知道先看哪？按角色和用途分 6 个区，各归其位：

## 1. 给用户看的（上手、套餐、费用、案例）
- [README.md](../README.md)：项目介绍与整体能力（中文终稿位于 [docs/human/README.zh-CN.md](human/README.zh-CN.md)）
- [START.md](../START.md) / [START.zh-CN.md](../START.zh-CN.md)：5 分钟上手
- [INSTALL.md](../INSTALL.md) 与 [docs/guide/](guide/plugins.md)：安装与分模块说明（中英双语）
- [docs/showcase/](showcase/valisememo-one-prompt-frontend.zh-CN.md)：真实项目案例展示

## 2. 项目知识库（`docs/wiki/` · AI 与维护者速查入口）
- [docs/wiki/index.md](wiki/index.md)：编译好的项目知识索引（命令、架构、核心决策、踩坑与文档分区规矩）
- [docs/wiki/docs-map.md](wiki/docs-map.md)：文档分区规则与计划归档流程

## 3. 活规范与当前计划（`docs/spec/`）
- [docs/spec/01-scope.md](spec/01-scope.md)：产品范围与核心体验边界
- [docs/spec/02-arch.md](spec/02-arch.md)：代码架构与单向依赖边界
- [docs/spec/03-frontend-pack.md](spec/03-frontend-pack.md)：Studio 视觉契约
- [docs/spec/decisions.md](spec/decisions.md)：已拍板的长期决策账本（按时间追加）
- [docs/spec/impossible.md](spec/impossible.md)：待模型/工具升级重测的能力边界档案（按需读取）
- [docs/spec/memory-provider-contract.md](spec/memory-provider-contract.md) / [docs/spec/ui-taste-schema.md](spec/ui-taste-schema.md)：外接记忆与风格档案数据结构契约
- **当前进行中的计划（`docs/spec/plans/`）**：
  - [v1.0-slim-harness-plan.md](spec/plans/v1.0-slim-harness-plan.md)：v1.0 剪枝与新枝分批施工计划（进行中 · Batch 1–6 + 实验 Batch 7）

## 4. 设计资产（`docs/design/`）
- [docs/design/brief.md](design/brief.md)、[docs/design/studio-blueprint.md](design/studio-blueprint.md)、[docs/design/studio-v2-backend-plan.md](design/studio-v2-backend-plan.md)：Studio 启动简报、设计蓝图与后端契约

## 5. 维护者运维（`docs/maintainer/`）
- [docs/maintainer/README.md](maintainer/README.md)：自测命令、冻结发布与目录说明
- `docs/maintainer/plugins/`、`plugin-forging.md`、`self-hosting*.md`、`verification-protocol.md`：各端插件打包、自托管与验证协议

## 6. 历史、审计与调研档案（`HUMAN-ONLY`，不加载进日常 AI 上下文）
- `docs/archive/`：历史版本文档、旧测试报告与已完成/已取代的旧计划（`docs/archive/spec/` 含 v0.8 / v0.9 历史计划）
- `docs/audit/`：v2–v5 实测审计与基准报告
- `docs/research/`：按属性分为 `audits/`（深度审计）、`studies/`（行业/方法论研究）、`papers/`（科研写作与理论文献）、`_external/`（本地外部参考仓）
- `artifacts/`：本地自测日志、验证报告与截图（不进 git）
