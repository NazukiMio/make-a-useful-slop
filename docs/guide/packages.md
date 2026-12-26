# Packages and report styles

[中文](packages.zh-CN.md) · [Back to START](../../START.md)

In your first conversation the agent asks at most one question: does the project touch logins, money or private data. Your answer picks the package. Reports are in plain words until you ask for another style. You never need to remember the details below; just say what you want to change. For a small job that is done and tried in one go, MAUS stays out of the way and the agent just does it (not in Strict, and not when logins, payments, other people's data or stored data are involved).

## Packages

| Part | What it does | Light | Standard | Strict |
| :--- | :--- | :---: | :---: | :---: |
| Commit gate | Before each commit, blocks new `.env` files, `TODO`s with no issue link and a short list of chatty phrases in newly added comments, and leaked keys (key scanning belongs to the Security part and needs `gitleaks`: used in Standard when installed, required in Strict) | — | ✓ | ✓ |
| Delivery check | After a turn that changed code, checks that the proof commands the agent declared passed on the files as they are now, committed or not | — | ✓ | ✓ |
| Requirements check | Asks when your idea is ambiguous, cuts features you do not need, stops scope creep | only if stuck | short | full |
| Independent review | A second agent with no shared context tries the result and looks for problems | — | ✓ | ✓ |
| Structure check | Shows which features get tangled with each other (a hint, never forced) | — | can add | ✓ |
| Prompt check | For projects whose product is text for AI (skills, prompts): the commit gate blocks phrases you ban and pointers to files that do not exist, length only prints a note, plus an extra review and a quick scenario test when those files change. Suggested when the agent finds such files | — | can add | can add |
| Frontend check | Picks a visual style and layout boundaries before coding, on commit blocks unapproved colors, low contrast between the `--ui-*` color variables, and basic accessibility gaps, and checks screens on delivery. Suggested when web files appear | — | can add | can add |
| Security check | Light: a 5-point self-check when login, permissions, money or personal data is touched. Full: a separate security review | — | light | full |
| Tamper protection | Locks the gate settings: after a change, commits are blocked until you re-lock them in your own terminal | — | — | ✓ |

Any name works when you talk to the agent: Standard is also called Medium, Strict is also called Heavy.

- **Light**: toy web pages and single-file scripts. No gate; protecting secret files is only an instruction to the agent.
- **Standard** (recommended): everyday tools and long-lived products.
- **Strict**: accounts, money, private data, core libraries. Starting it takes one or two extra approvals.
- **Changing parts**: just say "no independent review" or "add the full security check". Parts that depend on each other are added or dropped together, and the agent tells you. Dropping the Security part also turns off key scanning; each commit then says so. The plugin asks before the package changes; in Strict you then re-lock the gate settings with `maus-gate reseal` in your own terminal.
- **Known gap**: the requirements check and the review are instructions to the agent; if it skips one, no code catches it.

The package is stored in the project (`.maus/policy.json`, plus a line in `docs/spec/decisions.md`), so different projects can use different packages. A project set up before this version keeps an old `.maus/profile`: ask the agent to run `maus-gate migrate` once.

## Report styles

The same issue, written three ways:

| Style | Example |
| :--- | :--- |
| **Plain** (default) | Once you delete a record there is no way to get it back. Deleting last month's bill by mistake means typing it in again. Add an "Undo" button? |
| **Balanced** | Deleting a record cannot be undone; a mistaken delete is permanent (the list page). Add a 5-second undo prompt? |
| **Technical** | `DELETE /records/:id` hard-deletes with no undo window; repro: delete any record and refresh. Suggest soft delete + undo toast. |

Say "simpler please" or "more technical" at any time, "reply in English from now on" to switch language, or "redo the setup questions" to choose again. Your style and reply language are stored on your own machine (`~/.config/make-a-useful-slop/prefs.json`) and shared by all projects; the language is taken from your own first message.
