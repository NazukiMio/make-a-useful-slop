# 外部规范参考 Ref-03：AI 前端工程化、设计契约与可访问性权威规范索引

> **材料角色**：前端工程化与运行时审计外部规范参照（用于支撑本课题在前端 UI 层将“模糊审美”转化为“确定性设计契约 + 渲染后可访问性/几何校验”的工程依据）
> **筛选标准**：仅纳入由 Google / Chrome 官方团队公开发布的工程规范、技能仓库与可访问性审计工具，排除缺乏实证支撑的泛泛工具清单。

---

## 一、设计契约与结构化前置约束（对抗 AI 审美均值回归）

1. **Google `DESIGN.md` 规范（Design Contract Specification）**
   - 公开来源：`https://github.com/google-labs-code/design.md/blob/main/docs/spec.md`
   - 核心工程机制：将品牌色彩体系、字号阶梯、间距基准与组件边界固化为版本化的结构化文档 `DESIGN.md`，作为长期有效的前置约束输入给编码模型，避免模型在多轮迭代中漂移或退回默认模板。
   - 官方参考示例（Atmospheric Glass）：`https://github.com/google-labs-code/design.md/blob/main/examples/atmospheric-glass/DESIGN.md`
2. **Google `extract-design-md`（从现有代码/站点逆向提取设计契约）**
   - 公开来源：`https://github.com/google-labs-code/stitch-skills/tree/main/plugins/stitch-design/skills/extract-design-md`
   - 核心工程机制：通过逆向提取结构化设计令牌（Tokens）而非让模型直接“看图浅层抄色”，减少跨页面风格撕裂（缝合怪效应）。
3. **Google `gemini-frontend-design`（官方前端设计技能）**
   - 公开来源：`https://github.com/google-gemini/demolab/tree/main/skills/gemini-frontend-design`
   - 核心工程背景：Google 官方开源的前端设计技能，其内部评测报告显示相比常见第三方前端提示技能在约 75% 的对照场景下更受人类偏好（注：属官方自报评测数据，非第三方盲审基准）。

---

## 二、确定性浏览器审计与现代 Web 工程底线（对抗代码与渲染开环）

4. **Chrome DevTools MCP `a11y-debugging`（确定性可访问性审计技能）**
   - 公开来源：`https://github.com/ChromeDevTools/chrome-devtools-mcp/tree/main/skills/a11y-debugging`
   - 核心工程机制：通过真实 Chrome DevTools 协议检查渲染后的色彩对比度、48×48px 触控热区、语义化 HTML、ARIA 标签与键盘焦点状态，用运行时物理实测替代纯源码静态猜测。
5. **Chrome `modern-web-guidance`（现代 CSS 与视图过渡工程指南）**
   - 公开来源：`https://github.com/GoogleChrome/modern-web-guidance`
   - 核心工程机制：规范原生 CSS 视图过渡、滚动驱动动画与渐进增强实践，避免 AI 盲目引入重型前端动效依赖。
6. **web.dev `Learn Responsive Design`（响应式布局工程基准）**
   - 公开来源：`https://web.dev/learn/design`
   - 核心工程机制：界定多视口（桌面宽屏与窄屏移动端）布局不崩坏、无横向溢出与合理信息折叠的工程验收底线。
