# 语文互动技能目录（注入大模型）

> 配套台账：`chinese_ledger.json`；条目总数 36，new_learned=34，inherited=2，self_derived=0。

## 调用契约

- 答案讲完思路后，在**最后一步**附一个 ```widget JSON 代码块，驱动白板互动组件。
- JSON 的 `type` 取下表组件名（现有通用组件：`flowchart` / `number_line` / `geometry` / `function_graph` / `function_slider` / `geometry3d`；待新增组件以 `new:` 前缀标注）。
- 条目 id、完整参数与 `widget_json` 示例见同目录 ledger JSON；只在题面确实需要直观操作/拖拽辨析时挂载，不为每道题硬塞组件。
- 组件纯离线本地渲染，不联网；示例题面采用统编版常见篇目，不得使用真实学生作业。
- 交互方式（拖动 / 点击切换 / 时间轴 / 卡片翻转 / 选择分支）以各条目 `interaction` 字段为准。

## 组件清单（按子分类）

### 古诗词（新学 8，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-001 · `new:poem_timeline` | 讲诗词源流、朝代背景时使用；拖动朝代看代表作，按时间轴串起发展脉络。 | dynasty_axis, poem_nodes, author_labels | 结合统编版《登高》《琵琶行》，做一条唐代诗歌时间线，标出作者与代表篇目。 |
| CHN-002 · `new:imagery_tag` | 分析意象与情感时使用；先把意象贴到诗句，再归纳意象常寄寓的情感。 | imagery_tags, poem_cards, emotion_anchor | 给《江城子·密州出猎》《水调歌头》中的意象归类，并说明各自寄托的情感。 |
| CHN-003 · `new:emotion_curve` | 赏析抒情诗情感脉络时使用；逐句标情绪点，连成曲线看转折与递进。 | line_anchors, emotion_scale, curve_points | 为《琵琶行》从“浔阳江头夜送客”到“同是天涯沦落人”画出情感变化曲线。 |
| CHN-004 · `new:journey_map` | 结合写作背景理解“贬谪、行旅”诗时使用；地图连线看行踪，节点关联诗句。 | place_nodes, route_line, poem_at_node | 标出苏轼一生主要行迹（眉山—黄州—惠州—儋州），并各配一句相关诗词。 |
| CHN-005 · `new:poem_reading` | 诵读、正音、疏通字义时使用；先自主朗读，点击字再看拼音注释，避免先入为主。 | pinyin, inline_note, flip_card | 标注《离骚》节选的生僻字音，难字点击显示注释。 |
| CHN-006 · `new:couplet_match` | 名句默写巩固时使用；上下句拖拽配对，配对后回看出处与作者。 | upper_cards, lower_cards, source_label | 将“长风破浪会有时”“出师未捷身先死”等名句与下句配对并标注篇目。 |
| CHN-007 · `new:author_card` | 整理作家作品常识时使用；翻卡自测作者、代表作与风格，记不牢再翻面对照。 | author_face, work_face, style_tags, flip | 制作李白、杜甫、白居易三面卡片：生平、代表作、风格各一面。 |
| CHN-008 · `new:genre_filter` | 区分体裁流派时使用；勾选条件筛选篇目，观察同类作品的共同题材与风格。 | genre_filters, school_filters, poem_list | 筛出边塞诗与婉约词各三首，说明题材与语言风格差异。 |

### 文言文（新学 8，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-009 · `new:classical_word` | 梳理一词多义实词时使用；先在句中推断，再切换义项核对翻译。 | target_word, sense_list, translation_by_sense | 分析《鸿门宴》中“谢”的多个义项，逐义项给出句中译法。 |
| CHN-010 · `new:function_particle` | 辨析虚词用法时使用；先判词性与作用，再点选用法，例句印证。 | particle, usage_options, function_label | 辨析《师说》中“其”的代词、语气词等不同用法。 |
| CHN-011 · `new:word_class` | 识别词类活用时使用；先找活用词，标类型，再给出使动/意动等译法。 | 活用成分, usage_type, rendering | 标出《鸿门宴》“项伯杀人，臣活之”中“活”的活用类型与译法。 |
| CHN-012 · `new:sense_compare` | 积累古今异义词时使用；左右对照连线，说出扩大/缩小/转移/感情色彩变化。 | ancient_senses, modern_sense, evolution_note | 对照“妻子、交通、行李”的古义与今义。 |
| CHN-013 · `new:jiazi_flag` | 整理通假字时使用；圈出通假字连本字，核对读音与字义。 | jiazi, benzi, pronunciation, meaning | 辨认《劝学》“君子生非异也”中的通假字并写出本字。 |
| CHN-014 · `new:syntax_reorder` | 识别特殊句式时使用；先归类型，再把倒装成分还原成现代汉语语序。 | example_cards, pattern_labels, normal_order | 将“大王来何操”“不拘于时”分别归类并还原语序。 |
| CHN-015 · `new:punctuation_drop` | 练习文言断句时使用；先按标志词和对称结构拖停顿，再通读验证。 | raw_sentence, pause_marks, signals | 为《师说》节选画出停顿斜线，标注依据的虚词标志。 |
| CHN-016 · `new:translation_pair` | 落实直译时使用；先逐词配对，再串成通顺译文，补出省略成分。 | source_tokens, target_tokens, aligned | 把《劝学》“学不可以已”逐词对应并连成译文。 |

### 现代文阅读（新学 3，继承 1）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-017 · `flowchart` | 梳理文章整体结构时使用；流程图节点代表段落，边表示总分/递进/转折关系。 | paragraph_nodes, relation_edges, structure_label | 用结构图呈现一篇议论散文的开头、三个分论点与结尾的关系。 |
| CHN-018 · `flowchart` | 梳理论证思路时使用；沿论点→论据→论证方法成链，看清推理方向。 | claim_nodes, evidence_nodes, method_labels | 画出《拿来主义》的论证链条：提出问题—分析问题—得出结论。 |
| CHN-019 · `new:rhetoric_compare` | 辨析修辞手法与表达效果时使用；左右对照卡片，说清构成与效果差别。 | rhetoric_a, rhetoric_b, effect_notes | 对比《荷塘月色》中比喻与通感的构成和表达效果。 |
| CHN-020 · `new:paragraph_map` | 分析段落作用时使用；先判断内容，再拖到对应功能位，从结构与内容两方面作答。 | paragraph_cards, function_slots, role_notes | 为文中画线段落判断是铺垫、过渡还是总结，并说明作用。 |

### 成语与病句（新学 4，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-021 · `new:idiom_match` | 积累成语典故时使用；先连出处，再看本义引申义，避免望文生义。 | idiom_cards, source_cards, meaning | 将“完璧归赵、破釜沉舟、卧薪尝胆”与对应的历史人物/出处配对。 |
| CHN-022 · `new:idiom_tone` | 辨析成语感情色彩时使用；先归褒贬中性，再记住搭配对象与适用语境。 | idiom_cards, tone_columns, register_note | 判断“处心积虑、殚精竭虑、无微不至”的感情色彩并各造一句。 |
| CHN-023 · `new:病句_flag` | 识别病句病因时使用；先圈可疑部位，再对病因，不要凭语感直接改。 | problem_spot, cause_options, diagnosis | 诊断“通过这次活动，使我明白了团结的重要性”的病因。 |
| CHN-024 · `new:病句_fix` | 动手修改病句时使用；按病因调整语序或补删成分，改后对照规范句。 | word_blocks, drop_slots, corrected_sentence | 修改“我们要认真克服并发现学习中的问题”的语序不当。 |

### 作文结构（新学 4，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-025 · `new:outline_drag` | 搭建作文提纲时使用；先定中心论点，再拖分论点与论据到框架，调整顺序。 | thesis_card, support_cards, outline_slots | 为“青年与担当”一题列提纲：中心论点、三个分论点与对应论据。 |
| CHN-026 · `new:evidence_card` | 择取作文素材时使用；按主题分组浏览，卡面标注适用角度，避免一例多用套。 | theme_groups, material_cards, angle_tags | 从“奋斗”主题素材库选两例，分别支撑不同分论点。 |
| CHN-027 · `new:argument_pair` | 训练论据扣论点时使用；先匹配论据，再写分析句把事例与论点扣紧。 | claim_cards, evidence_cards, analysis_link | 为“坚持方能成功”匹配论据，并补一段因果分析。 |
| CHN-028 · `new:opening_card` | 打磨首尾时使用；按类型挑选开头结尾示例，结合题目改写，避免套用模板句。 | opening_types, ending_types, sample_lines | 为同一作文题写两种开头（设问式、引用式）和一种呼应式结尾。 |

### 文学常识（新学 3，继承 1）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-029 · `number_line` | 定位作家时代时使用；年代轴上摆作家节点，比较先后并关联所处朝代。 | year_axis, author_markers, era_labels | 在年代轴上排出孔子、屈原、司马迁、杜甫的先后顺序。 |
| CHN-030 · `new:genre_graph` | 梳理作家关系时使用；节点连线表示师承流派，看群体而非孤立记忆。 | author_nodes, relation_edges, school_labels | 画出唐宋八大家的师承与关系图。 |
| CHN-031 · `new:work_dynasty` | 记作品朝代文体时使用；先归朝代再标文体，与作者信息一并记忆。 | work_cards, dynasty_columns, genre_labels | 将《离骚》《桃花源记》《阿房宫赋》《天净沙·秋思》归入对应朝代与文体。 |
| CHN-032 · `new:literature_card` | 掌握文体常识时使用；翻卡自测特征与代表作，记混再翻面核对。 | genre_face, feature_face, example_face, flip | 制作近体诗（律诗/绝句）、词、赋三张文体常识卡。 |

### 语言运用（新学 4，继承 0）

| 条目 id · 组件 | 用法（skill_text） | 典型参数 | 示例题面 |
|---|---|---|---|
| CHN-033 · `new:usage_choice` | 判断复句关系时使用；先找关联词，再定关系，去掉关联词重读验证。 | compound_sentence, relation_options, connector | 判断“虽然……但是……”“只要……就……”各属于什么复句关系。 |
| CHN-034 · `new:order_drag` | 做语句排序题时使用；先找总起句，按指代与过渡语排序，通读衔接。 | sentence_cards, target_slots, cohesion_signals | 给一段说明文字的句子排序，标出起衔接作用的过渡词。 |
| CHN-035 · `new:register_pick` | 训练语言得当时使用；按对象与场合选谦敬辞，区分口语与书面语体。 | context, polite_options, register_note | 给“邀请老师”“向长辈请教”各选一组得体用语。 |
| CHN-036 · `new:glyph_pick` | 正音正形时使用；先据词义定多音字读音，据形旁辨形近字。 | multi_pronunciation, near_shape, correct_option, basis | 辨析“处、薄”的多音字读音，以及“葺/茸、炙/灸”的字形。 |
