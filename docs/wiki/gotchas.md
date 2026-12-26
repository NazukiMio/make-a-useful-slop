# Verified Repository Gotchas

1. **`prompt-check.py` scans `git ls-files`, not just the working tree**
   - *Symptom*: Running `rm <tracked-md-file>` and then `run.sh --suite docs` fails with `cannot be read ([Errno 2] No such file or directory)`.
   - *Fix*: Use `git rm` (or stage the deletion in git) before running `--suite docs`.

2. **Exact `HUMAN-ONLY` header required on tracked Markdown in `docs/research/`**
   - *Symptom*: `run.sh --suite docs` fails with `HUMAN-ONLY header missing` even if line 1 starts with `<!-- HUMAN-ONLY: ... -->`.
   - *Fix*: Line 1 must match the exact string `<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->`.

3. **Always run `scripts/install-skill.sh --sync` after editing `src/guardrails/` or `templates/`**
   - *Symptom*: `--suite docs` fails `resources sync check passes`, or plugin tests run stale scripts.
   - *Fix*: Run `bash scripts/install-skill.sh --sync` to mirror changes into `skills/make-a-useful-slop/resources/`.

4. **`docs/human/README.zh-CN.md` must not be edited directly**
   - *Fix*: Edit `docs/human/README.zh-CN.ai-draft.md` instead (maintainer curates the final Chinese README).

5. **Optional skill tool loading in `src/studio/maus_mcp_server.py`**
   - *Context*: `_load_skill_tool(..., optional=True)` returns `None` for retired tools instead of raising `FileNotFoundError` at import time. When pruning tools in `skills/make-a-useful-slop/tools/`, guard or remove their handlers in `maus_mcp_server.py` before running Studio tests.

6. **Two prompt-budget configs exist during self-testing**
   - *Context*: `--suite docs` runs `prompt-check.py` against both `.maus/prompt-budget` (local) and `tests/guardrail-selftest/prompt-budget` (tracked). Keep both updated when changing skill wiring rules. Skill text length is `aim` (a note only); `deny`/`need`/`refs` and user-doc `limit` lines still fail.

7. **Never leave `__pycache__` inside `scripts/*-plugin/hooks/`**
   - *Symptom*: Running `python3 -m py_compile` on plugin hook scripts creates `hooks/__pycache__/`, causing `codex-plugin.py` upgrade checks to fail (`custom or missing package files: hooks/__pycache__`).
   - *Fix*: Run Python checks with `-B` (`python3 -I -B`) or remove `scripts/*-plugin/hooks/__pycache__`.

8. **Manual `install-skill.sh` with a temp `MAUS_RUNTIME_HOME` overwrites `~/.local/bin/maus-gate`**
   - *Symptom*: If you test `install-skill.sh` manually with `MAUS_RUNTIME_HOME=$(mktemp -d)/rt` without isolating `HOME`, `~/.local/bin/maus-gate` points to the deleted temp dir and breaks subsequent `run.sh` commits.
   - *Fix*: Isolate `HOME` during manual installer tests, or point `~/.local/bin/maus-gate` back to `~/.local/share/maus/runtime/guardrails/maus-gate`.

9. **`maus-gate grant` refuses inside agent shells and plain subprocesses**
   - *Symptom*: `maus-gate grant config` exits 1 with "Run this yourself in a terminal" when run from an agent's Bash tool or from a test via `subprocess.run`.
   - *Fix*: That is by design (it needs stdin and stdout on a TTY). Tests drive it through `pty.fork()` (see the grant check in `tests/guardrail-selftest/run.sh`); plugin tests write `<git-common-dir>/maus-grants.json` directly. `maus-gate freeze`/`thaw` work the same way; tests call `src/guardrails/freeze.py` directly.

10. **`read` at end of input returns 1, even after filling the variable**
    - *Symptom*: After Batch 9b, almost every commit failed with `Invalid .maus/policy.json:` and an empty reason. `parse_policy` ended with `IFS= read -r POLICY_HR` on a here-doc whose last line was empty (no `high_risk`), so the function returned 1.
    - *Fix*: End such read chains with `|| true` and an explicit `return 0`.

11. **`printf … | python3 - <<'EOF'` loses the piped data**
    - *Symptom*: The script sees empty stdin; the here-doc *is* stdin, so the pipe is dropped.
    - *Fix*: Pass data as argv (`python3 - "$data" <<'EOF'`, read `sys.argv[1]`). Also avoid nesting a here-doc whose body contains a line equal to the outer delimiter.

12. **A new file in `src/guardrails/` breaks the migrate tests**
    - *Symptom*: The full suite fails `maus-gate migrate (rc=1)` with ".guardrails/ still holds files MAUS did not create".
    - *Fix*: The test copies the whole gate into a legacy `.guardrails/`; add the new file to `LEGACY_SCRIPTS` in `src/guardrails/maus-gate`.

13. **`local_file()` in `handoff_core.py` needs a resolved repo path**
    - *Symptom*: A check that reads `artifacts/*.json` returns False in tests on macOS (`/var` vs `/private/var`) though the file exists.
    - *Fix*: `local_file` compares `path.resolve() == path`; call `Path(repo).resolve()` first.

14. **Procedures must not point at each other**
    - *Symptom*: The full suite fails `phase 3b-1 checks` with `verdict: tangled` and a `cycles` entry such as `onboarding.md ↔ upgrade.md`.
    - *Fix*: Keep references one-way; name the command (`maus-gate migrate`) instead of linking back to the procedure that links to you.

15. **A hook that gets no answer from git must not stay silent on commits**
   - *Context*: git calls in the hooks stop after 4 s. All three clients used to treat that as "no answer" and let `git commit --no-verify` through. Reproduced with a fake `git` that sleeps.
   - *Fix*: on `TimeoutExpired` each hook calls `policy.slow_git_decision`, which denies commits in guarded repos and asks for a retry; other commands pass. `guarded_without_git` finds the repo from files alone.
   - *Known limits*: a commit through a git alias, and a machine so slow that the client stops the hook itself (10 s in Claude), still get through.

16. **`printf ... | grep -q` can fail under `pipefail`**
   - *Context*: `grep -q` exits at the first match and `printf` may get SIGPIPE, so a correct result reads as a failure on a busy machine. Use `grep -q ... <<<"$OUT"` in new self-tests.

17. **macOS ships Python 3.9**
   - *Context*: INSTALL asks only for `python3`, and the macOS developer tools give 3.9.6. A nested-quote f-string stopped Studio, and `str | None` in an annotation made the gate refuse every commit with code.
   - *Fix*: shipped scripts stay on 3.9 syntax: `from __future__ import annotations`, `datetime.timezone.utc`. `tests/guardrail-selftest/old-python.py` runs them on the old Python; ruff checks with `--target-version py39`.

18. **MAUS's own records are not unfinished work**
   - *Context*: recording a review score wrote `.maus/review-history.json`, so the delivery check failed on a dirty tree, or on an old report once it was committed. This repo hid it, because its `.maus/` is not in git.
   - *Fix*: one list in three places: `RECORD_FILES` (`lib.sh`), `RECORDS` (`handoff_core.py`), `STUDIO_RECORDS` (`maus_mcp_server.py`). `same_work` lets a report stand when only those files changed.

19. **Saving in Studio is read, change, write**
   - *Context*: parallel chats lost records, and a file that could not be parsed was replaced by an empty one.
   - *Fix*: a tool that saves goes into `SAVING_TOOLS` (one lock for all MAUS processes). `_atomic_write_text` refuses to replace damaged JSON; opening Studio leaves such a file alone.

20. **A trial session that cannot read the skill proves nothing**
   - *Context*: `claude -p --plugin-dir <plugin>` in a throwaway project still produced good answers, but every read of `procedures/` had been denied, so the text under test was never used.
   - *Fix*: pass `--add-dir=<plugin folder>` too, build the plugin with `HOME`, `XDG_CONFIG_HOME`, `MAUS_RUNTIME_HOME`, `MAUS_BIN_DIR` and `MAUS_CONFIG_DIR` pointing at a temp folder, and check `permission_denials` in the result before judging. Run the same task twice: one run hid that the review trigger was worded two ways.
