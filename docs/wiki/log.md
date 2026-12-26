# Wiki Log

Append-only log of durable wiki updates (newest entry at the bottom).

## [2026-12-18] setup | Initialize docs/wiki/ starter pages (howto, architecture, decisions, gotchas) on refactor/v1.0-slim-harness
## [2026-12-18] decision | Complete v1.0 Slim Harness Batch 4–6 (UI physical floor split, Studio MCP pruning, maus_erosion.py, graduate.md, hard_verify_runner.py)
## [2026-12-18] decision | Sync Studio UI with v1.0 backend (drop retired debug/routing/backup UI, studio.html 433.1 KiB) and log pycache/maus-gate gotchas
## [2026-12-18] lint | Zone repository docs (archive 7 completed v0.8/v0.9 plans to docs/archive/spec/, split docs/research/ into audits/studies/papers/_external, add docs-map.md, refresh docs/INDEX.md)
## [2026-12-19] decision | Batch 6.6: restore narrowed portable profile export/import (overview + top-bar modal) and add on-demand redacted issue report in Studio settings
## [2026-12-19] decision | Batch 7.5: drop auto-learning (signals, watch, candidates, modes, promotion, nightly-propose); Studio 「我的偏好」 with manual principles; knobs inject only non-default values
## [2026-12-19] decision | Batch 8: Stop hook keeps only deterministic delivery/review checks (notify, no bounce); chat-phrase grants replaced by native ask or human-run `maus-gate grant`
## [2026-12-19] decision | Batch 9a: verify runs only declared checks (artifacts/brief.json proof + .maus/policy.json verify); language probes removed, report schema 0.6
## [2026-12-20] decision | Batch 9b: .maus/policy.json replaces .maus/profile (one-shot maus-gate migrate, no compat reader); protected list not added
## [2026-12-20] howto | Wiki: policy.json readers map, old-repo migrate steps, temp-index commits, three Batch 9b gotchas
## [2026-12-20] lint | Commit docs-tree zoning (archive v0.8/v0.9 plans, research subfolders, docs-map.md)
## [2026-12-20] decision | Batch 11: `maus-gate freeze`/`thaw` frozen verifiers, `artifacts/goal.json` run contract judged by `hard_verify_runner.py --goal`, Stop check silent during goal runs; seal kept
## [2026-12-24] decision | Batch 11.5: Reframe restates requests for the model itself, shows the user at most one line; when/depth knobs removed
## [2026-12-24] decision | v1.1 plan: scaffolding strength by measured model results, measure before cutting, Studio stays
## [2026-12-24] lint | One docs map (docs/INDEX.md), one archive (docs/research/); stale design, self-hosting and verification docs retired, live facts moved to howto.md
## [2026-12-24] howto | Ablation ruler: scripts/ablation.py + tests/ablation (6 groups, 12 cases), dry run and judge check cost nothing
## [2026-12-24] howto | Ablation ruler also drives Gemini through agy: separate signed-in home, in-workspace plugin, quota floor instead of a USD cap
## [2026-12-24] query | Gemini Helium pilot: 24/24 pass with and without the planning and review groups; cases must get harder before more runs
## [2026-12-24] decision | Studio overview is a delivery desk: check result with staleness, decisions, pinned issues (`artifacts/handover.json`); draft approve/archive moved to the canvas page
## [2026-12-24] decision | Gate keeps its promises: new `.env` files need a human grant, `verify` checks comments only since MAUS was adopted (all of them in a shallow clone), `reseal` needs a human terminal; tests use `tests/guardrail-selftest/as-human.py` for that
## [2026-12-24] decision | Text for people is a (zh, en) pair in `src/guardrails/messages.py`, picked by `lang` in prefs.json (unset = English). Add text there, never inline: `tests/guardrail-selftest/i18n.py` fails on hard-coded Chinese. Tests that assert Chinese must set `lang: zh`
## [2026-12-24] decision | Text the hooks inject for the model is English only (538 -> 459 tokens for a typical start, measured with Haiku). Two exceptions: the reply-language line is also said in the target language, and the MAUS偏好 keys stay because external memory already stores them
## [2026-12-24] decision | Studio is bilingual: write `tr('English {x}', { x })` in the UI and `say('English {x}', x=x)` in the server, then add the Chinese to `core/zh.js` (`@@word` tells apart two uses of one English text). Never name a local variable `tr`. `tests/guardrail-selftest/i18n.py` checks both sides
## [2026-12-24] decision | README opens with real gate and delivery-check output. `tests/guardrail-selftest/docs-links.py` (docs suite) checks links, zh/en pairs, that links stay in the reader's language, and that the quoted messages still exist: change a message, update both READMEs. `docs/human/README.zh-CN.md` is skipped, since only the user edits it
## [2026-12-25] decision | Studio shows a product score first (`track: prod`). `record_review_score` works out the total from eight answers with evidence (ease of use alone never means stop) (`_product_score`); non-passing engineering or visual rounds are stored below 6. A new procedure must be listed in `tests/ablation/groups.json`

## [2026-12-25] decision | Prompt audit gets a score and a Studio tab

`record_review_score` takes `track: prompt` with six answers (`prompt-check.md` section 1). It shares `_scored_answers` and `_answer_total` with the product score; add a new evidence-scored track there, plus `TRACK`, `QUESTION()` and `byAnswers()` in `app.js`. `refs` in `prompt-budget` now also checks "x.md section N" against real headings; the first audit found three such dead pointers.

## [2026-12-26] gotcha | First engineering audit: Python 3.9, lost records, text mistaken for commands

Fixed three blockers and five important findings; see gotchas 17-19. The command guard now ignores commit messages, quoted operators and here-document text, and matches gate scripts only when they are run (`tests/guardrail-selftest/command-guard.py`). The comment check reads the staged version, not the file on disk.

## [2026-12-26] gotcha | Prompt audit fixed and tried in fresh sessions

Contradictions found by reading and by trial runs are fixed; when a review is due is now defined only in the active profile. See gotcha 20 for how to run such trials.

## [2026-12-26] gotcha | 「直接做」会压过「先问」

给技能加「小活直接做、不启动 MAUS」后，诊所登记这类带隐私的小项目连续 3 次变成先做后问；在入口单独写明「碰登录、付款、他人隐私，先问再写代码」后 3 次都先问。放宽一条规则时，要拿最该拦的例子重试。技能文件互相引用成环，以前只有全量测试能抓到，现在 `--suite docs` 也查。

## [2026-12-26] decision | Results follow file content, not commits

See architecture.md, "What a result belongs to". Pitfalls: `git add -A` with an `:(exclude)` path fails when that path is also ignored; copying the index must keep its mtime or git misses quick same-size edits; working out the id inside Studio's save lock made parallel saves time out, so it runs before the lock.

## [2026-12-26] decision | Product audit scores only what was compared

`record_review_score` with `track: prod` takes `answers`, `compare`, `features`, `market`, `verdict` and `advice` (`_product_score`, `_clean_product`). A round may have `score: null`; every reader must handle it. Rounds without `product` are the old scale. Studio keeps the last 5 rounds per track, not 5 in all. Pitfall: in `run.sh`, `printf ... | grep -q` fails at random under `pipefail`; use `said`.

## [2026-12-26] decision | Prompt audit scores only real runs

`record_review_score` with `track: prompt` takes counts (`findings`, `ledger`, `runs`, `fires`, `followed`), and `_prompt_score` works out scores and verdicts; `prompt_structure_check.compare_runs` is the one test shared with `scripts/ablation.py`. Rounds without `prompt` are the old scale. Pitfalls: `say()`'s first argument is named `key`, so a message with a `{key}` placeholder raises TypeError; shared procedures may not name a client, so `claude plugin eval` is described in `adapters/claude.md`.
