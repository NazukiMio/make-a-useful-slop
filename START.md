# Quick Start

[README](README.md) · **English** | [中文](START.zh-CN.md)

## 1. Install

Tell your AI tool (Claude Code, Codex, Antigravity, or another one):

> Install https://github.com/NazukiMio/make-a-useful-slop for yourself by following its INSTALL.md.

It installs itself, checks the result, and tells you the one thing to click next. No commands to type. If your tool cannot download it, use **Code → Download ZIP** on that page and hand it the unzipped folder. If you prefer to run the commands yourself, they are in [INSTALL.md](INSTALL.md).

## 2. Start a project

Open a new project folder and say:

> Use make-a-useful-slop to help me build: `<one sentence about what you want>`

It does not switch itself on in every folder, so research or writing work is left alone. In an existing project, "use make-a-useful-slop to review this project" works the same way.

The first time, the agent asks at most one setup question and remembers the answer:

- **Does this project touch logins, money or private data?** Your answer sets how strict the checks are. If you already said so, it does not ask. You can change it any time. [What gets checked](docs/guide/packages.md)

It reports in plain words by default; say "more technical" to change that. If your idea is clear it starts building right away, and asks one or two questions only when it could be read two ways or a choice is hard to undo.

## 3. While it works, you only do three things

- **Answer decision lists**: at most 3 questions at a time, each with a recommended option. "Go with the recommendations" is a fine answer.
- **Say when something is unclear**: "simpler please". It drops a level and remembers.
- **Look at what you get**: when it is done, it tells you what works now, how to try it yourself, and what still needs your decision. Try it, and describe anything that looks wrong.

With the plugin installed and a Standard or Strict package, every turn that changed code ends with an automatic delivery check that tells you whether it passed. The agent is told to keep your decisions in `docs/spec/decisions.md` and check there before asking again.

## More

- [What the plugin does](docs/guide/plugins.md): the automatic checks, and what it asks you before doing
- [Packages and report styles](docs/guide/packages.md)
- [Cost and time](docs/guide/cost.md)
- [Common situations](docs/guide/faq.md): stepping away, changing your mind, blocked commits, removing it from a project
