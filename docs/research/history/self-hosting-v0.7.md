<!-- HUMAN-ONLY: DO NOT LOAD INTO AGENT CONTEXT -->
# Iterating on MakeAUsefulSlop with an Installed Snapshot (v0.7.1)

[README](../../README.md) · [Quick Start](../../START.md) · **Self-Hosting (EN)** | [中文维护指南](self-hosting.zh-CN.md) · [Prior Test Report](../archive/test-report.md)

Use this workflow when improving MakeAUsefulSlop (`v(N+1)`) **with an already installed global release (`v(N)`)** acting as the outside judge. Keeping the installed copy frozen avoids self-editing blind spots without needing git worktrees.

---

## 1. Why the Installed Copy Must Stay Separate

Editing a skill with the live copy it is currently reading causes two practical failures:
1. `SKILL.md` forbids editing `.maus/` (except `.maus/preferences.json`), `.github/workflows/`, or linter configs. Keeping the judge scripts frozen inside the installed global plugin (`src/guardrails/` here is plain product source code under test) removes any self-editing collision.
2. If you symlink (`--link`) your global skill back to the repo, the agent edits its own instructions mid-task and loses any objective baseline.

---

## 2. Setup: Frozen `v(N)` Global Copy -> Candidate Branch `v(N+1)`

```bash
# 1. From a verified commit v(N), install a normal copy (do NOT pass --link)
bash scripts/install-skill.sh --target antigravity   # or --target claude / --target codex

# 2. Create a working branch in MakeAUsefulSlop for v(N+1)
git checkout -b iter/<topic>
```

Open a new session in the main MakeAUsefulSlop directory (`iter/<topic>`), invoke the globally installed `make-a-useful-slop` (`v(N)`), and treat `src/guardrails/`, `templates/`, `skills/`, and `scripts/` here as **product source code under test**. Because judge scripts live in the frozen `v(N)` plugin and repo config lives in `.maus/`, MakeAUsefulSlop itself can run `/maus-onboarding` cleanly without polluting packaged assets.

---

## 3. Rules to Keep Changes Honest

1. **Do not edit the global `v(N)` folder mid-run**: all edits stay on `iter/<topic>`.
2. **Ground every change in real friction**: only add or tighten rules for bugs, UX friction, over-engineering, or bypasses you actually reproduced (`[CUT]` speculative rules; park deferred ideas into cold-storage `docs/spec/deferred.md` without loading them back unless asked).
3. **Evidence first, cross-model review second**: review real test/CLI/UI outputs and bypass repros before inspecting large source diffs (never let fake in-memory mocks pass as E2E proof — disclose missing runtime/browser tools honestly); never waive real safety, math, auth, masking, or runtime defects as Low/Info.
4. **Respect human-protected docs & cross-client checks**: never modify human-protected docs containing an explicit edit-lock notice (such as `docs/human/README.zh-CN.md`; stage proposed changes in a draft copy for human review), and have another client or model family run a quick review or real task check before replacing global `v(N)`.
5. **Release gate**: promote `v(N+1)` to global `v(N)` only when:
   - `bash scripts/install-skill.sh --check-sync` exits `0` (0 diff);
   - `bash tests/guardrail-selftest/run.sh` passes all 130+ schema 0.5 checks (`0 skip` in CI with `TS_DEPS_DIR`);
   - line budgets still hold (`SKILL.md <=25L`; `profiles/`, `procedures/`, `adapters/ <=35L`);
   - you merge `iter/<topic>` and re-run `bash scripts/install-skill.sh --target <client>`.

---

## 4. What to Track Across Versions

| Metric | How to Check | Goal |
| :--- | :--- | :--- |
| **Real bugs / slop eliminated** | Concrete defects or fake features caught in real A/B builds | Measurably higher than unguarded runs |
| **False positives** | Clean docs, CJK strings, heredocs, or normal UI work blocked in error | `0` |
| **Honest runtime disclosure** | Missing browser/DB dependencies explicitly flagged instead of hidden behind fake mocks | `100%` disclosed (`NEEDS_DECISION` when untested) |
| **Token ROI & over-refinement** | Extra verification tokens vs bug/UX improvement (watch for over-thinking making simple tasks worse) | Positive net value; <= 2 review rounds |
| **Loaded prompt size** | `SKILL.md` + one `profile` + one `adapter` line/token count | Lean (`<=25L` / `<=35L` per file) |

---

## 5. Copy-Paste Starter Prompt

Open a fresh chat in MakeAUsefulSlop on branch `iter/<topic>` and send:

> Use your globally installed `make-a-useful-slop` skill (`v(N)`) to help improve this MakeAUsefulSlop repo (`v(N+1)`). **Do NOT edit the globally installed skill files or overwrite human-locked docs without approval.** Treat `src/guardrails/`, `templates/`, `skills/`, and `scripts/` here as normal product source code under test.
>
> Follow `procedures/product-critique.md` first (send a short 3–5 question intake quiz if requirements are ambiguous, run 5-part critique, and stop at Gate 1 before multi-file changes) and `[CUT]` any speculative rule that lacks a real reproduced problem or UX friction. Verify with `bash scripts/install-skill.sh --sync`, `bash tests/guardrail-selftest/run.sh`, and a fresh read-only `slop-audit` (runtime evidence first, no fake in-memory mocks; add `security-check` if touching `src/guardrails/` security).
>
> Real friction / issue for this round: `<paste the real bug, UX issue, or benchmark finding>`.
