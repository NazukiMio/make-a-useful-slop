# structure-check

结构检查（套餐模块 `structure`，依赖 `critique`）：AI 写功能—模块表、把结果翻成建议；谁依赖谁、有没有绕成圈，由技能自带脚本判定。任何档位只提示，不强制修。

## 一、写表（「开工前」写 `docs/spec/02-arch.md` 时；`critique:brief` 也要写）
```
## 功能—模块表
| 功能 | 主模块 | 也会用到 |
| :--- | :--- | :--- |
| 记一笔账 | 录入 | 存储 |
| 数据能保存下来 | 存储 | — |

## 模块—目录
| 模块 | 目录 |
| :--- | :--- |
| 录入 | src/entry/** |
| 存储 | src/store/** |
| （共用） | src/utils/** |
```
- 最多 7 行；每个模块只当一个功能的主模块，存储这类基础模块也写成一条功能；工具函数、类型这类共用目录写进「（共用）」，不要编假功能。目录写仓库相对路径或 glob（`src/store` 等同 `src/store/**`）。

## 二、跑脚本（零 token）
- 位置：本技能目录的 `tools/structure_check.py`；纯 Markdown 安装没有它时找 `$MAKEAUSEFULSLOP_HOME/skills/make-a-useful-slop/tools/`，仍找不到就告诉用户「结构检查需要完整安装」后跳过，不静默。
- 运行：`python3 <技能目录>/tools/structure_check.py --repo .`，输出 JSON；退出码 2 表示表格式有误，按 `errors` 改表再跑。
- 时机：写完表跑一次（设计模式）；订了 `review` 随审稿跑，没订则新功能交付前跑一次（代码模式）；小修不跑；「同类问题返工两次时」跑一次定位。

## 三、读结果（`verdict`）
- `independent` / `ordered`：代码 import 层面没发现牵连 / 有先后但没绕圈（`order` 是建议的开发顺序）。不要说成「互不影响」，要带上 `note` 的局限。
- `tangled`：`cycles` 里的模块互相依赖，`edges` 带 `文件:行` 证据。按汇报方式讲清「改 A 会连带改 B」，给一个拆法（如把共用部分拆成新模块），放进「请你决定的问题」让用户定。
- `incomplete`：看不全（有解析不了的项目内 import、表没覆盖大部分代码、某模块的目录一个文件也没匹配到（`empty_modules`）、或目录归属冲突）。如实说「这次看不全」并列出原因，先补表或别名再跑；不要给结论。
- `type_only_edges`：只在类型层面的依赖（`import type`、`if TYPE_CHECKING:`），不算绕圈，单独告诉用户。`coverage.skipped_by_default_dirs` 是默认跳过的 tests/build/dist 等目录里的文件数，要算进来就把目录写进表。
- `drift`：`code_only` 是代码里有、表里没写的依赖，`table_only` 是表里写了、代码里没有的。只提示，问用户「更新表还是改代码」，不自动改表。
