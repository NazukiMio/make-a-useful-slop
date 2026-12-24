# Lauren Tan (@poteto) 的 Ambition Prompting / Delusional Prompting 总结

> 数据整理时间：2026-12-14  
> 主要来源：X (Twitter) @poteto 原帖、社区整理站点 [poteto.fyi](https://poteto.fyi/)

## 人物背景

**Lauren Tan**（X 账号：**@poteto**），目前在 SpaceXSI（SpaceX AI）担任 Principal Engineer，负责 **Grok Bot** 的 agent 工作流。  
她之前在 Netflix、Meta（React 团队）、Cursor 工作，是 React Compiler 核心贡献者之一。她以大量使用 AI agent 进行生产级代码开发著称（曾公开表示单月个人出 2500+ PR，团队出 11000+ PR）。

她在 X 上分享了大量关于 agent 工程与 prompting 的实用技巧，其中最有影响力的概念之一就是 **“Ambition Prompting”**（野心式提示）或 **“Delusional Prompting”**（妄想式提示）。

---

## 核心概念：Prompts Should Feel a Little Delusional

### 最核心原帖（2026-11-28）

> **your prompts should feel a little delusional**
>
> • make this 100x faster  
> • delete half the codebase without breaking anything  
> • turn every bug we've ever fixed into a property test  
> • find all implicit invariants, formally prove them or find counterexamples

- 原帖链接：https://x.com/poteto/status/2126754224843473374
- 互动数据：约 **40.9K 赞**，**5.3M+ 浏览**，Bookmarks 超 40K

### 核心思想

1. **不要提小请求**：不要说“优化一下这个函数”“修一下这个 bug”，而是提出看起来“有点疯”的夸张目标。
2. **夸张目标是搜索方向的放大器**，而不是验收标准。  
   它会强迫模型跳出局部最优（只打补丁、绕过问题），去寻找结构性解决方案。
3. **目的是探索系统上限**：通过故意抬高目标，让 agent 重新思考算法、架构、数据结构和整体设计。

**适用场景**：
- Agent 给出的方案过于保守时
- 你只敢提增量改进时
- 想探测某个代码库/系统真正潜力的上限时

---

## 相关重要帖子

### 1. “你应该更有野心，远比现在更有野心”（2026-10-08）

> **you should be more ambitious**  
> **way more ambitious**

- 原帖：https://x.com/poteto/status/2108299315764777171
- 约 15K 赞

她认为在构建 AI 产品时，“提升用户的野心（raising user's ambition）”应该成为产品原则之一，和 “proactive”“fast” 同等重要。

### 2. Rageprompt like a Super Overlord（2026-12-12）

这是把 delusional prompting 推到更极端的版本，专门针对游戏开发场景：

> **rageprompt like a super overlord**
>
> • spawn a fuckton of agents to megacook 5 different versions of the game in parallel. keep the best and delete the others  
> • mass swarm 10,000 headless bots to grief the map until they clip through walls, dupe loot, or crash the server...  
> • swarm it hard: have bots play 1,000 matches like the most disgusting rats imaginable...  
> • effort max. find every implicit invariant in the loot and extraction loop... prove them or hand me a counterexample. make no mistakes  
> • turn every scuffed bug into a permanent property test...  
> • spawn 200 exploding cars downtown, profile until it holds 120fps, then delete half the codebase without breaking anything  
> • stop telling me "it works." i buy tokens for you to know what the problem is. boot the game, verify it empirically...

- 原帖：https://x.com/poteto/status/2131783153215766591
- 约 13.9K 赞

她还在回复中半开玩笑说：we should rename prompts to “op spells”（把提示词改名为“OP 法术”）。

### 3. 其他相关表述

- “some of the most interesting software and games are gonna be built by people who’ve never coded in their lives but have built up a lot of taste. also, delusional goals work!”（2026-12-09）

---

## 为什么这种方法有效？

| 传统提示 | Delusional / Ambition 提示 | 效果差异 |
|---------|---------------------------|---------|
| “优化这个页面” | “让这个页面快 100 倍” | 模型会从改几行代码 → 重新思考架构、缓存、算法 |
| “修这个 bug” | “把我们修过的所有 bug 都变成 property test” | 从一次性修复 → 系统性防护 |
| “重构一下” | “删掉一半代码但功能完全不变” | 强迫模型识别冗余和复杂度 |
| “检查一下逻辑” | “找出所有隐含不变量，形式化证明或给出反例” | 从表面检查 → 深度验证 |

**关键机制**：模型在训练数据中见过大量优秀工程实践。小请求只会触发“局部修补模式”，而夸张目标会激活更深层的推理路径。

---

## 实践建议（结合 Lauren 的其他观点）

1. **先对齐意图再动手**  
   最受欢迎的技巧之一：  
   > restate in your own words what you think my goals are and what the problem i'm trying to solve is

2. **要求经验验证（Empirical）**  
   经常追加：“prove it empirically”“boot the app and verify”“show me the evidence”

3. **把失败变成约束**  
   每次纠正 agent 后，都要把教训编码成 lint 规则、类型、测试或更好的 API，而不是在 AGENTS.md 里多加一行文字。

4. **代码库本身就是记忆**  
   Agent 会复制现有代码的模式。所以要让“做对的事情”成为最容易的事情（通过结构、命名、lint、目录约定等）。

5. **词汇即能力**  
   知道专业术语（如 coyote time、linearizability、property test 等），才能提出精准而有野心的请求。

---

## 资源

- 社区整理站点（非官方）：[https://poteto.fyi/](https://poteto.fyi/)  
  收录了她的 39 个高信号提示、完整文章、访谈等，对“delusional prompting”有专门页面。

- 核心原帖直接链接：
  - Delusional Prompts：https://x.com/poteto/status/2126754224843473374
  - More Ambitious：https://x.com/poteto/status/2108299315764777171
  - Rageprompt：https://x.com/poteto/status/2131783153215766591

---

## 总结

Lauren Tan 的 Ambition / Delusional Prompting 核心一句话：

> **提示词应该大胆到近乎妄想。夸张的目标不是验收标准，而是迫使模型跳出局部最优、寻找结构性解决方案的搜索放大器。**

这种方法特别适合已经有一定 agent 使用经验、想把产出质量和效率再往上推一个台阶的工程师。它不是万能的，但配合良好的验证机制、代码库约束和意图对齐，能显著提升 agent 的“上限表现”。

---

*整理说明：以上内容基于 @poteto 公开帖子及社区站点 poteto.fyi 整理，原帖时间以 X 为准。建议直接阅读原帖获取最准确语境。*
