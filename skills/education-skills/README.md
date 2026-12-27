# 教育辅导方法技能包（education-skills）

> 整理时间：2026-12-27
> 定位：跨学科、可直接被辅导 system prompt 引用的**方法型技能**；纯离线中文文本，不联网、不注册、不调用外部 API。

## 一、这个包里有什么

11 个教育/辅导方法技能，每个一个 markdown，含：适用场景、3–6 条核心做法、可直接用的话术示例、常见误区、来源 URL。后端按 `manifest.json` 的 `keywords` / 场景匹配后，把对应 md 正文注入辅导提示词。

| id | 名称 | 关键词侧重 | 文件 |
| --- | --- | --- | --- |
| socratic-questioning | 苏格拉底式提问 | 追问、诊断、启发式讲题 | [socratic-questioning.md](socratic-questioning.md) |
| scaffolding | 支架式教学 | 示范、分步、从扶到放、新题型 | [scaffolding.md](scaffolding.md) |
| growth-mindset | 成长型思维 | 信心、畏难、归因、挫折 | [growth-mindset.md](growth-mindset.md) |
| active-recall | 主动回忆与间隔重复 | 复习、记忆、默写、考前 | [active-recall.md](active-recall.md) |
| feynman | 费曼技巧 | 复述、大白话、类比、输出式学习 | [feynman.md](feynman.md) |
| error-diagnosis | 错因归类诊断 | 错题、错因、订正、同类题 | [error-diagnosis.md](error-diagnosis.md) |
| visual-first | 可视化优先教学 | 图示、双编码、流程图、互动图 | [visual-first.md](visual-first.md) |
| zpd | 最近发展区 | 难度、分层、选题、习题课 | [zpd.md](zpd.md) |
| motivation | 学习动机与游戏化 | 动机、拖延、进度、关卡 | [motivation.md](motivation.md) |
| exam-anxiety | 考试焦虑缓解 | 焦虑、紧张、考前心态、应考 | [exam-anxiety.md](exam-anxiety.md) |
| parent-talk | 家长沟通话术 | 亲子沟通、催促、家庭配合 | [parent-talk.md](parent-talk.md) |

## 二、怎么被后端选用

- `manifest.json` 字段：`id`、`name`、`keywords`、`path`、`one_line`。
- 匹配建议：把学生/家长提问与 `keywords` 做关键词或场景命中；一次注入 1–3 个最相关的技能，避免提示词过长。
- 典型命中示例：
  - "他说自己就是学不会数学" → growth-mindset + zpd
  - "错题又错了，帮我看看" → error-diagnosis + active-recall
  - "讲题他总说不懂" → socratic-questioning + feynman
  - "孩子一考试就紧张" → exam-anxiety + growth-mindset
  - "我该怎么催他写作业" → parent-talk + motivation

## 三、方法来源与分工

- `skills/tutor-skills-v1/` 是**分学科**的启发式辅导技能（数学/物理/化学，含诊断分层 L0–L3）；本包是**跨学科方法卡**，两者互补：v1 管"这道题怎么点拨"，本包管"用什么教学方法和话术"。
- 方法卡的思路参考了公开的教学法资源（苏格拉底提问、支架式教学、最近发展区、费曼技巧、主动回忆、成长型思维等经典教学理论）以及开源教学集合中的课堂设计取向；本包内容面向**一对一对话辅导**，篇幅短、可直接注入提示词，未逐字复制上游技能代码或课件流程。各卡片末尾保留可核验的公开来源 URL。

## 四、字段与写作约定

每个 md 统一包含：
- 标题与 frontmatter（id / name / keywords）；
- **适用场景**：什么时候启用这个方法；
- **核心做法**：3–6 条可执行动作；
- **话术示例**：可直接对学生/家长说的原话；
- **常见误区**：容易做错的用法；
- **来源 URL**：至少 1 个可核验的公开来源。

## 五、离线与来源说明

- 全部内容为本地文本，进度与记录只存本机；不联网、不注册、不上传。
- 各方法的来源见对应 md 末尾（学术 PDF、大学教学中心、百科词条）；引用时保留原 URL，不在本地缓存外部页面。
- 本包只做教学方法沉淀，不替代学科知识题库；学科题目与解题卡见 `tutor-skills-v1/kb/`。
