# 语文 / 英语互动学习点台账 · 摘要（独立分册）

> 主 `INDEX.md` 由数学等其他台账并行维护；若其被重写覆盖，本分册保留语文/英语两节。
> 配套台账：`chinese_ledger.json`、`english_ledger.json`；技能目录：`chinese_skills.md`、`english_skills.md`。

---

# 语文互动学习点台账 · 摘要

- 台账文件：`chinese_ledger.json`（subject=语文，target=30）
- 条目总数：**36**；其中 **new_learned（新学）= 34**，**inherited（继承 ATA 已有组件）= 2**，self_derived = 0。
- 新学指标只统计 `origin=new_learned`；继承条目保留可用但不计入新学点数；自编条目不计指标。

## 语文 一、子分类计数表

| 子分类 | new_learned | 最低要求 | inherited | 总数 |
|---|---|---|---|---|
| 古诗词 | 8 | ≥3 | 0 | 8 |
| 文言文 | 8 | ≥3 | 0 | 8 |
| 现代文阅读 | 3 | ≥3 | 1 | 4 |
| 成语与病句 | 4 | ≥3 | 0 | 4 |
| 作文结构 | 4 | ≥3 | 0 | 4 |
| 文学常识 | 3 | ≥3 | 1 | 4 |
| 语言运用 | 4 | ≥3 | 0 | 4 |

## 语文 二、来源项目 ↔ 点数（来源证明）

| 来源项目 | new_learned | inherited | 许可证 | 链接 / 备注 |
|---|---|---|---|---|
| shenhunyan/openyuwen 开放语文知识库 | 12 | 1 | Apache-2.0 + CC BY 4.0（仓库说明已核实） | https://github.com/shenhunyan/openyuwen |
| 统编版高中语文教材（人民教育出版社） | 5 | 0 | 教材版权归人民教育出版社；本条目不复制课文正文 | （教材/词典类，url 留空） |
| chinese-poetry/chinese-poetry | 4 | 0 | MIT（本机 LICENSE 已核实） | https://github.com/chinese-poetry/chinese-poetry |
| guanfujushi/guanfu-wenyanwen-fanyi | 3 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/guanfujushi/guanfu-wenyanwen-fanyi |
| poets-cloud/poets-cloud.github.io | 2 | 1 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/poets-cloud/poets-cloud.github.io |
| HubertWangH/China-ancient-Chinese-- | 2 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/HubertWangH/China-ancient-Chinese-- |
| 《现代汉语词典》《古汉语常用字字典》（商务印书馆） | 2 | 0 | 词典版权归原出版社；本条目不复制词条正文 | （教材/词典类，url 留空） |
| a17321258731-hub/chinese-poetry-adventure | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/a17321258731-hub/chinese-poetry-adventure |
| shuguangbo/shici | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/shuguangbo/shici |
| xilingx/ShiYun | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/xilingx/ShiYun |
| Zlighttt/wenyan-practice | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/Zlighttt/wenyan-practice |

## 语文 三、缺口：需新增的本地组件

以下组件在台账中以 `new:` 标注，现有 ATA widget 引擎尚未实现；实现时可参考对应开源工程。

| 待新增组件 | 涉及条目 | 条数 |
|---|---|---|
| `new:argument_pair` | CHN-027 | 1 |
| `new:author_card` | CHN-007 | 1 |
| `new:classical_word` | CHN-009 | 1 |
| `new:couplet_match` | CHN-006 | 1 |
| `new:emotion_curve` | CHN-003 | 1 |
| `new:evidence_card` | CHN-026 | 1 |
| `new:function_particle` | CHN-010 | 1 |
| `new:genre_filter` | CHN-008 | 1 |
| `new:genre_graph` | CHN-030 | 1 |
| `new:glyph_pick` | CHN-036 | 1 |
| `new:idiom_match` | CHN-021 | 1 |
| `new:idiom_tone` | CHN-022 | 1 |
| `new:imagery_tag` | CHN-002 | 1 |
| `new:jiazi_flag` | CHN-013 | 1 |
| `new:journey_map` | CHN-004 | 1 |
| `new:literature_card` | CHN-032 | 1 |
| `new:opening_card` | CHN-028 | 1 |
| `new:order_drag` | CHN-034 | 1 |
| `new:outline_drag` | CHN-025 | 1 |
| `new:paragraph_map` | CHN-020 | 1 |
| `new:poem_reading` | CHN-005 | 1 |
| `new:poem_timeline` | CHN-001 | 1 |
| `new:punctuation_drop` | CHN-015 | 1 |
| `new:register_pick` | CHN-035 | 1 |
| `new:rhetoric_compare` | CHN-019 | 1 |
| `new:sense_compare` | CHN-012 | 1 |
| `new:syntax_reorder` | CHN-014 | 1 |
| `new:translation_pair` | CHN-016 | 1 |
| `new:usage_choice` | CHN-033 | 1 |
| `new:word_class` | CHN-011 | 1 |
| `new:work_dynasty` | CHN-031 | 1 |
| `new:病句_fix` | CHN-024 | 1 |
| `new:病句_flag` | CHN-023 | 1 |

复用既有组件：`flowchart`, `number_line`。

---

# 英语/外语互动学习点台账 · 摘要

- 台账文件：`english_ledger.json`（subject=英语/外语，target=30）
- 条目总数：**36**；其中 **new_learned（新学）= 35**，**inherited（继承 ATA 已有组件）= 1**，self_derived = 0。
- 新学指标只统计 `origin=new_learned`；继承条目保留可用但不计入新学点数；自编条目不计指标。

## 英语 一、子分类计数表

| 子分类 | new_learned | 最低要求 | inherited | 总数 |
|---|---|---|---|---|
| 时态语态 | 8 | ≥3 | 0 | 8 |
| 句型结构 | 5 | ≥3 | 1 | 6 |
| 词汇与构词 | 6 | ≥3 | 0 | 6 |
| 对话与情景 | 6 | ≥3 | 0 | 6 |
| 听力与发音 | 4 | ≥3 | 0 | 4 |
| 阅读策略 | 3 | ≥3 | 0 | 3 |
| 写作模板 | 3 | ≥3 | 0 | 3 |

## 英语 二、来源项目 ↔ 点数（来源证明）

| 来源项目 | new_learned | inherited | 许可证 | 链接 / 备注 |
|---|---|---|---|---|
| xiaoxunyao/english-note 英语语法笔记 | 11 | 0 | MIT（本机 LICENSE 已核实） | https://github.com/xiaoxunyao/english-note |
| rizetngan/interactive-english-vocabulary | 7 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/rizetngan/interactive-english-vocabulary |
| giuseppecutuli/loqua | 4 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/giuseppecutuli/loqua |
| dentamuhajir/grammar-app-quiz | 2 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/dentamuhajir/grammar-app-quiz |
| yuyou/english-grammar-quiz | 2 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/yuyou/english-grammar-quiz |
| pyem23/grammar-quiz1 | 2 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/pyem23/grammar-quiz1 |
| GnatykOleg/english-tutor | 2 | 1 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/GnatykOleg/english-tutor |
| transducens/elrd English Learners Role-Playing Dialogue Dataset | 2 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/transducens/elrd |
| h-247/english-grammar-quiz | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/h-247/english-grammar-quiz |
| stein211/vocabulary-quiz | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/stein211/vocabulary-quiz |
| ZATYGOLD/esl-role-play | 1 | 0 | 许可证未在本次核查确认（见仓库 LICENSE） | https://github.com/ZATYGOLD/esl-role-play |

## 英语 三、缺口：需新增的本地组件

以下组件在台账中以 `new:` 标注，现有 ATA widget 引擎尚未实现；实现时可参考对应开源工程。

| 待新增组件 | 涉及条目 | 条数 |
|---|---|---|
| `new:clause_splice` | ENG-011 | 1 |
| `new:compare_build` | ENG-014 | 1 |
| `new:connector_sort` | ENG-035 | 1 |
| `new:dialogue_branch` | ENG-021 | 1 |
| `new:dialogue_fill` | ENG-025 | 1 |
| `new:dictation` | ENG-030 | 1 |
| `new:flashcard_srs` | ENG-019 | 1 |
| `new:future_pick` | ENG-004 | 1 |
| `new:long_sentence` | ENG-033 | 1 |
| `new:morpheme_split` | ENG-015 | 1 |
| `new:pattern_pick` | ENG-010 | 1 |
| `new:phoneme_board` | ENG-027 | 1 |
| `new:preposition_pick` | ENG-013 | 1 |
| `new:question_type` | ENG-032 | 1 |
| `new:reading_strategy` | ENG-031 | 1 |
| `new:register_pick` | ENG-026 | 1 |
| `new:roleplay_card` | ENG-024 | 1 |
| `new:scenario_card` | ENG-022, ENG-023 | 2 |
| `new:scene_label` | ENG-020 | 1 |
| `new:semantic_field` | ENG-017 | 1 |
| `new:sentence_match` | ENG-012 | 1 |
| `new:sentence_parts` | ENG-009 | 1 |
| `new:shadow_beat` | ENG-029 | 1 |
| `new:signal_sort` | ENG-007 | 1 |
| `new:stress_pick` | ENG-028 | 1 |
| `new:tense_fill` | ENG-006 | 1 |
| `new:tense_lab` | ENG-001, ENG-002, ENG-003 | 3 |
| `new:tense_quiz` | ENG-008 | 1 |
| `new:voice_lab` | ENG-005 | 1 |
| `new:word_family` | ENG-016 | 1 |
| `new:word_match` | ENG-018 | 1 |
| `new:writing_template` | ENG-034 | 1 |

复用既有组件：`flowchart`。
