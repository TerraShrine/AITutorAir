# 英语/外语互动技能目录（注入大模型）

> 配套台账：`english_ledger.json`；条目总数 36，new_learned=35，inherited=1，self_derived=0。

## 调用契约

- 答案讲完思路后，在**最后一步**附一个 ```widget JSON 代码块，驱动白板互动组件。
- JSON 的 `type` 取下表组件名（现有通用组件：`flowchart` / `number_line` / `geometry` / `function_graph` / `function_slider` / `geometry3d`；待新增组件以 `new:` 前缀标注）。
- 条目 id、完整参数与 `widget_json` 示例见同目录 ledger JSON；只在题面确实需要直观操作/拖拽辨析时挂载，不为每道题硬塞组件。
- 组件纯离线本地渲染，不联网；示例题面采用统编版常见篇目，不得使用真实学生作业。
- 交互方式（拖动 / 点击切换 / 时间轴 / 卡片翻转 / 选择分支）以各条目 `interaction` 字段为准。

## 组件清单（按子分类）

### 时态语态（新学 8，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-001 · `new:tense_lab` | 区分一般现在与一般过去时使用；时间点拖动看动词形式和标志词变化。 | time_axis, tense_forms, signal_words | 对比一般现在时与一般过去时：给出例句、动词形式和常见时间标志。 |
| ENG-002 · `new:tense_lab` | 辨析进行体时使用；滑块切换进行时间，注意 be 动词与主语、时间的一致。 | continuous_slider, be_form, scene_example | 用 He ____ (read) now / at nine yesterday 分别填现在进行与过去进行。 |
| ENG-003 · `new:tense_lab` | 区分完成时参照点时使用；看动作相对于哪一时间点完成，区分 have/had。 | perfect_reference, aux_form, comparison_note | 对比 I have finished / I had finished 的时间参照与使用语境。 |
| ENG-004 · `new:future_pick` | 梳理将来时表达时使用；按语境（计划、预测、即刻发生）选择将来形式。 | future_forms, context_options, usage_note | 为几则句子选 will / be going to，并说明选择理由。 |
| ENG-005 · `new:voice_lab` | 操练被动语态时使用；先提宾语作新主语，再变 be + 过去分词，by 后接原主语。 | active_subject, active_object, passive_verb, by_agent | 把 They wrote the book 改为被动句，并调整时态与单复数。 |
| ENG-006 · `new:tense_fill` | 综合操练动词形式时使用；先抓时间标志定时态，再核人称与语态。 | subject, cue, time_signal, verb_options | 用所给动词的正确形式填空：She ____ (work) here since 2019. |
| ENG-007 · `new:signal_sort` | 靠标志词定时态时使用；先把信号词归类，再用它判断句子时态。 | signal_cards, tense_columns, match_note | 把 already, yet, since, yesterday, now 分别归入对应时态。 |
| ENG-008 · `new:tense_quiz` | 在语篇中辨时态时使用；逐动作看先后、持续、完成关系，再定时态。 | action_clauses, tense_pick, time_relation | 辨析语篇中过去进行、一般过去、过去完成的先后关系。 |

### 句型结构（新学 5，继承 1）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-009 · `new:sentence_parts` | 认识句子成分时使用；先分成分再成句，槽位对应主/谓/宾/表/状。 | word_blocks, part_slots, built_sentence | 拆分 The students finished the task on time 的各成分并组句。 |
| ENG-010 · `new:pattern_pick` | 判断基本句型时使用；先找动词，系动词后接表语，实义动词后看宾语。 | pattern_options, verb_label, complement_label | 判定 The soup smells nice 与 He gave me a book 的句型。 |
| ENG-011 · `new:clause_splice` | 操练复合句时使用；先拼主句与从句，再选连接词并核对从句位置。 | main_clause, clause_block, connector, combined_sentence | 用 who / which / when 把两个句子拼成定语从句。 |
| ENG-012 · `new:sentence_match` | 巩固成分划分时使用；左右连线配对，完成后回看全句结构。 | left_cards, right_cards, pair_result | 把主语、谓语、宾语与句中对应单词连线。 |
| ENG-013 · `new:preposition_pick` | 固定搭配介词时使用；按时间点、时间段、位置层级选介词，记常见搭配。 | prep_options, context, collocation_note | 填入 in/on/at：____ Monday morning, ____ 2019, ____ noon. |
| ENG-014 · `new:compare_build` | 操练比较结构时使用；先变形容词级别，再套 than / as ... as 框架。 | adjective, comparison_frame, than_as_slots | 用 taller than、as tall as 各造一句，并写出 tall 的比较级最高级。 |

### 词汇与构词（新学 6，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-015 · `new:morpheme_split` | 用词根词缀记词时使用；先拆前后缀与词根，再合成并推断词义。 | prefix, root, suffix, meaning | 拆解 unhappy、reusable、careless 的前缀/词根/后缀并释义。 |
| ENG-016 · `new:word_family` | 积累词族时使用；围绕词根拖出不同词性形式，注意拼写与词性变化。 | family_head, word_forms, part_of_speech | 给出 strong / strength / strongly 同词族，并再举一例词族转换。 |
| ENG-017 · `new:semantic_field` | 按主题记词时使用；先归语义场，场内再分上下义词，形成词群。 | topic_fields, word_cards, hyponym_groups | 把水果、蔬菜、餐具词归入 food 语义场并再分组。 |
| ENG-018 · `new:word_match` | 辨析近义反义词时使用；先配对，再看程度与搭配差异，避免混用。 | synonym_cards, antonym_cards, nuance_note | 配对 big / large / huge 的近义关系，并指出程度差别。 |
| ENG-019 · `new:flashcard_srs` | 主动回忆背词时使用；先想释义再翻卡，按熟悉度反馈驱动间隔重复。 | front_word, back_meaning, self_rating, next_review | 用闪卡复习一组高频词，先回忆再翻面核对例句。 |
| ENG-020 · `new:scene_label` | 结合图像识词时使用；点场景部位读英文词，把词与实物/位置挂钩。 | scene_image, hotspot_labels, vocab_list | 在教室场景图上指出 desk, blackboard, window 并跟读。 |

### 对话与情景（新学 6，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-021 · `new:dialogue_branch` | 操练点餐口语时使用；按角色选择分支，关注礼貌用语与点餐表达。 | role, branch_options, next_turn, polite_note | 模拟餐厅点餐：顾客点菜、服务员应答，完成点单到结账流程。 |
| ENG-022 · `new:scenario_card` | 练问路指路时使用；结合地图选方向与位置表达，路线描述要连贯。 | map_context, direction_phrases, location_words | 从车站到图书馆，选一句问路和两句指路表达。 |
| ENG-023 · `new:scenario_card` | 练购物交际时使用；按询价还价推进，掌握价格与意愿表达。 | role, price_turns, bargain_phrases | 模拟买衣服：询问价格、还价并决定是否购买。 |
| ENG-024 · `new:roleplay_card` | 备面试口语时使用；按问答分支作答，注意正式语体与礼貌结构。 | interviewer, candidate, question_branches, formal_register | 准备一段自我介绍，并回答 Tell me about yourself 的追问。 |
| ENG-025 · `new:dialogue_fill` | 做对话题时使用；先看上下句功能，再选连贯得体的应答。 | dialogue_turns, response_options, function_label | 为一段邀请对话补全接受与婉拒的应答。 |
| ENG-026 · `new:register_pick` | 区分语体得当时使用；按对象和场合选正式或非正式表达。 | context, formality_options, register_note | 给“给教授邮件”和“给朋友留言”各选得体开头。 |

### 听力与发音（新学 4，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-027 · `new:phoneme_board` | 练音标认读时使用；听音标与例词，听音形对应，再跟读。 | phoneme_cards, example_words, audio_marker | 辨识 /iː/ 与 /ɪ/、/θ/ 与 /ð/ 并各配例词。 |
| ENG-028 · `new:stress_pick` | 定位单词重音时使用；先划音节，再把重音标到受读最重的音节。 | syllable_blocks, stress_marker, example | 标出 photograph / photography 的重音位置并跟读。 |
| ENG-029 · `new:shadow_beat` | 练语音语调时使用；句意群切块，按节拍跟读并滞后影子模仿。 | chunk_blocks, beat_marks, shadow_delay | 把长句切成意群，按停顿节拍跟读一遍。 |
| ENG-030 · `new:dictation` | 练听写拼写时使用；先听全词再补字母，拼错的词进入重复复习。 | heard_word, letter_slots, spelling_check | 听写一组高频词，补全字母并核对拼写。 |

### 阅读策略（新学 3，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-031 · `new:reading_strategy` | 找段落主旨时使用；先划主题句，再区分支撑细节，避免用细节代替主旨。 | topic_sentence, supporting_details, main_idea_options | 为一段说明文选出主题句与主旨概括。 |
| ENG-032 · `new:question_type` | 辨阅读题型时使用；先判断题型，细节题回原文定位，推断题找依据。 | question_cards, type_columns, evidence_anchor | 区分两道题哪些是细节题、哪些是推断题。 |
| ENG-033 · `new:long_sentence` | 拆解长难句时使用；先切句块找主干，再把定语状语挂回主干。 | sentence_blocks, core_frame, modifier_attached | 拆分一个含定语从句的长句，先找主干再还原修饰。 |

### 写作模板（新学 3，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| ENG-034 · `new:writing_template` | 搭应用文框架时使用；先套格式槽位，再填要点与套句，避免缺格式要素。 | template_slots, content_blocks, formula_phrases | 为一封建议信填充称呼、开头、建议要点与结尾。 |
| ENG-035 · `new:connector_sort` | 积累篇章衔接时使用；先按功能归类连接词，再在段落里恰当选用。 | connector_cards, function_columns, sentence_use | 把 however, therefore, for example, besides 按功能分类。 |
| ENG-036 · `flowchart` | 列段落提纲时使用；流程图节点排观点—支撑—结论，理清句序再成文。 | topic_node, support_nodes, closing_node | 为一个观点段搭建主题句—支撑句—结论句提纲。 |
