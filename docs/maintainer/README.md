# For maintainers / 维护者文档

For people changing MakeAUsefulSlop itself. Users only need [README](../../README.md), [START](../../START.md) and [docs/guide](../guide/plugins.md). For compiled architecture, decisions, gotchas, and doc zoning rules, see [docs/wiki/index.md](../wiki/index.md).
给修改 MakeAUsefulSlop 本身的人看。普通用户只需要 README、START 和 docs/guide。编译好的架构、决策、踩坑与文档分区规则见 [docs/wiki/index.md](../wiki/index.md)。

## Self-test / 自测

Runs in throwaway repos under `/tmp`; touches no real repository or installed plugin. Takes about 10 minutes.
在 `/tmp` 的临时仓库里跑，不碰真实项目和已装插件，约 10 分钟。

```bash
bash scripts/install-skill.sh --sync
bash tests/guardrail-selftest/run.sh
# Optional: TypeScript ESLint/tsc cases (needs typescript <= 6)
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

`src/guardrails/` and `templates/` at the repo root are the source of truth; `--sync` copies them into `skills/make-a-useful-slop/resources/`.
根目录的 `src/guardrails/` 和 `templates/` 是源头，`--sync` 把它们复制进技能的 `resources/`。

## Frozen releases / 冻结发布

Build Studio with `node src/studio/ui-src/build.mjs`, sync, then run `scripts/package-runtime.sh`. Keep the resulting `dist/maus/` together. From that directory use the usual `scripts/install-skill.sh --target …` commands. The installer regenerates the marketplace paths for this machine.
先构建 Studio、同步资源，再打包。保留完整发布目录，在其中用原安装命令安装。安装器会重建本机市场路径。开发仓改动和单纯打包都不会改动正在使用的版本。

The frozen runtime under `~/.local/share/maus/runtime/` owns guardrails, templates, tools, shared hook code and Studio. Run `python3 ~/.local/share/maus/runtime/studio/web_server.py` to open it without a client. Each client gets a private return channel on the same loopback server.
运行端集中存放门禁、模板、工具、公共脚本和面板。浏览器按需启动，各会话单独回传。卸载插件会保留运行端和用户数据。替换运行端失败时，原目录继续可用。测试可指定 `MAUS_RUNTIME_HOME`。

## Layout / 目录

| Path | What it is |
| :--- | :--- |
| `skills/make-a-useful-slop/` | The shared skill: `SKILL.md` (unpacked, ≤100 lines), `procedures/`, `profiles/`, `adapters/`, `tools/`, `resources/` |
| `src/guardrails/`, `templates/` | Commit gate, `verify.sh`, comment guard, base lint configs, CI workflow template |
| `scripts/install-skill.sh` | Installer for every target, `--upgrade`, `--uninstall`, `--sync` |
| `scripts/lib/` | Shared hook code: delivery check, commit guard, read/write policy |
| `scripts/{claude,codex,antigravity}-plugin/` | Per-host plugin packaging and hooks |
| `tests/guardrail-selftest/` | End-to-end selftest |
| `docs/guide/` | User guides (English + 中文) |
| `docs/spec/` | Decision log and design specs, read by the agent |
| `docs/archive/`, `docs/audit/`, `docs/research/` | History and research, HUMAN-ONLY: not loaded into agent context |

## Reference / 参考

- [Per-host plugin details](plugins/claude.md) (also [codex](plugins/codex.md), [antigravity](plugins/antigravity.md)): hook events, upgrade rules, verified behavior
- [Plugin charter and forging for other hosts](plugin-forging.md)
- [Iterating with an installed snapshot](self-hosting.md) ([中文](self-hosting.zh-CN.md))
- [Verification report and behavior acceptance](verification-protocol.md)
- [Decision log](../spec/decisions.md)
