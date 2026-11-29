# lang-forge

用于 `standard` / `strict` 下暂存 Go、Python、TypeScript 以外的语言（Rust、Swift、C/C++、Java、Shell、SQL、Ruby 等）且尚未接入规则时，按四层检查生成 `.guardrails/lang-rules.sh`。

## 步骤
1. 探测宿主工具链：Rust `cargo clippy`；C/C++ `clang-tidy` 或 `cppcheck`；Swift `swiftlint`；Java `checkstyle` 或 `errorprone`；Shell `shellcheck`；缺失则停下来给一行安装命令待批。
2. 写入语言配置与 `.guardrails/lang-rules.sh`，覆盖四层检查：
   - 零警告的编译器/类型检查；
   - 该语言注释语法已在 `.guardrails/comment-guard.py` 注册；
   - 模块/导入边界规则，报错写清原因与替代模块；
   - unsafe/SAST 禁令与内联抑制指令禁令（同步列入 `.guardrails/lib.sh` `SUPPRESS_RE`）。
3. `lang-rules.sh` 接口：`--covers EXT` 已覆盖退出 0 否则非零；其余参数为文件列表，违规退出非零。
4. `/tmp` 自测（用 shell 写 `mktemp -d`）：3 个反例（对话/逃生舱注释、越界导入、unsafe/抑制指令）全非零，1 个干净正例零退出。
5. 若目标仓门禁设置已锁定（存在 `.guardrails/manifest.sha256` 或 `strict`），运行 `.guardrails/reseal.sh`（先 `--dry-run` 把变动文件列给用户，再正式运行，用户点一次同意；它会经门禁自动提交改动与锁定记录，不用 `--no-verify`），它会保留 `gate2-init.sha`。
