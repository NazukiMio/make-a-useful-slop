---
name: lang-guardrail-forge
description: Use when code in a language outside Go, Python and TypeScript (Rust, Swift, C/C++, Java, shell) is staged or planned and no guardrail covers its extension.
---
# lang-guardrail-forge

## 步骤
1. 探测宿主工具链：Rust `cargo clippy`；C/C++ `clang-tidy` 或 `cppcheck`；Swift `swiftlint`；Java `checkstyle` 或 `errorprone`；Shell `shellcheck`。缺失则停止，向人类给出一行精确安装命令并等待批准。
2. 合成 4 层护栏，写入语言配置与 `.guardrails/lang-rules.sh`：
   - 零警告的编译器/类型检查；
   - 该语言注释语法在 `.guardrails/comment-guard.py` 中已注册（缺则补扩展名）；
   - 模块/导入边界规则，报错说明原因与替代模块；
   - unsafe/SAST 禁令（如 Rust `#![forbid(unsafe_code)]`）及该语言内联抑制指令禁令（`shellcheck disable`、`#[allow(`、`NOLINT`、`@SuppressWarnings` 等，须同步列入 `.guardrails/lib.sh` `SUPPRESS_RE`）。
3. `lang-rules.sh` 接口：`--covers EXT` 在该扩展名已覆盖时退出 0，否则非零；其余参数为文件列表，逐个检查并以非零退出表示违规。未覆盖的扩展名会被 `commit-gate.sh` 与 `verify.sh` 拒绝。
4. 强制 `/tmp` 红队自测：`mktemp -d` 沙盒内 3 个反例（对话式注释、越界导入/禁用 API、unsafe/抑制指令）必须 3 次非零退出，1 个正例（禁用词只出现在字符串字面量里的干净文件）必须零退出。不满足则修规则，保持探针不变。向编排者汇报各探针退出码。
5. 项目中段重封 `.guardrails/gate2.sha` 与 `manifest.sha256` 前须先获人类批准；通过后才把配置复制进工作区，并保留 `.guardrails/gate2-init.sha`（做法同 `guardrail-forger` 封存步骤）。
