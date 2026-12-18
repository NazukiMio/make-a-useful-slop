# Verified Repository Gotchas

1. **`prompt-check.py` scans `git ls-files`, not just the working tree**
   - *Symptom*: Running `rm <tracked-md-file>` and then `run.sh --suite docs` fails with `cannot be read ([Errno 2] No such file or directory)`.
   - *Fix*: Use `git rm` (or stage the deletion in git) before running `--suite docs`.

2. **Exact `HUMAN-ONLY` header required in `docs/research/`, `docs/audit/`, `docs/archive/`**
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
   - *Context*: `--suite docs` runs `prompt-check.py` against both `.maus/prompt-budget` (local) and `tests/guardrail-selftest/prompt-budget` (tracked). Keep both updated when changing skill wiring rules.
