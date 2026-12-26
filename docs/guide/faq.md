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
| The delivery check says "no checks declared" | The agent did not write down how to prove the work. Ask it to put the proof commands in `artifacts/brief.json`; for checks every task should run, approve its edit to `.maus/policy.json`. |
| The gate blocks a new `.env` | Usually right: ask the agent to add it to `.gitignore`. If it holds no secret, run `maus-gate grant secret` in your own terminal, then commit again. |
| The same mistake keeps coming back | "Turn this into a rule." The agent adds a check so it is caught automatically. |
| The gate says its settings need re-locking | The agent shows which files changed. If you agree, run `maus-gate reseal` in your own terminal; the agent cannot do it for you. |
| Upgrading | Ask your AI: "install https://github.com/NazukiMio/make-a-useful-slop again by following its INSTALL.md". |
| Removing it from your computer | Ask your AI: "uninstall MakeAUsefulSlop following INSTALL.md". |
| Removing it from a project | Ask the agent to run `maus-gate uninstall --dry-run`, check the list, then run it without `--dry-run`. Nothing is committed and it keeps your personal preferences. |

## When something else fits better

- **You only want secrets, `.env` files and `TODO`s stopped at commit**: ask your AI for a short pre-commit script. In our own test, 15 lines caught the same three slips.
- **You want a complete way of working for coding agents**: [Superpowers](https://github.com/obra/superpowers) is far more widely used.
- **Your main problem is how the interface looks**: [Impeccable](https://github.com/pbakaus/impeccable) is made for that.
- **You want fixed rules that find dead or duplicated code**: [aislop](https://github.com/scanaislop/aislop) runs locally or in CI, without a model.

MakeAUsefulSlop is for when an agent keeps saying "done" and you cannot tell whether it is. We have not compared these side by side.

**Honest limits**: the agent runs in your terminal with your permissions, so the local gate catches slips, not someone determined to skip it. For high-risk projects, also turn on the check in your repository's CI and protect `.maus/` with `CODEOWNERS`; the agent offers this at your first delivery.
