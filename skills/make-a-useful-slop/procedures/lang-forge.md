# lang-forge

Generate `.guardrails/lang-rules.sh` when `standard` / `strict` stages a language outside Go, Python, or TypeScript (Rust, Swift, C/C++, Java, Shell, SQL, Ruby, etc.) without rules yet.

## Steps
1. Probe host toolchains: Rust `cargo clippy`; C/C++ `clang-tidy` or `cppcheck`; Swift `swiftlint`; Java `checkstyle` or `errorprone`; Shell `shellcheck`. If missing, stop and give a 1-line install command for approval.
2. Write language config and `.guardrails/lang-rules.sh` covering 4 layers:
   - Zero-warning compiler/type check;
   - Comment syntax registered in `.guardrails/comment-guard.py`;
   - Module/import boundary rules with ban reason and replacement module in error messages;
   - Unsafe/SAST ban and inline suppression ban (also add to `SUPPRESS_RE` in `.guardrails/lib.sh`).
3. Interface for `lang-rules.sh`: `--covers EXT` exits 0 if covered else non-zero; remaining args are file paths, exiting non-zero on findings.
4. Self-test in `mktemp -d`: 3 negative cases (narration/TODO comment, boundary violation, unsafe/suppression) all fail non-zero; 1 clean case exits 0.
5. If the repo is sealed (`.guardrails/manifest.sha256` exists or `strict`), run `.guardrails/reseal.sh --dry-run` (show changes) then `.guardrails/reseal.sh` (human approves once; commits via gate, preserves `gate2-init.sha`, never `--no-verify`).
