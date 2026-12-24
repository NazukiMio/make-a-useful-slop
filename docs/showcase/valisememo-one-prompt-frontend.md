# Case review: building ValiseMemo's local web console from one sentence with MakeAUsefulSlop

**English** · [中文](valisememo-one-prompt-frontend.zh-CN.md)

> Reviewed: `2026-12-03` · Target project: `ValiseMemo` (a local long-term memory layer for AI tools) · Plugin setup: `MakeAUsefulSlop v0.7.1`, Standard package (requirements check, delivery check, independent review, full security checklist, prompt budget) · Models: `Gemini 4 Neon (High)` + `Gemini 4 Hydrogen (High / xHigh)` · Total time: **55 min 42 s** (`22:35:39Z` – `23:31:21Z`, not counting 1 min 12 s of status questions before the task or the `/compact` afterwards)

This is a review of one real "one-sentence" build, checked against the chat log, the model usage and the Git history. Every claim is marked as **measured** (from logs, code and verification reports), **estimated** (from official API prices or an engineering baseline) or **inferred**. The losses are listed too.

## Key results

| Topic | Result | Basis |
| :--- | :--- | :--- |
| **What the human typed** | **One request (about 85 Chinese characters) + one round of three multiple-choice questions (all recommended options, 3 min 24 s)** | **Measured**: for the next 50 min 58 s there were no added requirements, no corrections and no hand debugging |
| **What it felt like** | Mostly away from the keyboard; came back a few times to approve commands outside the sandbox (one `git commit` waited about 6 minutes) | **Measured**: 43 commands outside the sandbox (19 in the main session, 24 in review) |
| **Code and checks** | Branch merged back to local `main`; phase one of `valise ui` added with no new outside dependencies (2 commits: `8d2e46a` + `00e0aa4`); 1,141 automated tests passed, 199 commits scanned with 0 leaked secrets, real-browser check at `1280×800` passed | **Measured**: 4 core source and test files added, including security and Chinese-text regression tests |
| **Quality gained over not using MAUS** | After all unit tests and the browser check of the first version were green, the independent read-only review still found **5 reproducible blocking defects** (2 of them high-risk security holes) + **1 dead end where F5 led to a 403** + **4 usability or concurrency risks**. All were fixed and passed a second, incremental review | **Measured**: each with reproducible HTTP or Chrome evidence |
| **Total tokens** | 173 model calls: **2.726 million** uncached input, **36.20 million** cache reads (93.0% hit rate), **273 thousand** output | **Measured**: at equivalent API cost, **2.10×** the first version alone (`$4.68`) |
| **Saved by model routing** | The 173 calls come to **`$9.81`** at standard paid Gemini Developer API prices; running all of them on the main choice, `Gemini 4 Neon (High)`, would cost **`$17.70`**. Routing saved **`$7.89` (44.6%)** | **Estimated**: measured tokens × official Gemini 4 list prices of December 2026 |

---

## 1. What kind of build was this?

`ValiseMemo` is a personal long-term memory layer that runs locally (SQLite storage, for two hosts: Claude Code and Hermes). Until then, changing the privacy mode, configuring the compile or embedding models, viewing the timeline or managing memories mostly meant the command line and hand-editing `valise.json` / `config.yaml`. The only web page was a read-only audit board (`valise inspect web`).

The human sent one request in plain Chinese (about 85 characters). Translated:

> "I think we should merge back to main first, and then do a usability update: front-end work, so users can easily adjust settings and do things like 'migrating old memories', 'turning the embedding model on or off and choosing it' and 'privacy level', and also better manage the timeline, the dashboard, memories, and installation for different hosts."

This is not "write a few static HTML pages". Turning a read-only board into a writable control center on your own machine is hard because of the state and security boundaries behind it:

1. **Close the experiment branch first**: fast-forward `exp/locomo-shortfalls` back into local `main` without conflicts (nothing pushed).
2. **A full-stack control center with no outside dependencies (`valise ui`)**: built on Node.js 24's own `http` + `sqlite` + `crypto`, with no React, Vite or Docker build chain. Four main tabs:
   - **Overview and health**: `doctor` checks with suggested fixes, live degradation status, a preview of the standing profile and care areas, recent injections and the token ledger;
   - **Settings and models**: one-click `warm` / `careful` / `light` presets, privacy and forgetting modes, `compile` routing with a local/cloud statement (plain-text keys must never be saved), the timeline extraction switch, local embedding and rerank model settings;
   - **Memories and timeline**: server-side search, filters and paging, editing of Chinese entries and timeline dates, approval of candidates, forget-to-notebook with one-click undo, two-step permanent deletion protected against replay, full editing of `schedule.md`;
   - **Hosts**: Claude Code status and timing statistics; for Hermes, setup of an isolated trial folder, config editing, switching `shadow` / `active` and rebinding the entry point.
3. **Hard security lines for a writable local service**: listen on `127.0.0.1` only; check `Host` / `Origin` / `Sec-Fetch-Site` against cross-site forgery on the machine; require an auth header on `/api/*`; limit request bodies to 128 KB with a strict CSP; write every config file atomically with mode `0600`.

**Actual code changes (measured)**:

- First version, commit `8d2e46a` (11 files, including `packages/core/src/control/console-api.ts`, `console-server.ts`, `console-ui.ts`, `cli.ts`, `packages/core/test/control/console.test.ts`): `+4,138 / -6` lines;
- Second-round fixes after the independent review, commit `00e0aa4` (6 files, including `schedule/file.ts` and `item-read-paths.test.ts`): `+820 / -175` lines;
- Final state: `tsc --noEmit` passed in all 3 workspaces; **1,141 automated tests passed** (Claude Code `8`, Core `1,113` + `10` known skips, Hermes JS `8` + Python `12`); `gitleaks` found 0 leaks in 199 commits; the end-to-end run in real Chrome at `1280×800` passed.

---

## 2. What did MAUS improve over not using it?

Seen as three lines of defense, the real difference was not speed. MAUS **cut the scope correctly before any code was written, and caught the hidden problems before delivery**.

### 2.1 Before coding: 3 questions stopped scope growth and over-engineering (measured)

The request packed 7 wishes into one sentence. MAUS did not start coding. It ran the requirements check and asked only 3 multiple-choice questions:

- **Phasing cut the rare, risky parts**: the visual wizards for one-time migration of old memories (`migrate`) and conflict review (`intake`) moved to phase two and were noted in `docs/spec/deferred.md`, so daily settings and memory management came first;
- **No heavy front-end build chain**: extend the existing zero-dependency Node service on `127.0.0.1`, add 0 third-party runtime dependencies, and let users open it right after installing;
- **Acceptance and security lines first**: "someone who has never seen the command line completes the main flow with one command" and "the server must refuse forged cross-site writes".

### 2.2 During the build and the light browser check: 4 common defects removed (measured)

- Unit tests exposed, and the agent fixed: **a wrong `p95_ms` percentile** (`Math.floor` returned the minimum for small samples) and **a conflict with the database limit on importance** (the database allows only `1–4`, while the page and API offered `1–5`, so saving returned HTTP 500).
- The light browser check (`Gemini 4 Hydrogen (High)` driving a real browser at `1280×800`) found, and the agent fixed: **a toast covering the save button at the bottom right**, and **Chinese notes left in dropdowns after switching to English**.

### 2.3 The turning point: the independent read-only review found 5 blocking defects and 1 product trade-off (measured)

The fact that best shows what MAUS adds: **after `tsc`, 1,112 unit tests and the secret scan had all passed, and the browser check sent out by the main session had reported "all PASS"**, a read-only reviewer with no shared context (`maus-reviewer`, running on `Gemini 4 Hydrogen (xHigh)`) tested the first version with real Chrome and destructive scripts, and still found **5 reliably reproducible blocking defects**:

1. **[High-risk security] Multi-line YAML injection through the Hermes `cli` field**: the server did not check `typeof patch.cli === 'boolean'`. Sending `"true\n  store: /tmp/evil-hijack.db"` to `/api/hosts/hermes/update` returned HTTP 200 and wrote a malicious `store:` line into `config.yaml`, which could redirect the memory database.
2. **[High-risk security] The check for pasted API keys could be bypassed**: the regex caught only 4 prefixes, `sk-` / `ghp_` / `AIza` / `xox`. Real key shapes with underscores or all capitals (`hf_...`, `gho_...`, `AKIA...`) got HTTP 200, were written in plain text to `valise.json` and were sent back to the page.
3. **[Breaks with continued use] Results cut off at 250 rows across layers**: the server reused the read-only board's `LIMIT 250` query. With 251 memories plus 1 timeline entry, older memories could not be found (such as an early note about an allergy), and the "Timeline and schedule" tab showed nothing at all.
4. **[Data integrity] Timeline dates could be cleared to `NULL`**: after clearing the start and end dates in the edit dialog, the server set `occurs_from_ts` to `NULL`. That broke a core invariant, and `scanAgenda` silently skipped the entry forever.
5. **[Core editing incomplete] `schedule.md` entries could be added but not changed or deleted**: a wrong time could not be corrected, submitting again for the same day returned `409 Conflict`, and format errors in the file were not shown on the page.

The reviewer also found **1 real dead end that needed an architecture decision**: for security, the first version removed `?token=` from the address bar right after opening. When a user then pressed `F5` or `Cmd+R` out of habit, the browser sent `GET /` without a token and hit a bare `403 Forbidden`. The planning model, `Gemini 4 Neon (High)`, then designed an HTML shell with no sensitive data + recovery from `sessionStorage` + an unlock page for the token. Security stayed the same and refreshing worked.

**4 smaller risks** were fixed along the way: the toast moved to its own `#toast-root` container (before, a full redraw after 3.5 seconds interrupted Chinese input), the exact invalid field got a red outline, memory edits now send the optimistic lock `version`, and turning off automatic tidying no longer writes redundant keys to `valise.json`.

### 2.4 Estimated difference from not using MAUS

| Topic | One sentence without MAUS (**estimated**) | This run with the MAUS Standard package (**measured**) |
| :--- | :--- | :--- |
| **Scope and stack** | Probably builds `migrate` too, or sets up a front-end build chain; complexity and possible bugs double | Split into two phases, no outside build dependencies, main flow made solid first |
| **Security boundary** | Even when asked for CSRF protection, very likely misses multi-line YAML injection and less common key prefixes such as `hf_` / `AKIA` | The independent security check found them with real injection scripts; they were closed and added to the regression tests |
| **Continued use** | Fine on day one with 3–5 test entries; fails in week two with more than 250 memories, on F5, or after a wrong schedule entry | 251 entries and wrong actions were simulated before delivery; all 5 blocking problems were cleared |
| **Chinese text and input methods** | Often only the English happy path is tested; a toast redraw stealing input focus is very hard to see in unit tests | Chinese allergy and schedule entries were tested in the first round; the review caught the toast stealing focus and it was fixed |
| **Later rework** | High: the human hits the problems after launch, takes screenshots and goes through 1–2 more rounds | Low: the second incremental review returned `PASS`, leaving one small flaw with a hand-made request using a non-numeric `limit` |

---

## 3. How many more tokens, and where did they go?

These numbers cover the whole front-end build (main session `Step 43–376` + the browser-check subagent + two rounds of the review subagent). One status question at the start (8 calls: 144,896 uncached input, 293,694 cache reads, 7,624 output) and the `/compact` after delivery (1 call: 495,237 input, 4,324 output) are left out.

### 3.1 Measured tokens and API cost in ten stages

| Stage | Model and reasoning level | Calls | Uncached input | Cache reads | Output | Equivalent API cost |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: |
| 1. Requirements check and direction | `Gemini 4 Neon (High)` | 4 | 18,731 | 366,945 | 4,818 | `$0.18` |
| 2. Architecture research and detailed plan | `Gemini 4 Neon (High)` | 11 | 65,494 | 1,521,773 | 17,979 | `$0.69` |
| 3. First version: code and unit tests | `Gemini 4 Hydrogen (High)` | 31 | 609,390 | 7,102,189 | 74,610 | `$2.01` |
| 4. Mid-way plan check (including iCloud conflicts) | `Gemini 4 Neon (High)` | 2 | 165,986 | 491,181 | 2,943 | `$0.62` |
| 5. Test fixes, full verification, first commit | `Gemini 4 Hydrogen (High)` | 25 | 418,751 | 8,145,368 | 16,612 | `$1.36` |
| 6. Real-browser check (subagent) | `Gemini 4 Hydrogen (High)` | 18 | 69,714 | 685,129 | 11,776 | `$0.24` |
| 7. Independent read-only review, round 1 (subagent) | `Gemini 4 Hydrogen (xHigh)` | 47 | 318,243 | 4,897,998 | 75,057 | `$1.41` |
| 8. Taking in the review and planning the fixes | `Hydrogen (High)` 1 + `Neon (High)` 2 | 3 | 440,064 | 721,467 | 10,171 | `$1.00` |
| 9. Second-round fixes, regression, commit and delivery | `Gemini 4 Hydrogen (High)` | 23 | 555,256 | 9,421,575 | 43,314 | `$1.86` |
| 10. Independent read-only review, round 2 (subagent) | `Gemini 4 Hydrogen (xHigh)` | 9 | 64,749 | 2,846,518 | 15,694 | `$0.43` |
| **Total (measured)** | **Whole run** | **173** | **2,726,378** | **36,200,143** | **272,974** | **`$9.81`** |

> Note: of the `$1.00` in stage 8, the executing model's report took `$0.58` and the final second-round plan `$0.42`. Items are rounded to the cent; the total is rounded from exact values.

### 3.2 How much extra was that? (measured split + estimated baseline)

Split the 10 stages into "just finish one version" (stages 2–5) and "quality checks and fixes added by MAUS" (stages 1 and 6–10):

- **The first version itself (stages 2–5, measured)**: `69` calls, `1,259,621` uncached input (46.2%), `17,260,511` cache reads (47.7%), `112,144` output (41.1%); **`$4.68`** at official API prices (`$8.05` if all on `Gemini 4 Neon`).
- **MAUS additions + fixes (stages 1 and 6–10, measured)**: `104` calls, `1,466,757` uncached input (53.8%), `18,939,632` cache reads (52.3%), `160,830` output (58.9%); **`$5.13`** at official API prices (requirements check `$0.18`, browser check `$0.24`, both review rounds together **`$1.84`**, second-round planning and fixes `$2.86`).
- **Overall multiple**: taking "write the first version without MAUS and never rework it" as the baseline (**estimated** at 42%–48% of this run's cost), **MAUS with two review rounds and the fixes cost about 2.1–2.5× in total tokens and equivalent API spend** (the exact cost ratio is `$9.81 / $4.68 = 2.10×`). This matches the "about 2–3× for a new feature with the Standard package" in this repository's docs.
- **Counting rework (inferred)**: if the version with those 5 blocking problems had shipped and the human had then gone through 1–2 rounds of rework, that would often cost another 0.6–1.4× of the first version. The final total would land at **1.6–2.4×**, not far from the total with MAUS.

### 3.3 Losses: 6 cache-miss spikes cost an extra `$2.74` (27.9% of the total, measured)

The log shows one very concrete loss: **64.5% of all uncached input (1,758,492 / 2,726,378) came from 6 cache misses**, which cost **`$2.74`** more than cache hits would have (from the price gap between input and cache reads):

1. **Rebuilding context when switching between planning and executing models (2 times, 330 thousand input in total, `$0.71` extra)**: `Step 105`, switching to the executing model (`+$0.24`), and `Step 204`, switching back to check the plan (`+$0.47`).
2. **A false stop by the MAUS delivery hook (1 time, 272 thousand input, `$0.39` extra)**: at `Step 182` the executing model said it was running the full tests and would continue once the results were in. The MAUS Stop hook took that for a delivery, stopped it, and the context was read again.
3. **The main session's cache expired while waiting for background tests and subagents (3 times, 1.156 million input in total, `$1.65` extra)**: `Step 264` after the browser subagent (`+$0.48`), `Step 282` after 13 minutes of review round 1 (`+$0.53`), `Step 369` after the full tests and the commit (`+$0.64`).

Without this `$2.74`, the net useful cost of the run was about **`$7.07`**.

---

## 4. How much did model routing really save?

Credit first: **the savings came from two layers together, the host's own split between a planning and an executing model, and MAUS's leveled subagents with incremental reuse.** The host's part is not counted as a MAUS feature.

### 4.1 Official Gemini Developer API prices (December 2026, standard paid tier, one 1M window)

| Model | Uncached input ($/1M) | Cache reads ($/1M) | Output incl. thinking ($/1M) | Role in this run |
| :--- | ---: | ---: | ---: | :--- |
| **`Gemini 4 Neon`** | `$3.00` | `$0.15` | `$15.00` | Planning, requirements check, mid-way check and final second-round architecture in the main session (`High`) |
| **`Gemini 4 Hydrogen`** | `$1.50` | `$0.075` | `$7.50` | Execution and fixes in the main session (`High`), real-browser check (`High`), independent read-only review (`xHigh`) |

*(For comparison, at the flagship `Gemini 4 Carbon`'s standard paid prices of `$4.00 / $0.20 / $20.00`, the same tokens would cost `$23.61`. This review uses `Gemini 4 Neon`, the model actually chosen for the main session, as the baseline without routing.)*

### 4.2 Measured use and cost by model and role

| Model and role | Calls | Uncached input | Cache reads | Output | Actual API cost | If all on `Neon` | Saved by routing (share) |
| :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **`Gemini 4 Neon (High)`** · host, planning | 19 (11.0%) | 317,544 | 3,101,366 | 33,383 | `$1.92` (19.6%) | `$1.92` | `$0.00` |
| **`Gemini 4 Hydrogen (High)`** · host, execution | 80 (46.2%) | 1,956,128 | 24,669,132 | 137,064 | `$5.81` (59.2%) | `$11.62` | **`$5.81`** (73.6%) |
| **`Gemini 4 Hydrogen (High)`** · browser-check subagent | 18 (10.4%) | 69,714 | 685,129 | 11,776 | `$0.24` (2.5%) | `$0.49` | **`$0.24`** (3.1%) |
| **`Gemini 4 Hydrogen (xHigh)`** · independent read-only reviewer | 56 (32.4%) | 382,992 | 7,744,516 | 90,751 | `$1.84` (18.7%) | `$3.67` | **`$1.84`** (23.3%) |
| **Total (measured tokens × official prices)** | **173 (100%)** | **2,726,378** | **36,200,143** | **272,974** | **`$9.81` (100%)** | **`$17.70`** | **`$7.89` (44.6%)** |

### 4.3 Three findings on cost (measured)

1. **`$7.89` saved overall (44.6%)**: at official Gemini Developer API prices, the run cost the equivalent of **`$9.81`**, nearly half off compared with all 173 calls on `Gemini 4 Neon (High)` (`$17.70`). Against `Gemini 4 Carbon` for everything (`$23.61`) it saved `$13.79` / 58.4%.
2. **The largest part came from the host's planning/execution split (`$5.81`, 73.6% of the savings)**: writing code and running tests took 80 calls with an average context of **333 thousand tokens** each. The host ran this heavy work on `Gemini 4 Hydrogen (High)` at half the price.
3. **MAUS's own savings came from routing the reviews and from the incremental second round**:
   - the real-browser check asked for a light level and ran 18 steps on `Gemini 4 Hydrogen (High)` for only **`$0.24`**;
   - the independent review asked for a high level, and the host routed it to **`Gemini 4 Hydrogen (xHigh)`**. It found 5 blocking defects with real Chrome and scripts, and kept all 56 review calls at **`$1.84`** (saving **`$1.84`** compared with `Neon`);
   - most of all, **round 2 reused the same review session**: only the incremental diff was sent, with no cold start that rereads the repository. Round 2 reached a **97.8%** cache hit rate (2.847 million cache reads vs 65 thousand new input), and its cost fell from **`$1.41`** in round 1 to **`$0.43`** (**30.4%** of round 1).

---

## 5. How much human effort did the loop save?

### 5.1 Timeline of the measured 55 min 42 s

- `22:35:39Z`: the human sent one request (about 85 characters).
- `22:36:13Z – 22:40:23Z` (**3 min 24 s**): the human read the requirements check and 2 main risk notes, and answered 3 multiple-choice questions (all recommended options).
- `22:40:23Z – 23:31:21Z` (**50 min 58 s**): **no added requirements, no hand-written bug reports, no reading code to find faults**. What the loop handled by itself:
  - the merge met 73 conflict copies named `* 2.*` created by iCloud, which made the repository's invariant tests fail → the AI compared each one byte by byte, confirmed nothing would be lost, and cleaned them up;
  - the first tests found the wrong `p95_ms` and the 500 from the database's `importance` limit → the AI located and fixed both;
  - the browser subagent found the toast covering a button and leftover Chinese text → the main session fixed and committed;
  - the independent review found 5 security and usability blockers and the 403 on F5 → planning and execution changed the architecture and tests on their own and passed review round 2.

### 5.2 What the human really had to do (clicks included)

There was no need to think up prompts or read code, but this was not "zero clicks". Because `node`/`npm` on this machine are installed outside the sandbox's default paths and Git's write lock was restricted, the main session (19) and the review subagent (24) asked for **43 approvals of commands outside the sandbox**. In practice the human was **mostly away, coming back now and then to look and click "allow" a few times** (the first `git commit`, at `23:00`, waited on the approval screen for about 6 minutes).

### 5.3 Human effort compared with not using MAUS (estimated)

In ordinary one-sentence coding without MAUS, the AI often takes everything as given and starts writing. That saves the 3 questions in the first 3 minutes, and **leaves the 5 hidden problems to surface in real use**:

- first, time to set up a test database, open the page, click through it and have the AI fix details of the interface (**an estimated 20–40 minutes**);
- a week or two later, when there are more than 250 memories, F5 suddenly fails, or a wrong `schedule.md` entry cannot be changed: screenshots, logs, and feeding the AI round after round (**an estimated 40–120 minutes** in scattered pieces);
- hidden security holes such as multi-line YAML injection and the `hf_` / `AKIA` prefixes are almost never found by clicking through pages, and often stay in the code for good.

---

## 6. Limits, and what this run showed could be better

1. **One case only**: this was an existing, solid back end getting a new local front end of medium complexity. For a new product that is not settled yet, MAUS asks more carefully about direction, and "one sentence plus three questions" cannot be promised every time.
2. **Cost basis**: costs use the December 2026 standard paid list prices of the Gemini Developer API (`Gemini 4 Neon` `$3.00/$0.15/$15.00`, `Gemini 4 Hydrogen` `$1.50/$0.075/$7.50`) and the tokens in the logs. On a personal subscription, `$9.81` is the equivalent API value. Official output prices include thinking tokens; if `output_tokens` in the logs leaves out some hidden thinking, a real API bill would be slightly higher.
3. **Four process losses in this run**:
   - the MAUS delivery Stop hook once stopped an interim "waiting for background tests" message, and 272 thousand input tokens were read again for nothing (`$0.39` extra);
   - waiting for subagents or long tests past the cache lifetime caused 3 rebuilds of 1.156 million uncached input in total (`$1.65` extra);
   - a folder synced by iCloud produced 73 conflict copies during `git merge`, costing another round of tests and investigation;
   - after review round 2, one non-blocking flaw remained (a hand-made request to `/api/memories?limit=abc` returns 500 instead of 400; the normal page never triggers it). It was deliberately not reworked.
4. **Sandbox advice**: allow common local tools such as `node`/`npm` in the sandbox beforehand. Only then can 50 unattended minutes really need no clicks.
