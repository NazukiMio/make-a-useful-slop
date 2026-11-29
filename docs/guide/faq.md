# Common situations

[中文](faq.zh-CN.md) · [Back to START](../../START.md)

You can handle all of these by saying the sentence in the chat; the agent does the rest.

| Situation | What to say or do |
| :--- | :--- |
| The report is hard to follow | "Simpler please" (or "more technical"). It is remembered. |
| You want everything clarified before any code | "Ask me everything first"; "fewer questions, just start" switches back. |
| You are stepping away | "I'm off, go with the recommendations." The agent picks the safe options and saves every decision for you to review. Only for this conversation. |
| A new idea comes up mid-task | Just say it. The agent checks whether it fits the main goal and may park it for later instead of building it now. |
| You want to see the parked ideas | "Show me the ideas we parked." |
| You changed your mind about an earlier decision | Just say so. Decisions live in `docs/spec/decisions.md`; a new line overrides the old one. |
| The commit is blocked with "error is swallowed" | The code hides an error. Let the agent handle it properly. If ignoring it is truly intended, you add `path:<text on that line>` to `.guardrails/approved-suppressions.txt`. |
| The commit asks for rules for a new language | Let the agent run the language setup it suggests; it adds checks for that language. |
| The same mistake keeps coming back | "Turn this into a rule." The agent adds a check so it is caught automatically. |
| The gate says its settings need re-locking | The agent shows which files changed first; you approve once. |
| Upgrading | Download the new version and ask your AI to install it again (see INSTALL.md). |
| Removing it from your computer | Ask your AI: "uninstall MakeAUsefulSlop following INSTALL.md". |
| Removing it from a project | Ask the agent to run `.guardrails/uninstall.sh --dry-run`, check the list, then run it without `--dry-run`. Nothing is committed and it prints how to undo. |

**Honest limits**: the agent runs in your terminal with your permissions, so the local gate catches slips, not someone determined to skip it. For high-risk projects, also turn on the check in your repository's CI and protect `.guardrails/` with `CODEOWNERS`; the agent offers this at your first delivery.
