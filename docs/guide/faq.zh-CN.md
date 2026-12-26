# 常见情况

[English](faq.md) · [回到快速上手](../../START.zh-CN.md)

下面这些都只要在对话里说一句，剩下的交给 AI。

| 情况 | 怎么说或怎么做 |
| :--- | :--- |
| 汇报看不懂 | 「说简单点」（或「技术一点」），会被记住。 |
| 想先把问题问清楚再动手 | 「问清楚再做」；想换回来就说「少问点先做」。 |
| 要离开一会儿 | 「我去忙了，按推荐走」。AI 只选稳妥的推荐项，并把每个决定记下来等你回来看。只对这次对话有效。 |
| 做到一半冒出新想法 | 直接说。AI 会先看它是否符合主要目标，可能建议推到以后再做。 |
| 想看推到以后的想法 | 「看看我们推后了哪些想法」。 |
| 想推翻之前的决定 | 直接说。决定记在 `docs/spec/decisions.md`，新的一行会覆盖旧的。 |
| 交付核对说「没有声明检查命令」 | AI 没写下怎么证明做好了。让它把验证命令写进 `artifacts/brief.json`；每次都要跑的检查，同意它改 `.maus/policy.json`。 |
| 门禁拦下新的 `.env` | 多半拦得对：让 AI 把它加进 `.gitignore`。确定里面没有密钥的话，在你自己的终端里运行 `maus-gate grant secret`，再提交一次。 |
| 同一个错误反复出现 | 「把这个变成规则」。AI 会加一条检查，以后自动拦下。 |
| 门禁提示设置需要重新锁定 | AI 会先列出改了哪些文件。同意的话，在你自己的终端里运行 `maus-gate reseal`；AI 不能代劳。 |
| 升级 | 对你的 AI 说：「按 https://github.com/NazukiMio/make-a-useful-slop 里的 INSTALL.md 再装一次」。 |
| 从电脑上卸载 | 对你的 AI 说：「按 INSTALL.md 卸载 MakeAUsefulSlop」。 |
| 从项目里撤掉 | 让 AI 先运行 `maus-gate uninstall --dry-run`，看过清单后再去掉 `--dry-run` 运行。不会自动提交，还会保留你的个人偏好。 |

## 什么时候该用别的

- **只想在提交时拦住密钥、`.env` 和 `TODO`**：让 AI 写个小脚本就行。我们自己试过，15 行就能拦住同样三种失误。
- **想要一整套 AI 编程的工作流程**：[Superpowers](https://github.com/obra/superpowers) 用的人多得多。
- **主要是界面不好看**：[Impeccable](https://github.com/pbakaus/impeccable) 专门做这个。
- **想用固定规则找没用的和重复的代码**：[aislop](https://github.com/scanaislop/aislop) 在本机或 CI 里跑，不用模型。

AI 总说「做好了」，你却看不出是不是真的，这时候才用得上 MakeAUsefulSlop。这几个工具我们还没并排比过。

**诚实边界**：AI 在你的终端里、用你的权限干活，所以本地门禁防的是手滑，防不了存心绕过。高风险项目建议再在仓库的 CI 里开上检查，并用 `CODEOWNERS` 保护 `.maus/`；第一次交付时 AI 会问你要不要开。
