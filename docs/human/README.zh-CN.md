<!-- 此文档禁止 AI 在人类批准的情况以外改动，改动先在 README.zh-CN.ai-draft.md 中展示，用户会自行参考 -->

- # MakeAUsefulSlop v0.8.0-beta

  [English](../../README.md) · **中文版 README** · [中文快速上手](../../START.zh-CN.md) · [实战效果复盘](../showcase/valisememo-one-prompt-frontend.zh-CN.md) · [维护者文档](../maintainer/README.md)

  > **不会敲命令？** 把这个文件夹交给你的 AI 工具（Claude Code、Codex 等），对它说：「按 INSTALL.md 帮你自己装上 MakeAUsefulSlop」。它会自己装好，并告诉你接下来点哪里。

  ## 它会告诉你，到底过没过

  「做好了！」谁都会说。装了插件、选了标准或严格套餐后，凡是改过代码的回合，结尾都会有一行告诉你过没过，看的是提交记录和测试结果，不是 AI 自己怎么说。在那之前，提交门禁先拦手滑。下面依次是：拦下泄露的密钥、新加的 `.env` 和没处理的 `TODO`（这几行主要给 AI 看，所以是英文），检查没通过，修好后通过。

  ```text
  [commit-gate] Secret scan failed. A real secret: remove it and load it from the environment. …
  [commit-gate] .env.local is a new env file and would stay in git history. Unstage it and add it to .gitignore. …
  src/orders.py:10: [COMMENT-SLOP] Conversational or escape-hatch comment detected (TODO). …
  [commit-gate] Commit blocked: 3 check(s) failed. All of them are listed above; fix them together, then commit again.
  MakeAUsefulSlop：交付核对没通过：检查命令没通过：python3 -m unittest tests.test_orders.UndoTest.test_undo_empty。
  MakeAUsefulSlop：交付核对通过：已提交，验证报告对应当前提交。没有本提交的审稿记录（artifacts/review.json）。
  ```

  ![MAUS Studio 总览：检查都通过了，两项还没试过，一项等你决定](/Users/nazukimio/Documents/GitHub/MakeAUsefulSlop/docs/images/delivery-check.zh-CN.jpg)<br><sub>MAUS Studio 面板里的同一个结果，旁边列着哪些没试过、哪些等你决定。以上都是一个小示例项目的真实输出，`…` 表示有省略。密钥扫描需要装 [gitleaks](https://github.com/gitleaks/gitleaks)。</sub>

  **我知道的，Vibe Coding 太快反馈太刺激，太令人兴奋了**<br>
  **所以我们停不下来，给Github的屎山指数级地添砖加瓦**<br>
  **所以，我编写了这套流程，避免「一个主意」就让AI配合你产出几万行 Slop**

  MakeAUsefulSlop 是一套在 AI 编程工具里使用的技能（可选配插件），集**反垃圾需求、设计审计、有证据的质量审计和轻量 Git 门禁**于一体：开工前把含糊的地方问清楚，开发中反复验证、砍伪需求，防止写码时手痒堆功能堆成「国产软件」，只在项目真正需要时才上安全检查和审计。

  ## 它解决什么痛点？

  1. **AI 起稿的输入只有你的自然语言**：一句话编程听起来很美，但 AI 的幻觉会无限放大这种没有边际、没有范例的输入。
  2. **「ADHD 式」开发与顺从堆功能**：AI 在写代码，你有更多时间胡思乱想，主意越来越多；AI 又极度讨好，屎山就顺理成章地堆起来了。
  3. **AI 把注释当代码**：Agent 习惯用注释当「逃生舱」为错误实现辩解，这些注释又成了藏在代码里的提示词，反过来骗过审它的下一个 Agent。
  4. **AI 没有大局观**：代码越多、对话越长，AI 的注意力越涣散，逐渐忘了项目要赢在哪里，走进奇怪的方向。
  5. **安全走两极端**：要么完全没有安全检查，要么一个小脚本的护栏厚得像银行金库大门。

  ## 它怎么解决的

  1. **意思清楚就直接动手**：只有你的话能理解成两种不同的东西，或者选错了很难回头，AI 才停下来问一两个问题。做正经项目时，它会先写下「做成什么样才算好」和用哪条命令来证明。
     ~~*该问的问清楚，别脏了输入，这样写起来才不烧心*~~
  2. **插入式需求？**：让 Agent 先打个问号、学会质疑你，而不是做应声虫；干扰主线的新想法先放进「以后再说」的清单。
  3. **注释在说话？**：提交门禁拦下没带编号或链接的 `TODO`、少数固定的聊天式说法（「按要求」「临时方案」这类）、新加入的 `.env` 和泄露的密钥；测试按 AI 开工前写下的验证命令来跑。
     *~~你都不看代码了，那些调情一样的注释到底写给谁看的呀~~*
  4. **阶段性审查**：到了合适的阶段，另一个不带上下文的 AI 实际试用成果，反复追问：「这是不是伪需求」「哪里有痛点」「是不是自我感动」「AI 的幻觉在哪」「人类的幻觉在哪」，每条结论都要有真凭实据。
     *~~你没听错，人类比 AI 的幻觉严重多了，而且大部分发生在更重要的架构上~~*
  5. **安全也很重要**：开工前先花十秒看项目碰不碰敏感的东西，再决定要不要上更严的检查，安全跟着项目的需求走。
  6. *~~**什么？！规矩还没立住？**~~*：同一个错误犯第二次，就不再只改一行代码，而是变成 Lint 规则、类型约束或架构隔离。

  ## 得到了什么

  1. **你看的是证据，不是代码**：有理有据的审稿报告，加上你自己能动手试的东西。
     ~~*我知道我不说你也不会再去逐行看代码了，那么就拿出更有趣的东西来看吧*~~
  2. **你的注意力被尊重**：每次最多问 3 个问题，都带推荐答案，用你选的语言和汇报方式。
  3. **帮你顶住伪需求**：目标是不再有装好那天点一次、之后 365 天都没人碰的功能，让 Agent 狠狠地砍。我们自己的小规模实测还没测出这个效果。
  4. **有人跟你唱反调**：很多人用 Agent 不过是在复刻无数个自己，得不到真实团队的辩论；让 Agent 别那么听话，它才能帮你找出盲点。

  ## 三步上手

  1. 让你的 AI 自己装好（见开头那段）。
  2. 在新的项目文件夹里说：「用 make-a-useful-slop 帮我做：`<你想做的东西>`」。
  3. 它有问题就回答一下，然后试用它交付的成果。详见[快速上手](../../START.zh-CN.md)。

  ## 坦诚的边界

  - **本地门禁防手滑，防不了存心绕过**：AI 在你的终端里、用你的权限干活。高风险项目真正的防篡改，要靠受保护分支上的 CI 加 `CODEOWNERS`。
  - **有些环节是说明，不是代码**：需求体检、审稿和轻度模式里的一切，都靠 AI 按技能执行，也受限于你用的工具支持什么。没能真实测到的地方，AI 必须明说。
  - **前期会多花 token**，用在问清楚、真跑测试和审稿上，争取在交付前发现问题；修小问题仍然很轻。见[费用与时间](../guide/cost.zh-CN.md)。
  - **审稿只是放大你的判断力，替不了你定方向**：值不值得做、体验对不对味，最终还是你拍板。
  - **开源致谢**：MAUS 的前端审美门禁、视觉否决清单与参考图采样思路致敬开源项目 [oil-ui](https://github.com/oil-oil/oil-ui) 与 [oil-motion-effect](https://github.com/oil-oil/dsh-oil-ui)（MIT）。
  - **许可证**：[MIT](../../LICENSE)。