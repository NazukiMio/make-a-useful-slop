---
name: maus-studio
description: Open MAUS Studio in the Codex desktop side panel, optionally loading the current project. Use when asked to open MAUS Studio or show its canvas, style library, or settings.
---
# $maus-studio

In the Codex desktop composer, type `$` and select `maus-studio`, or ask to open MAUS Studio.

Call the MakeAUsefulSlop tool `open_maus_studio` directly. Pass the current workspace's absolute path as `workspace_path` in a project chat and omit it in a chat without a workspace. The tool asks Codex to open the app in its side panel. If the client keeps the app inline, the user can expand its card. If the tool is unavailable, check that the MakeAUsefulSlop plugin is enabled in a local Codex desktop chat.
