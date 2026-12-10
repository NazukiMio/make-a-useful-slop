# plugin-forge

Run ONLY when the user explicitly asks to "upgrade to plugin" or "build a plugin for a client". **Never proactively offer or ask.**

## 1. Trigger & Etiquette
1. Skip if already running in plugin mode, or if user prefs mark this host `declined` (unless user explicitly brings it up again).
2. Confirm once in plain words (user's language): upgrading to the plugin adds automatic gate-bypass blocking, session reminders for report tier/language, and automatic delivery verification.
3. **Decline memory (never write into skill dir or project repo)**: If declined, write `{"<host>": {"status": "declined", "updated_at": "YYYY-MM-DD"}}` to `${XDG_CONFIG_HOME:-~/.config}/make-a-useful-slop/plugin-prefs.json` (in read-only sandboxes, keep in-session silently), then stay quiet until user re-asks.

## 2. Official Plugin First, Then Custom Host Forging
1. **Check official targets**: Locate source repo (`$MAKEAUSEFULSLOP_HOME` or repo containing `scripts/install-skill.sh`) and run `scripts/install-skill.sh --help` to list official plugin targets.
   - If supported and source repo is available: show the install command (with options), run on approval, and verify it loaded.
   - If supported but only a standalone skill snapshot exists: guide user to fetch the source repo and install via `scripts/install-skill.sh`; never cobble together an incomplete bundle.
2. **Probe real host capabilities when no official target exists**: Check official host docs for plugin manifests, lifecycle hooks (and whether pre-tool hooks can safely abstain without weakening host permissions), read-only subagents, persistent data dirs, native tools, and human-only slash commands. **Never fabricate capabilities**: if unsupported, recommend staying on the lightweight skill.
3. **Minimal non-invasive design (approve before building)**:
   - Prefix all IDs with `maus-`; stay completely silent outside MAUS-gated repos (no `.maus/profile` or `.guardrails/profile`).
   - Never weaken host/other-plugin permissions; reuse shared guardrails and verification core; never store personal state inside the package dir.
   - Include an in-place upgrade path preserving user prefs plus normal/edge end-to-end self-tests.
