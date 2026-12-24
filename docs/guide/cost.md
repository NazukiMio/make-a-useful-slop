# Cost and time

[中文](cost.zh-CN.md) · [Back to START](../../START.md)

MakeAUsefulSlop spends extra tokens up front (clarifying, real tests, a second reviewer) to look for problems before delivery. Roughly:

| Package | What costs extra | Rough bill vs. no workflow |
| :--- | :--- | :--- |
| Light | Almost nothing: the skill text adds about 2k tokens; local checks cost no tokens | about the same |
| Standard, small fix | A failing test first, then a minimal fix; no heavy review | about 1.1× |
| Standard, new feature | Requirements check, real tests, an independent reviewer | about 2–3× |
| Strict | Everything above plus a full security review; each extra review round adds more | about 2× when the first review passes, up to 6× when review sends it back twice |

**What you get in return**: checks you can look at instead of the agent's word, and a second opinion before you ship. It does not make a run cheaper. In our latest small comparison, on easy tasks, the planning and review text made no measurable difference to the result. We expect it to matter more on long-lived projects, but have not proved it; for a one-off script, pick Light.

**Saving money**: the most expensive part is the review, so skip it for small changes ("no independent review").

**Honest limits**: these numbers come from test runs on an earlier version with one model family. Your bill depends on the project, the models and their prices; treat them as an order of magnitude, not a quote.
