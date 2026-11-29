# For maintainers / 维护者文档

For people changing MakeAUsefulSlop itself. Users only need [README](../../README.md), [START](../../START.md) and [docs/guide](../guide/plugins.md).
给修改 MakeAUsefulSlop 本身的人看。普通用户只需要 README、START 和 docs/guide。

## Self-test / 自测

Runs in throwaway repos under `/tmp`; touches no real repository or installed plugin. Takes about 10 minutes.
在 `/tmp` 的临时仓库里跑，不碰真实项目和已装插件，约 10 分钟。

```bash
bash scripts/install-skill.sh --sync
bash tests/guardrail-selftest/run.sh
# Optional: TypeScript ESLint/tsc cases (needs typescript <= 6)
TS_DEPS_DIR=/path/with/node_modules bash tests/guardrail-selftest/run.sh
```

`.guardrails/` and `templates/` at the repo root are the source of truth; `--sync` copies them into `skills/make-a-useful-slop/resources/`.
根目录的 `.guardrails/` 和 `templates/` 是源头，`--sync` 把它们复制进技能的 `resources/`。

## Layout / 目录

| Path | What it is |
| :--- | :--- |
| `skills/make-a-useful-slop/` | The shared skill: `SKILL.md` (≤30 lines), `procedures/`, `profiles/`, `adapters/`, `tools/`, `resources/` |
| `.guardrails/`, `templates/` | Commit gate, `verify.sh`, comment guard, base lint configs, CI workflow template |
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
