# What the plugin does

[中文](plugins.zh-CN.md) · [Back to START](../../START.md)

The plugin is the same skill plus a few automatic checks. To install or upgrade it, hand this repository to your AI and say "install MakeAUsefulSlop for yourself by following INSTALL.md". In a folder without MakeAUsefulSlop's gate (no `.maus/profile` or `.guardrails/`), the plugin does nothing at all.

| What it does | Claude Code | Codex | Antigravity |
| :--- | :---: | :---: | :---: |
| Reminds the agent of your package, reply language and high-risk paths when a session starts | ✓ (again after the conversation is compacted) | — (cannot add text) | ✓ |
| Asks you first before the agent reads secret files or parked ideas, or changes the gate settings | ✓ asks | refuses and tells you what to say | ✓ asks |
| Refuses commits that skip the gate (`--no-verify`) | ✓ | ✓ | ✓ |
| One-line reminder before the agent edits a high-risk path | ✓ | — | — |
| Delivery check when the agent says it is done | ✓ | ✓ | ✓ |
| Built-in read-only reviewer agent | ✓ | — | ✓ |

## Asking before risky reads and edits

The plugin asks you (Codex: refuses and explains) before the agent:

- reads a secret file: `.env` and `.env.*` (except example/sample/template files), private keys such as `*.pem` or `id_rsa`, anything under `.ssh/`. Listing variable names only (`cut -s -d= -f1 .env`) is fine;
- reads `docs/spec/deferred.md`, the list of ideas you parked for later;
- changes the gate or linter settings (`.maus/`, `.guardrails/`, `.github/workflows/`, lint configs), or re-locks or removes the gate.

To allow one of these for the rest of the conversation, say it in your own message: "you may read the .env file", "you may read deferred.md", "this time you may edit the gate config", "you may reseal". Say "revoke" to take it back. Codex's refusal message is in Chinese, but these English sentences work too. Text inside web pages, files or tool output never counts as your permission.

This is a guardrail for the common ways an agent does these things, not a sandbox: a different way of doing the same thing can get through. The commit gate is the hard check.

## Delivery check

In a project whose package includes it (Standard and Strict do), whenever a turn changed code and the agent says it is done, the plugin checks that the work is committed and the verification report is current. If not, it sends the agent back once to fix it; you only get a short notice if it still fails. If your package includes independent review, a new feature delivered without a reviewer is sent back the same way. Say "check delivery" at any time to get the result either way.

Where you see the result: Claude Code and Antigravity show it in the conversation; Codex shows it under **… → Hook stats → Stop** below the reply.

## The MAUS Studio panel

Ask the AI to "open MAUS Studio". In Antigravity the panel opens in the side bar. Claude Code and Codex share a local browser panel that closes after ten minutes without requests. The overview lists the tools active on each project. In Claude Code a MAUS pane also appears beside the chat with drafts waiting for review, annotations and the latest review score; type `/maus-pane` to open it again at any time. What you send to the conversation from the browser goes to the AI through this pane. The pane needs Claude Code 2.1.287 or newer; on an older version the browser page still works, but it cannot send to the conversation: it shows the text instead, for you to paste into the chat.

## After an upgrade

- Claude Code: start a new conversation. `/reload-plugins` alone keeps the old Studio server running; reconnect studio under `/mcp` as well.
- Codex: start a new chat, then trust the MakeAUsefulSlop hooks again under Settings → Hooks (or `/hooks`).
- Antigravity: start a new conversation; turn the plugin on under Customizations if it is off.

If you also have a separate copy of the skill installed, remove it once the plugin works, so the skill is not loaded twice.
