# MakeAUsefulSlop v0.8.0-beta
English | [中文版 README](docs/human/README.zh-CN.md) · [Quick Start](START.md) · [Real-world case](docs/showcase/valisememo-one-prompt-frontend.md) · [For maintainers](docs/maintainer/README.md)
> **Install it with one sentence.** Tell your AI tool (Claude Code, Codex, …): "Install https://github.com/NazukiMio/make-a-useful-slop for yourself by following its INSTALL.md". It installs itself and tells you what to click next.
## It tells you whether the work really passed
"Done!" is easy to say. With the plugin installed and a Standard or Strict package, every turn that changed code ends with one line saying whether it passed, taken from commits and test results rather than from what the agent says. Before that, the commit gate stops the slips. Here: a leaked key, a new `.env` file and a leftover `TODO`, then a failed check, then the fixed version.
```text
[commit-gate] Secret scan failed. A real secret: remove it and load it from the environment. …
[commit-gate] .env.local is a new env file and would stay in git history. Unstage it and add it to .gitignore. …
src/orders.py:10: [COMMENT-SLOP] Conversational or escape-hatch comment detected (TODO). …
[commit-gate] Commit blocked: 3 check(s) failed. All of them are listed above; fix them together, then commit again.
MakeAUsefulSlop: Delivery check failed: A check command failed: python3 -m unittest tests.test_orders.UndoTest.test_undo_empty.
MakeAUsefulSlop: Delivery check passed: committed, and the verification report matches this commit. This commit has no review record (artifacts/review.json).
```
![MAUS Studio overview: all checks passed, two things not tried yet, one decision waiting](docs/images/delivery-check.en.jpg)<br><sub>The same result in the MAUS Studio panel, next to what nobody has tried yet and what needs your decision. All real output from a small sample project; `…` marks shortened lines. The secret scan needs [gitleaks](https://github.com/gitleaks/gitleaks).</sub>

**I get it — vibe coding is too fast, the feedback is too addictive, and it feels amazing.**<br>
**And because we can't stop, we are piling floors onto GitHub's mountain of slop at exponential speed.**<br>
**So I wrote this workflow — to stop one casual idea from letting an AI help you churn out 20,000 lines of slop.**

MakeAUsefulSlop is a skill (plus optional plugins) for AI coding tools. Its core is three things: **checks that stop the usual ways an agent skips them, a pass-or-fail result tied to the exact commit, and a strict score for whether the product is worth having**. The Studio panel, UI rules and style library are optional, and [other tools may fit better](docs/guide/faq.md#when-something-else-fits-better). The way of working: settle what is unclear before writing code, keep cutting fake requirements while building, stop mid-build itchiness from bolting on bloat, and add security checks only when the project actually calls for them.

## What pain points does it solve?
1. **Bare natural language is the only input**: one-sentence coding sounds magical, except AI hallucinations amplify the ambiguity when there are no boundaries or concrete examples.
2. **Endless ideas + an agreeable AI**: while the AI writes code you have time to overthink, and an overly agreeable AI happily piles up the slop for you.
3. **AI mistakes comments for real code**: agents use comments as escape hatches to excuse broken code, and those comments then fool the next AI that reads them.
4. **Zero big-picture awareness**: as code and context grow, the AI forgets what the project was trying to win on and wanders off.
5. **Security at two broken extremes**: either no checks at all, or bank-vault gates bolted onto a tiny local script.

## How it solves them
1. **Clear idea? It starts right away**: it only stops to ask one or two questions when your words could mean two different products, or when a choice is hard to undo. For serious work it first writes down what "done" looks like and the command that proves it.
   ~~*Ask what needs asking, rather than dirtying the input and burning out fixing it later.*~~
2. **Mid-task drop-in ideas?**: the agent questions the new idea instead of saying yes, and parks it for later when it derails the main goal.
3. **Comments doing the talking?**: the commit gate blocks `TODO`s with no issue link, a short list of chatty phrases ("as requested", "temporary fix"), new `.env` files and leaked keys; tests run from the proof commands the agent writes down before coding.
   *~~You aren't even reading the code line by line anymore — who exactly are those flirty little comments written for?~~*
4. **Checkpoint reviews**: at real milestones, a second agent with no shared context tries the result and asks: is this a fake need, where is the friction, where is the AI hallucinating — and where is the human hallucinating? Every finding needs real evidence.
   *~~Yes, you read that right: humans hallucinate way worse than AI, mostly on architecture decisions that matter ten times more.~~*
5. **Right-sized security**: a ten-second screen up front decides whether deeper checks are needed; rigor grows with what the project handles.
6. *~~**Wait — the guardrails still didn't stick?!**~~*: a mistake that comes back twice becomes a lint rule, a type, or an architecture boundary instead of another one-line patch.

## What you get
1. **You inspect proof, not boilerplate**: grounded review reports and things you can try yourself.
   ~~*Even if I didn't say so, you wouldn't read every line anyway — might as well look at proof that is actually informative.*~~
2. **Your attention is respected**: at most three decisions at a time, each with a recommended answer, in the language and style you chose.
3. **A push against fake requirements**: the goal is no more features clicked once on install day and never again. Our own small trials have not measured this effect yet.
4. **Someone who pushes back**: most people using coding agents get an echo chamber instead of a team; a less obedient agent surfaces your blind spots.

## Get started in three steps
1. Ask your AI to install it (see the box at the top).
2. In a new project folder, say: "Use make-a-useful-slop to help me build: `<what you want>`".
3. Answer if it asks something, then try what it delivers. Details: [Quick Start](START.md).

## Honest boundaries
- **Local gates catch slips, not deliberate bypasses**: the agent runs in your terminal with your permissions. For high-risk projects, real tamper resistance comes from CI on a protected branch plus `CODEOWNERS`.
- **Some steps are instructions, not code**: the requirements check, the review and everything in Light mode depend on the agent following the skill and on what your tool supports. When something could not be tested for real, the agent has to say so.
- **It spends extra tokens up front** on clarifying, real tests and review, to find problems before shipping; small fixes stay cheap. See [Cost and time](docs/guide/cost.md).
- **Review amplifies your judgment; it does not replace your direction**: deciding what is worth building is still yours.
- **Open-source acknowledgements**: MAUS's frontend critique, visual veto checks, and reference pixel-sampling ideas draw inspiration from [oil-ui](https://github.com/oil-oil/oil-ui) and [oil-motion-effect](https://github.com/oil-oil/dsh-oil-ui) (MIT).
- **License**: [MIT](LICENSE).
