# 插件做了什么

[English](plugins.md) · [回到快速上手](../../START.zh-CN.md)

插件就是同一份技能，再加上几项自动检查。安装或升级时，把这个仓库交给你的 AI，说「按 INSTALL.md 帮你自己装上 MakeAUsefulSlop」。在没装 MakeAUsefulSlop 门禁的文件夹里（没有 `.maus/policy.json`），插件不拦截、不提问、也不核对交付，只转达你存过的习惯和计划，并记下对话在哪个文件夹，好让 Studio 打开对应的项目。

| 它做什么 | Claude Code | Codex | Antigravity |
| :--- | :---: | :---: | :---: |
| 会话开始时提醒 AI：你的套餐、回复语言、高风险路径 | ✓（对话被压缩后再提醒一次） | —（不能插文字） | ✓ |
| AI 读密钥文件、读搁置的想法、改门禁设置前先问你 | ✓ 先问 | 先拒绝，并告诉你在终端敲什么 | ✓ 先问 |
| 拒绝跳过门禁的提交（`--no-verify`） | ✓ | ✓ | ✓ |
| AI 改高风险路径里的文件前，补一句提醒 | ✓ | — | — |
| 改过代码的回合结束时核对交付 | ✓ | ✓ | ✓ |
| 自带审稿代理（要求它不改文件，但它能运行命令） | ✓ | — | ✓ |

## 有风险的读和改，先问你

AI 做下面这些事之前，插件会先问你（Codex 是先拒绝并说明原因）：

- 读密钥文件：`.env` 和 `.env.*`（示例/模板文件除外）、`*.pem`、`id_rsa` 这类私钥、`.ssh/` 下的文件。只看变量名（`cut -s -d= -f1 .env`）不受影响；
- 读 `docs/spec/deferred.md`，也就是你推到以后再说的想法；
- 改门禁或检查规则的设置（`.maus/`、`.guardrails/`、`.github/workflows/`、各种 lint 配置），或者卸载门禁。重新锁定门禁（`maus-gate reseal`）一律拒绝，只能由你在自己的终端里运行。

Claude Code 和 Antigravity 会弹出确认框，你点同意才放行。Codex 不能弹框，要放行就在你自己的终端里运行 `maus-gate grant secret`（或 `deferred`、`config`、`uninstall`），1 小时内有效；`maus-gate grant --revoke` 立即收回。AI 自己不能运行这条命令，对话里的「我同意」也不算授权。 让 AI 无人值守长跑之前，先冻结给它打分的测试：在你自己的终端运行 `maus-gate freeze tests/`。运行 `maus-gate thaw` 之前，AI 改不了这些文件；它们一旦变了，`maus-gate verify` 和提交都会失败。

它只防 AI 顺手的常见写法，不是沙箱，换个写法就可能拦不住。真正的硬关卡是提交门禁。

## 交付核对

在订了交付核对的项目里（标准、严格默认都订），只要这一轮改过代码，回合结束时插件就核对验证结果是不是对应现在的文件，并告诉你通过、可以提交，还是没通过、差在哪。没提交的改动也算在内：查过以后原样提交，结果继续有效；又改了，就要重新查。它只看这些确定的状态，不猜 AI 说了什么，也不把 AI 打回去。订了独立审稿的项目，还会告诉你这些改动有没有审稿记录（`artifacts/review.json`）。

去哪看结果：Claude Code 和 Antigravity 直接显示在对话里；Codex 在回复下方的 **… → Hook stats → Stop** 里。

## MAUS Studio 面板

对 AI 说「打开 MAUS Studio」就能打开。Antigravity 里面板在侧栏。Claude Code 和 Codex 共用本机浏览器面板，连续 10 分钟没有请求会自动退出。总览里能看到每个活跃项目正在用哪些工具。Claude Code 聊天旁边还会出现一个 MAUS 侧栏，显示待审草稿、批注和最近的评审分数；以后随时输入 `/maus-pane` 也能打开它。浏览器里发到对话的内容，会经这个侧栏交给 AI。侧栏需要 Claude Code 2.1.287 或更新的版本；版本太旧时，浏览器里照样能看能改，只是发不到对话里，会弹出要发的文字，复制到对话里就行。

## 升级之后

- Claude Code：开一个新对话。只输入 `/reload-plugins` 的话，Studio 服务器还是旧的，要再到 `/mcp` 里重连 studio。
- Codex：开一个新对话，然后在 设置 → Hooks（或 `/hooks`）里重新信任 MakeAUsefulSlop 的钩子。
- Antigravity：开一个新对话；插件如果是关着的，在 Customizations 里打开。

如果另外还装了一份单独的技能，插件能用之后把它删掉，免得技能被加载两遍。
