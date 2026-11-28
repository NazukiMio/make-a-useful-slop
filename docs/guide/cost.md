# Cost and time

[中文](cost.zh-CN.md) · [Back to START](../../START.md)

MakeAUsefulSlop spends extra tokens up front (asking, testing, a second reviewer) so you rebuild less later. Roughly:

| Package | What costs extra | Rough bill vs. no workflow |
| :--- | :--- | :--- |
| Light | Almost nothing: the skill text adds about 2k tokens; local checks cost no tokens | about the same |
| Standard, small fix | A failing test first, then a minimal fix; no heavy review | about 1.1× |
| Standard, new feature | Requirements check, real tests, an independent reviewer | about 2–3× |
| Strict | Everything above plus a full security review; each extra review round adds more | about 2× when the first review passes (checking risks up front often avoids rework), up to 6× when review sends it back twice |

**What you get back**: in the same tests, plain "build me X" runs often needed a rework round that cost more than the review would have, and a small model alone missed real bugs such as an overflow that bypassed a budget limit. The workflow pays off most on projects you keep using; for a one-off script, pick Light.

**Saving money**: the most expensive part is the review, so it pays to give routine work (running tests, reading logs) to a cheaper model and keep the strongest model for review. If you use your own API keys or a relay, say "help me set up model routing" and the agent walks you through it in a few questions. Keys are never written into project files.

**Honest limits**: these numbers come from test runs on an earlier version with one model family. Your bill depends on the project, the models and their prices; treat them as an order of magnitude, not a quote.
