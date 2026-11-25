<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->

# MakeAUsefulSlop 插件规章与通用锻造指南

本文档是 MakeAUsefulSlop 对**所有客户端插件**（官方插件与任意 Harness 自建插件）的统一规章制度与锻造教程。

## 一、定位与边界

1. **轻量 Skill 永远是一等公民**：`antigravity-skill`、`codex`、`claude`、`custom` 与 `--markdown-only` 始终保留并持续回归测试；插件是 **可选增强层**，绝不强迫使用。
2. **插件的唯一价值**：把单靠提示词容易漏掉的确定性检查（生命周期 Hook、原生交互门禁、只读审稿代理、按档位/复杂度卸载任务）落进 Harness 原生能力，而不是把整套规范再抄一遍。

## 二、非侵入性规章（所有插件必须遵守的红线）

| 红线 | 要求 |
| :--- | :--- |
| **命名空间隔离** | 所有 Hook 分组名、自定义子代理名、配置键必须带 `maus-` 前缀（如 `maus-session`、`maus-guard`、`maus-handoff`、`maus-reviewer`），禁止占用通用名字。 |
| **非 MAUS 仓零干扰** | 工作区没有有效 `.guardrails/profile` 时，所有 Hook 必须静默弃权（不注入提示、不拦工具、不写任何文件）。 |
| **安全边界零削弱** | 绝不允许为了“放行普通命令”而返回宽泛的 `allow` 绕过宿主或其它插件的安全检查。若宿主工具拦截钩子缺少安全弃权方式（例如实测发现：Antigravity `PreToolUse` 返回 `{}` 缺 `decision` 会被视为 `deny`，只有空 stdout 才真正弃权），必须先测清弃权协议；若宿主确实无法安全弃权，宁可不上拦截钩子也禁止返回 blanket `allow`。 |
| **本体与校验单一真相源** | 共享指令（`SKILL.md`、`profiles/`、`procedures/`）与 `.guardrails/` 保持 100% 客户端中立；交付报告核验必须复用 [handoff_core.py](../scripts/lib/handoff_core.py)，禁止各端分叉一套报告校验规则。 |
| **状态与包体隔离** | 插件运行时标记与默认模式存宿主 `$PLUGIN_DATA`；用户的“拒绝升级插件”记录存 `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/plugin-prefs.json`。**严禁**将个人偏好写入 Skill 包体目录或任何项目 Git 仓库。 |

## 三、可升级性规章（Upgradeability Contract）

所有官方插件目标与自建插件安装流程均须满足以下契约：

1. **原子替换**：使用临时暂存目录完成组装后再 `atomic_swap` 替换受管插件目录，避免升级中途失败损坏插件。
2. **升级保留用户选择**：
   - 未显式指定覆盖参数时，原地升级必须保留用户既有偏好。
   - **Antigravity**：`install-skill.sh --target antigravity` 若未显式传 `--handoff-mode`，自动继承旧插件已有的 `hooks/handoff-mode.txt`，并保留 `$PLUGIN_DATA/handoff-mode` 与 `config.json` 开关状态。见 [Antigravity 原生插件](antigravity-plugin.md)。
   - **Claude Code**：`install-skill.sh --target claude-plugin --upgrade` 原子替换受管 marketplace 目录；未传 `--handoff-mode` 时沿用旧包的 `hooks/handoff-mode.txt`，不触碰 `${CLAUDE_PLUGIN_DATA}`，包内文件被改动或多出文件时拒绝升级。Claude Code 直接读取该目录，新会话或 `/reload-plugins` 即生效。见 [Claude Code 原生插件](claude-plugin.zh-CN.md)。
   - **Codex**：`install-skill.sh --target codex-plugin --upgrade` 原地替换受管插件包，保留 marketplace 清单、安装策略和其他插件。用户在 Codex 刷新安装缓存后须重新审阅 Hook 信任。见 [Codex 本地插件试点](codex-plugin.md)。
3. **预览与冲突提示**：支持 `--dry-run` 预演；若检测到同宿主存在旧版独立 Skill 可能遮蔽插件开关，必须打印清晰告警。

## 四、触发礼仪：何时推荐升级为插件

- **仅在中长型项目定级阶段触发**：`standard` 进入“新项目 / 新特性 / 阶段里程碑”或 `strict` 定级时，若当前处于独立 Skill 模式且本机 `plugin-prefs.json` 未记为 `declined`，按 [plugin-forge.md](../skills/make-a-useful-slop/procedures/plugin-forge.md) 轻声询问一次。
- **严禁推销式打扰**：单次代码审计、`standard` 局部小修（1–3 文件无新需求）直接不问；用户拒绝后写入 `plugin-prefs.json`，此后永久静默，直到用户自己重提升级。

## 五、任意 Harness 插件锻造流程（无官方包时）

1. **优先排查官方包**：先查 `scripts/install-skill.sh --help`，已有官方插件目标（如 `antigravity`、`claude-plugin`、`codex-plugin`）直接走官方安装器，不重复造轮子。
2. **实地探测宿主能力矩阵**（先看宿主文档，不猜、不虚构）：

| 能力维度 | 需要核实的问题 | 插件对应用法 |
| :--- | :--- | :--- |
| **包格式与入口** | 需要什么 manifest？`hooks.json` 放根目录还是子目录？ | 按宿主规范打包，共享技能快照保持不变 |
| **生命周期 Hooks** | 支持哪些事件（会话启动、工具前/后、模型调用前/后、结束）？工具前钩子能否**真正弃权**？ | 仅将确定性检查下沉到已验证支持的事件 |
| **独立子代理 / 工作流** | 能否预置只读审稿代理？能否按轮次/Schema 编排并行审查？ | 固化 `slop-audit` + `security-check` 读证据顺序 |
| **交互与原生工具** | 有无结构化提问、带确认按钮的审批产物、进度清单或浏览器工具？ | 在专属 adapter 中路由，替代纯文本拉扯 |
| **Slash Commands** | 宿主命令能否由 Agent 调用，还是仅限人类在输入框手输？ | 仅限人类手输的命令只做场景推荐，不假装自动调用 |
| **模型与配额路由** | 能否按 Light / Standard / Deep 与物理配额池分层卸载？ | 写清降级规则与跨池审计披露 |

3. **出最小方案并过 Gate 1**：向用户展示宿主支持/不支持的能力清单、拟安装的 Hook 与文件清单，确认后再写入。
4. **上线前 6 项自测验收清单**：
   1. 非 MAUS 仓（无 `.guardrails/profile`）所有 Hook 均静默且不阻断任何工具。
   2. 命中规则时拦截准确，**未命中规则时绝不返回宽泛 `allow`**。
   3. 交付检查在无标记回合、`plan` 模式、用户取消时均静默；有效报告静默，缺失/脏树/过期/失败报告按用户选定模式生效且不死循环。
   4. 独立审稿子代理为只读且可追溯本会话原生回复。
   5. 重复安装/升级不丢失用户既有偏好，且不修改源码仓内的共享 Skill 文件。
   6. 若宿主自带插件自检或状态接口，实际安装后核验组件已全部加载。
