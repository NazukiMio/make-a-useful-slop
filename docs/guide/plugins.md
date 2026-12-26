# What the plugin does

[中文](plugins.zh-CN.md) · [Back to START](../../START.md)

The plugin is the same skill plus a few automatic checks. To install or upgrade it, hand this repository to your AI and say "install MakeAUsefulSlop for yourself by following INSTALL.md". In a folder without MakeAUsefulSlop's gate (no `.maus/policy.json`), the plugin never blocks, asks or checks a delivery. It only passes on habits and plans you saved, and notes which folder the chat is in so Studio can open the right project.

| What it does | Claude Code | Codex | Antigravity |
| :--- | :---: | :---: | :---: |
| Reminds the agent of your package, reply language and high-risk paths when a session starts | ✓ (again after the conversation is compacted) | — (cannot add text) | ✓ |
| Asks you first before the agent reads secret files or parked ideas, or changes the gate settings | ✓ asks | refuses and tells you what to run | ✓ asks |
| Refuses commits that skip the gate (`--no-verify`) | ✓ | ✓ | ✓ |
| One-line reminder before the agent edits a high-risk path | ✓ | — | — |
| Delivery check at the end of a turn that changed code | ✓ | ✓ | ✓ |
| Built-in reviewer agent (told not to edit; it can still run commands) | ✓ | — | ✓ |

## Asking before risky reads and edits

The plugin asks you (Codex: refuses and explains) before the agent:

- reads a secret file: `.env` and `.env.*` (except example/sample/template files), private keys such as `*.pem` or `id_rsa`, anything under `.ssh/`. Listing variable names only (`cut -s -d= -f1 .env`) is fine;
- reads `docs/spec/deferred.md`, the list of ideas you parked for later;
- changes the gate or linter settings (`.maus/`, `.guardrails/`, `.github/workflows/`, lint configs), or removes the gate. Re-locking the gate (`maus-gate reseal`) is refused outright: only you can run it, in your own terminal.

Claude Code and Antigravity show a confirmation dialog; it goes ahead only when you approve. Codex cannot show one: to allow a step, run `maus-gate grant secret` (or `deferred`, `config`, `uninstall`) in your own terminal. It lasts one hour; `maus-gate grant --revoke` takes it back. The agent cannot run this command itself, and "I agree" in the chat is not a grant. Before leaving the agent on a long unattended run, freeze the tests that judge it: `maus-gate freeze tests/` in your own terminal. Until you run `maus-gate thaw`, the agent cannot edit those files, and `maus-gate verify` and commits fail if they change.

This is a guardrail for the common ways an agent does these things, not a sandbox: a different way of doing the same thing can get through. The commit gate is the hard check.

## Delivery check

In a project whose package includes it (Standard and Strict do), every turn that changed code ends with a check: does the verification result belong to the files as they are now? You see whether it passed, is ready to commit, or failed and why. Uncommitted work counts: commit it unchanged and the result still holds; edit it and it has to be checked again. It reads only these facts, never guesses from what the agent said, and never sends the agent back. If your package includes independent review, it also tells you whether these changes have a review record (`artifacts/review.json`).

Where you see the result: Claude Code and Antigravity show it in the conversation; Codex shows it under **… → Hook stats → Stop** below the reply.

## The MAUS Studio panel

Ask the AI to "open MAUS Studio". In Antigravity the panel opens in the side bar. Claude Code and Codex share a local browser panel that closes after ten minutes without requests. The overview lists the tools active on each project. In Claude Code a MAUS pane also appears beside the chat with drafts waiting for review, annotations and the latest review score; type `/maus-pane` to open it again at any time. What you send to the conversation from the browser goes to the AI through this pane. The pane needs Claude Code 2.1.287 or newer; on an older version the browser page still works, but it cannot send to the conversation: it shows the text instead, for you to paste into the chat.

## After an upgrade

- Claude Code: start a new conversation. `/reload-plugins` alone keeps the old Studio server running; reconnect studio under `/mcp` as well.
- Codex: start a new chat, then trust the MakeAUsefulSlop hooks again under Settings → Hooks (or `/hooks`).
- Antigravity: start a new conversation; turn the plugin on under Customizations if it is off.

If you also have a separate copy of the skill installed, remove it once the plugin works, so the skill is not loaded twice.
