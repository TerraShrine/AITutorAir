# 化学互动技能目录（注入大模型）

## 调用契约

- 答案讲完思路后，在**最后一步**附一个 ```widget JSON 代码块，驱动白板互动组件。
- JSON 字段 `type` 取下列组件 id（现有组件：circuit / chemistry_lab / periodic_table / geometry3d / function_graph / function_slider；待新增组件以 `new:` 前缀标注）。
- 参数与示例见同名 ledger 同 id 条目；只在题面确实需要直观验证/拖动观察时挂载，不为每道题硬塞组件。
- 组件纯离线本地渲染，不联网；示例题面不得使用真实学生作业。

## 组件清单（按子分类）

### 原子结构/分子结构（新学 8，继承 0）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:atomic_model` | 讲原子的核式结构与电子层时挂载；Z 拖动看壳层电子数与排布，对照电子组态。 | z, showShells | 画出碳（Z=6）的核外电子排布，指出最外层电子数。 |
| `new:atomic_model` | 讲同位素与原子构成时挂载；中子数改变得同位素，电子数改变得离子。 | protons, neutrons, electrons | 某元素质子 6、中子 8、电子 6，写出质量数与原子种类，判断是否中性。 |
| `new:bonding` | 讲离子键形成时挂载；电子转移分步看阴阳离子，ΔEN>1.7 倾向离子键。 | bondType, step | 用电子转移说明 NaCl 中 Na⁺、Cl⁻ 如何形成，指出配位数为 6。 |
| `new:bonding` | 讲共价键与分子构型时挂载；共用电子对成键，键角与折线形决定分子极性。 | bondType, molecule | 说明水分子为什么是折线形而不是直线形，O-H 键是否为极性键。 |
| `new:bonding` | 讲化学键分类时挂载；三种键型切换对照，金属键由自由电子把阳离子维系在一起。 | bondType | 金属键与离子键、共价键在电子归属上有什么不同？ |
| `new:molecule3d` | 讲分子立体构型时挂载；3D 旋转看原子连接与键角，可对照平面结构式。 | molecule, rotation | 旋转甲烷球棍模型，指出碳原子与四个氢原子的空间排布。 |
| `new:bonding` | 讲分子极性判断时挂载；键极性矢量叠加，对称结构可抵消为非极性分子。 | centerAtom, terminalAtom | CO₂ 与 H₂O 都是极性键构成，为什么 CO₂ 是非极性分子？ |
| `new:atomic_model` | 讲电子云概念时挂载；由玻尔轨道过渡到电子云，看电子在壳层内的概率分布。 | z, view | 电子云图上的疏密代表什么？为什么说电子没有确定的轨道？ |

### 化学平衡（新学 8，继承 0）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:equilibrium` | 讲浓度影响平衡时挂载；增反应物平衡右移，颜色变化反映生成物浓度增减。 | reactantConc, productConc | 增大 FeCl₃ 浓度，溶液颜色如何变？平衡向哪个方向移动？ |
| `new:equilibrium` | 讲压强影响平衡时挂载；加压平衡向分子数减少方向移动，先看体积压缩再看平衡移动。 | pressure, gasMolesDelta | 加压时注射器内颜色先变深后变浅，为什么？平衡向哪端移动？ |
| `new:equilibrium` | 讲温度影响平衡时挂载；升温平衡向吸热方向移动，标注反应焓变方向。 | temperature, enthalpySign | 正反应放热，升温后平衡向哪端移动？体系颜色如何变化？ |
| `new:equilibrium` | 讲平衡常数与转化率时挂载；K 只随温度变，转化率随初始浓度与计量数变化。 | initialConc, stoich, K | 恒温下增大反应物初始浓度，平衡常数 K 变不变？转化率如何变？ |
| `new:equilibrium` | 讲弱电解质电离平衡时挂载；弱酸部分电离，同浓度下 pH 较高、导电较弱。 | acidType, concentration | 同浓度盐酸与醋酸，哪个 pH 更小？醋酸稀释时电离度如何变？ |
| `new:precipitation` | 讲沉淀溶解平衡时挂载；沉淀向更难溶（Ksp 更小）方向转化，颜色随产物变化。 | sequence | 为什么 AgCl 能转化为 AgI 而 AgI 不易转回 AgCl？ |
| `new:equilibrium` | 讲盐类水解时挂载；升温促进水解，弱酸强碱盐显碱性、弱碱强酸盐显酸性。 | saltType, concentration, temperature | FeCl₃ 溶液为什么显酸性？升温后水解程度增大还是减小？ |
| `new:equilibrium` | 讲勒夏特列原理总览时挂载；三因素分别拖动，看平衡向削弱外界改变的方向移动。 | conc, pressure, temperature | 综合加压、降温、增反应物，平衡分别向哪个方向移动？ |

### 滴定与溶液（新学 8，继承 1）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:titration_curve` | 讲中和滴定曲线时挂载；体积拖动看 pH 缓变到突跃，当量点位置由浓度比决定。 | volume, acidConc, baseConc | 强酸滴定强碱，当量点 pH 是多少？曲线哪一段出现陡直突跃？ |
| `new:titration_curve` | 讲指示剂选择时挂载；不同指示剂变色区间不同，需落在滴定突跃范围内。 | indicator, ph | 强酸强碱滴定时酚酞与甲基橙分别在什么 pH 变色？哪个更接近当量点？ |
| `new:titration_curve` | 讲浓度与当量点关系时挂载；浓度比决定当量点体积，曲线位置随浓度平移。 | acidConc, baseConc | 酸浓度加倍、碱浓度不变，当量点消耗碱体积变为多少？ |
| `new:titration_curve` | 讲滴定操作读数时挂载；逐滴加入看 pH 微调，突跃附近放慢滴速便于读数。 | dripSpeed, manualDrip | 接近当量点时为什么要逐滴加入？过快滴加会造成什么误差？ |
| `new:acid_base` | 讲酸碱中和反应时挂载；酸型切换看元数差异，浓度拖动看中和进度与 pH。 | acidType, acidConc, baseConc | 等物质的量 HCl 与 H₂SO₄ 中和所需 NaOH 量是否相同？为什么？ |
| `new:conductivity` | 讲电解质导电条件时挂载；自由移动离子是导电关键，固体离子受晶格束缚不导电。 | state, ionCount | 为什么 NaCl 固体不导电而溶于水后导电？离子在溶液中如何移动？ |
| `new:solution_dilution` | 讲溶液稀释计算时挂载；稀释前后溶质不变，浓度与体积成反比。 | initialConc, initialVolume, waterAdded | 100 mL 0.5 mol/L 溶液加水到 250 mL，求稀释后浓度。 |
| `new:ion_coexistence` | 讲离子共存判断时挂载；生成沉淀、气体、弱电解质或络合物的离子不能大量共存。 | ions | Ag⁺ 与 Cl⁻ 能否在溶液中大量共存？指出生成的沉淀。 |
| `chemistry_lab` | 既有实验台组件直接复用；本条目为继承能力，不计新学点数。 | preset | 用现有化学实验台演示 CuSO₄ 与 NaOH 生成蓝色沉淀。 |

### 反应速率（新学 6，继承 0）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:reaction_rate` | 讲浓度对反应速率影响时挂载；浓度增大单位体积活化分子数增多，反应加快。 | reactantConc, time | 增大 Na₂S₂O₃ 浓度，出现浑浊的时间变短还是变长？为什么？ |
| `new:reaction_rate` | 讲温度对速率影响时挂载；升温活化分子百分数增大，反应速率显著加快。 | temperature | 升温后反应速率为什么加快？从有效碰撞和活化分子角度解释。 |
| `new:energy_profile` | 讲活化能与反应速率时挂载；能垒高低对应活化能，峰高越大反应越难进行。 | activationEnergy, energyReleased | 活化能大小如何影响反应速率？吸热与放热反应在能量图上如何区分？ |
| `new:energy_profile` | 讲催化剂作用机理时挂载；催化剂参与中间步骤、降低活化能，反应后再生不被消耗。 | step, catalyst | 催化剂在反应前后质量和化学性质是否改变？它改变反应焓变吗？ |
| `new:reaction_rate` | 讲接触面积对速率影响时挂载；粉末比块状接触面大，反应更快。 | granularity | 煤粉比煤块更容易燃烧，从接触面积角度解释。 |
| `new:reaction_rate` | 讲反应进程计量时挂载；随进程反应物消耗、生成物生成，按计量数比例消长。 | progress | 反应进行到一半时，消耗反应物与生成生成物的物质的量之比等于什么？ |

### 晶体结构（新学 6，继承 1）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:crystal_cell` | 讲金属晶体堆积时挂载；四类晶胞配位数/堆积率对照，旋转看原子排布。 | latticeType | FCC 与 BCC 的配位数各是多少？哪种堆积更紧密？ |
| `new:crystal_cell` | 讲配位数概念时挂载；点击中心原子，最近邻个数即配位数，对照晶胞模型。 | selectedAtom | 在 BCC 晶胞中体心原子周围有几个最近邻？ |
| `new:crystal_cell` | 讲离子晶体结构时挂载；阴阳离子交替配位 6:6，晶格向三维延伸。 | latticeType, ions | NaCl 晶体中每个 Na⁺ 周围有几个 Cl⁻？晶体中是否存在单个 NaCl 分子？ |
| `new:crystal_cell` | 讲金属密堆积时挂载；FCC 与 HCP 堆积率均 74%，层叠顺序不同。 | latticeType, layer | FCC 与 HCP 密堆积的空间利用率各是多少？堆垛顺序有何不同？ |
| `new:crystal_cell` | 讲原子晶体结构时挂载；金刚石为四面体网状，碳碳键强决定其高硬度。 | latticeType | 金刚石中每个碳原子与几个相邻碳成键？属于什么晶体类型？ |
| `new:crystal_cell` | 讲晶胞均摊法时挂载；不同位置原子按份额分摊，求和得晶胞净原子数。 | corner, edge, face, center | 某晶胞顶点 8 个、体心 1 个原子，用均摊法算晶胞净原子数。 |
| `geometry3d` | 既有三维组件直接复用；本条目为继承能力，不计新学点数。 | vertices | 用现有三维组件旋转展示一个晶胞结构。 |

### 电化学（新学 8，继承 0）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:galvanic_cell` | 讲原电池构成时挂载；活泼金属作负极失电子，电子经外电路流向正极。 | electrodeA, electrodeB, electrolyte | Zn-Cu 原电池中哪个是负极？电子沿导线向哪个方向流动？ |
| `new:galvanic_cell` | 讲盐桥作用时挂载；盐桥离子迁移维持电中性，使电池持续放电。 | saltBridge, electrolyteA, electrolyteB | 盐桥中的离子分别向哪个半电池移动？去掉盐桥电流会怎样？ |
| `new:electrolytic_cell` | 讲电解池原理时挂载；阳极氧化、阴极还原，产物随电解质离子种类不同。 | electrolyte | 电解 CuSO₄ 溶液时两极各析出什么？写出阴极电极反应。 |
| `new:electrolytic_cell` | 讲电解电压影响时挂载；达到分解电压后电解进行，电压增大产物生成加快。 | voltage, electrolyte | 外加电压低于分解电压时电极上有明显产物吗？为什么？ |
| `new:electrolytic_cell` | 讲电解过程分步时挂载；从接线到产气逐步观察，对应电极反应发生顺序。 | step | 电解水时先看到什么、后看到什么？两步电子与离子如何移动？ |
| `new:electrode_map` | 讲电极名称判断时挂载；原电池分正负极、电解池分阴阳极，电子与离子走向分清。 | cellType | 电解池中接电源正极的是阴极还是阳极？溶液中阳离子向哪极移动？ |
| `new:galvanic_cell` | 讲金属活动性与电极判断时挂载；活动性相差越大电势差越大，负极失电子被氧化。 | electrodeA, electrodeB | Mg 与 Fe 组成原电池，哪个作负极？电子流向哪一极？ |
| `new:electrolytic_cell` | 讲电解典型实例时挂载；CuCl₂ 电解阴极析铜、阳极放氯，需外接电源做功。 | electrolyte, product | 电解 CuCl₂ 时阴极为什么析出铜而不是放出氢气？写出两极反应。 |

### 有机/官能团（新学 6，继承 0）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `new:organic_model` | 讲烷烃卤代取代反应时挂载；氢被氯逐步取代，条件为光照，产物为混合物。 | reaction, step | 甲烷与氯气光照下取代，每一步取代掉几个氢？产物有哪些？ |
| `new:organic_model` | 讲烯烃加成反应时挂载；双键打开断 π 键，两原子分别加到不饱和碳上。 | reaction, step | 乙烯使溴的四氯化碳溶液褪色，发生的是什么反应？产物结构如何？ |
| `new:organic_model` | 讲醇的催化氧化时挂载；去氢氧化，羟基变为醛基，Cu/Ag 作催化剂。 | reaction, step | 乙醇氧化生成乙醛，哪个官能团转化为哪个官能团？反应条件是什么？ |
| `new:organic_model` | 讲醇的消去反应时挂载；脱去小分子水形成双键，注明温度与浓硫酸条件。 | reaction, step | 乙醇消去反应脱去什么小分子？生成的有机产物是什么？ |
| `new:organic_model` | 讲酯化反应机理时挂载；酸脱羟基醇脱氢，产物为酯和水，浓硫酸催化吸水。 | reaction, step | 酯化反应中羧酸和醇分别脱去什么？生成的酯基结构如何？ |
| `new:molecule3d` | 讲同分异构与立体构型时挂载；同一分子式可搭出不同结构，对照平面结构式。 | formula | 用球棍模型搭建 C₂H₆O，能摆出几种不同结构？各含什么官能团？ |

### 元素周期律/周期表（新学 4，继承 0）

| 组件 id | 用法 | 典型参数 | 示例题面关键词 |
|---|---|---|---|
| `periodic_table` | 讲周期表结构与元素信息时挂载；点击元素读族周期与电子排布，对应既有周期表组件。 | highlight, selected | 点击钠元素，指出它所在的周期、族与最外层电子数。 |
| `new:trend_map` | 讲元素周期律递变时挂载；切换电负性/半径/电离能，看色阶沿族与周期的走向。 | metric | 同周期从左到右原子半径如何变化？电负性呢？ |
| `new:trend_map` | 讲相邻元素性质比较时挂载；同族/同周期两元素对照，性质递变与位置对应。 | elementA, elementB | 比较 Li 与 Na 的金属性强弱，并从电子层数角度解释。 |
| `new:atomic_model` | 讲位置-结构-性质关系时挂载；周期数=电子层数，主族序数=最外层电子数。 | z | 某元素电子排布 2,8,7，它在第几周期第几族？属于哪类元素？ |
