# 数学互动学习点台账 · 摘要

- 台账文件：`math_ledger.json`（subject=数学，target=100）
- 条目总数：**112**；其中 **new_learned（新学）= 106**，**inherited（继承 ATA 已有组件）= 6**，self_derived = 0。
- 新学指标只统计 `origin=new_learned`；继承条目保留可用但不计入新学点数。

## 一、子分类计数表

| 子分类 | new_learned | 最低要求 | inherited |
|---|---|---|---|
| 函数 | 10 | ≥10 | 2 |
| 平面几何 | 10 | ≥10 | 1 |
| 立体几何 | 10 | ≥10 | 1 |
| 三角函数 | 10 | ≥10 | 0 |
| 解析几何 | 10 | ≥10 | 0 |
| 概率统计 | 10 | ≥10 | 0 |
| 数列 | 10 | ≥10 | 1 |
| 不等式 | 10 | ≥10 | 1 |
| 平面向量 | 6 | ≥6 | 0 |
| 导数与变化率 | 8 | ≥8 | 0 |
| 复数 | 6 | ≥6 | 0 |
| 集合与常用逻辑 | 6 | ≥6 | 0 |

## 二、来源项目 ↔ 新学点数（来源证明）

| 来源项目 | 新学点数 | 继承点数 | 许可证 | 链接 / 备注 |
|---|---|---|---|---|
| jsxgraph | 66 | 0 | LGPL-3.0 或 MIT 双许可（本机 LICENSE.LGPL / LICENSE.MIT） | https://github.com/jsxgraph/jsxgraph |
| bn-lab-simulations | 10 | 0 | MIT（本机 LICENSE） | https://github.com/4mser/bn-lab-simulations |
| mathplotter (lofcz/mathplotter) | 9 | 0 | MIT（本机 LICENSE） | https://github.com/lofcz/mathplotter |
| MathInsight（数鉴） | 7 | 0 | CC BY-NC-ND 4.0（本机 LICENSE，NC：只借思路不拷代码） | 未核实（本机仓库未附远端链接） |
| manim (3Blue1Brown) | 4 | 0 | MIT（在线仓库 LICENSE 已核对） | https://github.com/ManimCommunity/manim |
| three.js | 3 | 0 | MIT（在线仓库 LICENSE 已核对） | https://github.com/mrdoob/three.js |
| D3.js | 3 | 0 | ISC（在线仓库 LICENSE 已核对） | https://github.com/d3/d3 |
| livebook（活页课本） | 3 | 0 | CC BY-NC-SA 4.0（本机 LICENSE，NC/SA：只借思路） | 未核实（本机仓库未附远端链接） |
| cn-math-taxonomy | 1 | 0 | CC BY-NC 4.0（本机 LICENSE，NC：只借思路） | 未核实（本机仓库未附远端链接） |
| ATA 内置组件（继承） | 0 | 6 | 项目自有（本地既有组件，非外部开源） | 本地仓库 AITutorAir/tutor/board.html（离线本地组件） |

> 说明：NC（非商业）/SA/GPL 类工程只借鉴交互思路，未拷贝代码；MIT/ISC/Apache 类可参考其实现。许可证以本机 LICENSE 文件或在线仓库 LICENSE 为准，查不到链接的标注“未核实”。

## 三、与现有 ATA widget 的对应关系

| 现有 widget | 覆盖的子分类 | 台账条目（继承） |
|---|---|---|
| `function_graph` | 函数 | MATH-107 |
| `function_slider` | 函数 | MATH-108 |
| `geometry` | 平面几何 | MATH-109 |
| `geometry3d` | 立体几何 | MATH-110 |
| `number_line` | 不等式 | MATH-111 |
| `flowchart` | 数列 | MATH-112 |

## 四、缺口：需新增的本地组件

以下组件在台账中以 `new:` 标注，现有 ATA widget 引擎尚未实现；实现时可参考对应开源工程：

| 待新增组件 | 用途 | 涉及条目 | 可参考来源 |
|---|---|---|---|
| `new:complex_plane` | 复平面上拖动点 z=a+bi，实部/虚部与对应向量坐标同步显示 | MATH-095, MATH-096, MATH-097, MATH-098, MATH-099, MATH-100 | bn-lab-simulations、jsxgraph |
| `new:dist_histogram` | 滑块调试验次数 n 与成功概率 p，二项分布直方图随参数重绘 | MATH-051, MATH-052, MATH-053, MATH-058 | D3.js、bn-lab-simulations、jsxgraph |
| `new:feasible_region` | 拖动约束直线，可行域为半平面交集，目标函数等值线平移找最优解 | MATH-073, MATH-077 | jsxgraph |
| `new:geometry3d_section` | 拖动截面与棱的交点，观察截面三角形/四边形/五边形形状随位置改变（在 geometry3d 基础上扩展截面平面） | MATH-022 | jsxgraph |
| `new:scatter_regression` | 拖动散点，最小二乘回归直线与相关系数实时更新 | MATH-054, MATH-055, MATH-060 | MathInsight（数鉴）、jsxgraph |
| `new:sequence_board` | 输入初值反复代入 f(x)，以蛛网折线展示收敛到不动点或发散 | MATH-008, MATH-061, MATH-062, MATH-063, MATH-064, MATH-065, MATH-067 | MathInsight（数鉴）、bn-lab-simulations、jsxgraph、mathplotter (lofcz/mathplotter) |
| `new:unit_circle` | 滑块转角度，单位圆上动点的横/纵坐标同步成为余弦线/正弦线 | MATH-031, MATH-039, MATH-092 | jsxgraph |
| `new:vector_board` | 拖动两向量起点与终点，平行四边形法则与三角形法则合成向量实时画出 | MATH-081, MATH-082, MATH-083, MATH-084, MATH-085, MATH-086 | jsxgraph |
| `new:venn_diagram` | 两集合韦恩图内拖动样本点，分区计数给出 P(A)、P(A∩B) 与条件概率 | MATH-057, MATH-101, MATH-105, MATH-106 | MathInsight（数鉴）、cn-math-taxonomy、jsxgraph |


---

# 物理 / 化学互动学习点台账 · 摘要（本阶段新增）
> 本追加节与上方数学台账并列；新学指标只统计 `origin=new_learned`，继承条目保留可用但不计入新学点数。

## 物理
- 台账文件：`physics_ledger.json`（subject=物理，target=54）
- 条目总数 **57**；**new_learned（新学）= 55**，**inherited（继承 ATA 已有组件）= 2**，self_derived = 0。

### 一、子分类计数表

| 子分类 | new_learned | 最低要求 | inherited |
|---|---|---|---|
| 力学/受力分析 | 10 | ≥10 | 1 |
| 运动学与抛体 | 6 | ≥6 | 0 |
| 碰撞与动量 | 6 | ≥6 | 0 |
| 电路与电磁 | 11 | ≥10 | 1 |
| 光学 | 8 | ≥8 | 0 |
| 声学与波 | 6 | ≥6 | 0 |
| 热学 | 4 | ≥4 | 0 |
| 其他 | 4 | ≥4 | 0 |

### 二、来源项目 ↔ 新学点数（来源证明）

| 来源项目 | 新学点数 | 继承点数 | 许可证 | 链接 / 备注 |
|---|---|---|---|---|
| livebook | 22 | 0 | CC BY-NC-SA 4.0（本机 LICENSE，NC/SA：只借思路） | 未核实（本机仓库未附远端链接） |
| bn-lab | 11 | 0 | MIT（本机 LICENSE，Copyright (c) 2026 B&N Solutions） | https://github.com/4mser/bn-lectures |
| sciencelab3d | 9 | 0 | MIT（本机 LICENSE，Copyright (c) 2026 Rudra Sarker） | https://github.com/rudra496/sciencelab3d |
| phet-collision | 4 | 0 | PhET，本地无 LICENSE，未核实（按 PhET CC-BY-NC） | https://phet.colorado.edu/sims/html/collision-lab/latest/collision-lab_en.html |
| phet-projectile | 3 | 0 | PhET，本地无 LICENSE，未核实（按 PhET CC-BY-NC） | https://phet.colorado.edu/sims/html/projectile-motion/latest/projectile-motion_en.html |
| circuit-simulator | 2 | 0 | EPL-1.0（本机 LICENSE） | https://github.com/circuitsim/circuit-simulator |
| jsxgraph | 1 | 0 | LGPL-3.0 或 MIT 双许可（本机 LICENSE.LGPL / LICENSE.MIT） | https://github.com/jsxgraph/jsxgraph |
| mathplotter | 1 | 0 | MIT（本机 LICENSE，Copyright (c) 2024 Matěj Štágl） | 未核实（本机仓库未附远端链接） |
| phet-cck-dc | 1 | 0 | PhET 设计文档，本地无 LICENSE，未核实（按 PhET CC-BY-NC） | https://phet.colorado.edu/ |
| circuitjs1 | 1 | 0 | GPL-2.0（本机 COPYING.txt；只借思路，不拷代码） | http://www.falstad.com/circuit/ |
| ATA | 0 | 2 | 项目自有（本地既有离线组件，非外部开源） | 本地仓库 AITutorAir/tutor/board.html |

## 化学
- 台账文件：`chemistry_ledger.json`（subject=化学，target=54）
- 条目总数 **56**；**new_learned（新学）= 54**，**inherited（继承 ATA 已有组件）= 2**，self_derived = 0。

### 一、子分类计数表

| 子分类 | new_learned | 最低要求 | inherited |
|---|---|---|---|
| 原子结构/分子结构 | 8 | ≥8 | 0 |
| 化学平衡 | 8 | ≥8 | 0 |
| 滴定与溶液 | 8 | ≥8 | 1 |
| 反应速率 | 6 | ≥6 | 0 |
| 晶体结构 | 6 | ≥6 | 1 |
| 电化学 | 8 | ≥8 | 0 |
| 有机/官能团 | 6 | ≥6 | 0 |
| 元素周期律/周期表 | 4 | ≥4 | 0 |

### 二、来源项目 ↔ 新学点数（来源证明）

| 来源项目 | 新学点数 | 继承点数 | 许可证 | 链接 / 备注 |
|---|---|---|---|---|
| sciencelab3d | 26 | 0 | MIT（本机 LICENSE，Copyright (c) 2026 Rudra Sarker） | https://github.com/rudra496/sciencelab3d |
| livebook | 25 | 0 | CC BY-NC-SA 4.0（本机 LICENSE，NC/SA：只借思路） | 未核实（本机仓库未附远端链接） |
| future-pt | 3 | 0 | MIT（本机 LICENSE，Copyright (c) 2025 SeanWong17） | https://github.com/SeanWong17/Future-Style-Periodic-Table |
| ATA | 0 | 2 | 项目自有（本地既有离线组件，非外部开源） | 本地仓库 AITutorAir/tutor/board.html |
