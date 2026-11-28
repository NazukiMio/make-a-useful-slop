# bootstrap
1. 套餐取自 `onboarding.md` 定档结果（未定档先走它，不在此重复询问）；仅当项目涉及鉴权、资金或隐私数据时询问可选 `high_risk_paths`（如 `internal/auth/**,internal/billing/**`，须为仓库相对路径，勿带 `./`、`..` 或尾斜杠）。
2. 定位资产 `$SRC`：优先使用当前技能目录内的 `resources/`；纯 Markdown 模式无 `resources/` 时读取 `$MAKEAUSEFULSLOP_HOME`（未设则询问源仓路径）。
3. 复制或写配置前，在目标工作树根目录运行以下只读检查，将标准输出保存为 `hook_mode`。用 `git rev-parse --git-path hooks/pre-commit` 定位现有入口；检查失败时先查明原因。

```sh
set -eu
hooks=$(git rev-parse --path-format=absolute --git-path hooks)
if git config --get core.hooksPath >/dev/null; then
  echo keep
else
  [ "$?" -eq 1 ] || exit 1
  for hook in "$hooks"/*; do
    case "$hook" in *.sample) continue ;; esac
    if [ -f "$hook" ] && [ -x "$hook" ]; then echo keep; exit 0; fi
  done
  echo default
fi
```

4. 从 `$SRC/.guardrails/`、`$SRC/templates/.gitleaks.toml` 补齐对应目标文件。复用已有配置和锁定记录，保留团队入口及链接；遇同名不同内容先核对用途。按已选套餐初始化缺失的 `.guardrails/profile`（`preset=medium|heavy`；用户增减过模块时加一行完整的 `modules=a,b,...`；可选 `high_risk_paths`；不写行内注释；订了 `prompt` 时按 `prompt-check.md` 第一节写 `.guardrails/prompt-budget`），在 `.gitignore` 追加一次 `artifacts/`。确保新复制的门禁脚本可执行。
5. 仅在可启用默认入口时设置本仓路径：

```sh
if [ "${hook_mode:?}" = default ] && [ ! -L .guardrails/pre-commit ] && [ -x .guardrails/pre-commit ] && cmp -s "$SRC/.guardrails/pre-commit" .guardrails/pre-commit; then
  git config --local core.hooksPath .guardrails
fi
```

   - 其余情况保留原路径及全部 hooks。已有入口已调用本门禁时复用；否则标明「MAUS 提交门禁尚未接入」，指出在该仓现有 pre-commit 的成功路径或管理器配置中调用 `"$(git rev-parse --show-toplevel)/.guardrails/commit-gate.sh"` 并传递失败状态的位置。保留团队检查的执行顺序与失败状态，共享 hooks 仅对当前仓接入。
   - 用下一次已授权的真实提交核对门禁确实执行；在临时仓用失败提交核对拦截。验证前报告接入待验证。重复初始化沿用已验证且未变的入口。跑 `.guardrails/commit-gate.sh --doctor` 检查依赖；轻量 standard 下 gitleaks 缺失仅提示，strict 或设高危路径时给出安装命令待批。
6. 仅当严格套餐或设了 `high_risk_paths` 且需第一次锁定门禁设置时，运行 `.guardrails/reseal.sh`（先 `--dry-run` 把变动文件列给用户，再正式运行，用户点一次同意；它会经门禁自动提交改动与锁定记录，不用 `--no-verify`），并询问是否复制验证工作流与开启 `CODEOWNERS`（提问节奏为 `brief` 时推到第一次交付再问）。
7. 新项目/新特性进入 `procedures/product-critique.md`；已接入的 `standard` 局部小修走档位里的小修流程。
8. 升级：`.guardrails/VERSION` 旧于 `$SRC`（缺失即旧）时，用 `$SRC/.guardrails/` 覆盖门禁脚本并保留 `profile`、`approved-suppressions.txt`、`prompt-budget` 与锁定记录（`gate2.sha` 等），strict 或门禁已锁定的仓运行 `.guardrails/reseal.sh`（先 `--dry-run` 把变动文件列给用户，再正式运行，用户点一次同意；它会经门禁自动提交改动与锁定记录，不用 `--no-verify`），再跑 `verify.sh`。
9. 撤销接入仅在用户明确要求时运行 `.guardrails/uninstall.sh`（先 `--dry-run` 给用户看；有未提交文件时它会拒绝，`--force` 须用户点头），不提交。
