# MAUS 文档与计划地图

进仓库不知道先看哪？按角色看下面这几份就够了。

## 给用户看的（上手、套餐、费用）
- [README.md](../README.md)：项目介绍与整体能力
- [START.md](../START.md) / [START.zh-CN.md](../START.zh-CN.md)：5 分钟上手
- [INSTALL.md](../INSTALL.md) 与 [docs/guide/](guide/plugins.md)：安装与分模块说明（中英双语）

## 给维护者与 AI 看的活规范
- [docs/maintainer/README.md](maintainer/README.md)：维护说明、自测命令与冻结发布
- [docs/spec/01-scope.md](spec/01-scope.md)：产品范围与核心体验边界
- [docs/spec/02-arch.md](spec/02-arch.md)：代码架构与单向依赖边界
- [docs/spec/decisions.md](spec/decisions.md)：已拍板的长期决策账本（按时间追加）
- [docs/spec/impossible.md](spec/impossible.md)：待模型/工具升级重测的能力边界档案（按需读取）
- [docs/spec/03-frontend-pack.md](spec/03-frontend-pack.md) 与 [docs/design/](design/studio-blueprint.md)：Studio 视觉契约与设计稿

## 当前开发计划（`docs/spec/plans/`）
- [v0.9-stage-a-plan.md](spec/plans/v0.9-stage-a-plan.md)：阶段 A 施工计划（`/maus-critique` 与自动刹车、Studio 体积瘦身、提示词公理 Beta 子页与 `.maus/promptignore`、界面降噪与收尾）
- [v0.9-future-plan.md](spec/plans/v0.9-future-plan.md)：下一阶段 Future Plan（Studio 瘦身、任务型多 Harness Orchestrator 与中间路由、Skill 路由下沉、真跑 Eval 与 Arena 上屏）
- [v0.8-master-plan.md](spec/plans/v0.8-master-plan.md)：v0.8 三阶段总计划（已完成 · Phase 1–3）
- [v0.8-next-plan.md](spec/v0.8-next-plan.md)：Studio 报告抽屉、3 秒心跳瘦身与 Batch 1.5 明细（已与总计划 Phase 2 对齐）
- [v0.8-improvement-plan.md](spec/v0.8-improvement-plan.md)：早期搬迁与源码核验明细（已合并进总计划）

## 历史与调研档案（不加载进日常 AI 上下文）
- `docs/research/`、`docs/audit/`、`docs/archive/`：调研原文、实测报告与历史归档
- `artifacts/`：本地自测日志、验证报告与截图（不进 git）
