# License 审计报告 — AITutorAir (ATA)

- 审计日期：2026-12-27
- 审计范围：本仓库内参考 / 借鉴 / 引入的开源代码、JS 资产、字体、语音模型、Python 依赖、本地知识库与技能文档、素材图片。
- 审计方法：本地 `grep` 依赖声明与源码引用 → 读取仓库内已有 LICENSE/NOTICE 文件 → 对照 PyPI 包元数据与上游 GitHub 仓库核实 license → 给出再分发与署名结论。
- 结论摘要：**未发现阻止开源再分发的不兼容项（GPL/AGPL/研究许可）被静态打包发布**；一处 LGPL-3.0 绑定（PySide6）已记录义务说明；第三方教材版权内容（本地知识库）已从公开仓库排除；上游 Apache-2.0 基线保留署名。

---

## 1. 审计结论总览

| 判定 | 数量 | 说明 |
| :--- | :---: | :--- |
| 兼容，可再分发（保留署名） | 12 | Apache-2.0 / MIT / BSD / OFL 类，允许开源再分发 |
| 兼容，但需注意许可证义务 | 1 | PySide6 LGPL-3.0（动态调用，非静态链接；商业闭源构建需评估 Qt 商业授权） |
| 不随公开仓库分发（本地/灵感参考） | 4 | 教材知识库、个人讲义、语音样例、个人会话截图 |
| 待主控/维护者复核 | 2 | 界面截图是否含个人信息；skills 文档与上游教学方法的重合度 |

---

## 2. 逐项审计表

### 2.1 代码与框架基线

| 名称 | 用途 | 来源 URL | 版本 | License | 允许再分发？ | 署名要求 | 结论 | 替代方案 |
| :--- | :--- | :--- | :--- | :--- | :---: | :--- | :--- | :--- |
| MiniSkydive 上游基线 | 本地实时语音/视觉 agent 运行时基础（`src/skydive_agent/`、`app/`、`linux/`、`windows/`、`android/`、`plugin/`） | https://github.com/MiG-NJU/MiniSkydive | 本地快照 | Apache-2.0 | 是 | 保留原版权与 Apache-2.0 声明；改编部分标注 | 保留，THIRD_PARTY_NOTICES §1 已署名 | 如需完全独立基线，可后续逐步替换为自研 agent 调度层 |
| KaTeX | 解题板公式渲染（`tutor/assets/katex/`） | https://github.com/KaTeX/KaTeX | 0.19.2 | MIT | 是 | 保留版权声明；已随包附带 | 保留 | MathJax（Apache-2.0，体积更大） |
| three.js | 上游 arena 基准 3D 场景 | https://threejs.org | 仓库内 r 版本 | MIT | 是 | 保留 LICENSE（`skydive-arena/robot/THREE-LICENSE.txt`） | 保留于 arena 子目录 | 自研 Canvas 3D（本项目 `geometry3d.js` 已采用纯 Canvas2D 自研） |
| MuJoCo bundle | 上游 arena 物理仿真 | https://github.com/google-deepmind/mujoco | 3.x | Apache-2.0 | 是 | 保留 LICENSE（`MUJOCO-LICENSE.txt`） | 保留于 arena 子目录 | 如不公开基准可整体移出 `skydive-arena/` |
| Noto Sans 字体 | arena 排版字体 | https://fonts.google.com/noto | — | SIL OFL 1.1 | 是 | 保留 OFL 文本（`NOTO-LICENSE.txt`），不得单独售卖字体 | 保留于 arena 子目录 | 系统字体回退 |
| franc | arena 语种检测 | https://github.com/wooorm/franc | 5.x | MIT | 是 | 见 `skydive-arena/desk/franc-license.txt` | 保留 | — |
| @flatten-js/interval-tree | arena 几何索引 | https://github.com/alexbol99/flatten-interval-tree | 1.1.3 | MIT | 是 | 见 `desk/notices.txt` | 保留 | — |
| @floating-ui/core | arena 浮层定位 | https://floating-ui.com | 1.8.0 | MIT | 是 | 见 `desk/notices.txt` | 保留 | — |

### 2.2 Python 运行依赖（wheel 不随仓库分发，仅记录义务）

| 包 | License（PyPI 元数据核实） | 再分发结论 |
| :--- | :--- | :--- |
| httpx | BSD-3-Clause | 兼容，pip 安装即可 |
| NumPy 2.5.5 | BSD-3-Clause（部分 0BSD/MIT/Zlib/CC0-1.0） | 兼容 |
| onnxruntime 1.23.2 | MIT | 兼容 |
| Pillow 13.0.0 | MIT-CMU (HPND) | 兼容 |
| pydantic | MIT | 兼容 |
| python-multipart | Apache-2.0 | 兼容 |
| sherpa-onnx 2.0.4 | Apache-2.0 | 兼容 |
| sounddevice 0.5.6 | MIT | 兼容 |
| Starlette | BSD-3-Clause | 兼容 |
| Uvicorn | BSD-3-Clause | 兼容 |
| websockets | BSD-3-Clause | 兼容 |
| pyobjc (Quartz / ApplicationServices) | MIT | 兼容（仅 macOS） |
| OpenCV (opencv-python-headless 5.1.0.95) | Apache-2.0 | 兼容 |
| **PySide6** | **LGPL-3.0-only OR GPL-2.0-only OR GPL-3.0-only**（wheel 为 LGPL-3.0） | **条件兼容**：见下节义务说明 |

#### PySide6 / Qt LGPL-3.0 义务说明

- 本项目通过 Python `import PySide6` 动态调用 Qt 绑定，未把 PySide6 静态链接进自有二进制，也未修改 PySide6 本身；
- LGPL-3.0 允许在 LGPL 边界之外再分发我们自己的代码，但要求：本项目源码可用、用户可替换 LGAL 库版本；
- 若未来做**闭源商业静态打包**，需评估 Qt 商业授权（https://www.qt.io/licensing/）；
- 替代方案：Tkinter（Python 标准库，PSF）或 PySide6 → 自研 Web 前端方案，可彻底规避 LGPL 义务。**本轮不改运行代码，仅列为待办评估。**

### 2.3 语音 / 识别模型

| 组件 | 用途 | License | 再分发结论 |
| :--- | :--- | :--- | :--- |
| SenseVoiceSmall 权重 | 本地流式 ASR | FunASR Model Open Source License Agreement v1.1（允许商用，须署名、保留 SenseVoiceSmall 名称） | **权重不随仓库分发**；本地离线使用时自行下载；模型卡署名见 https://github.com/FunAudioLLM/SenseVoice |
| SenseVoice 源码 | ASR 实现参考 | MIT | 不复制，仅参考 |
| Silero VAD | 本地语音活动检测 | MIT（https://github.com/snakers4/silero-vad） | 模型文件本地下载，不打包进公开仓库 |
| 云端 LLM（默认 DeepSeek 兼容端点） | 解题/对话推理 | 服务条款由提供商约定；本仓库不分发权重与训练数据 | 用户自备 key，按平台 ToS 使用 |

### 2.4 本地知识库与技能文档（版权敏感项）

| 项目 | 内容 | 风险判定 | 处置 |
| :--- | :--- | :--- | :--- |
| `knowledge/chunks.jsonl`（约 9.7M） | 教材正文切片 + 个人错题讲义 | 第三方教材（人教版/沪教版/沪科技版等）版权归各出版社；公开再分发存在版权风险 | **已加入 `.gitignore`，不进公开仓库**；本地仅由维护者机器构建 |
| `knowledge/catalog.json` | 教材 PDF 路径清单（含本机私有路径） | 版权 + 隐私双重敏感 | 已忽略 |
| `knowledge/sources/` | 原始来源 JSON | 同上 | 已忽略 |
| `knowledge/.index_cache.pkl`（约 21.7M） | 检索缓存二进制 | 本地生成物 | 已忽略 |
| `skills/` 教学方法 markdown | 苏格拉底提问、费曼、最近发展区、错题诊断等方法卡片 | 自研整理为主；部分灵感参考自 DeepTutor、livebook、phet 等开源教学集合 | 可公开；**待复核**与上游文档的重合度，避免逐字搬运；README 不声称上游代码 |
| 个人讲义 / 错题攻关 v8 | 私有学习材料 | 个人隐私 | 不进仓库（工具脚本默认路径已在审计中标注） |

### 2.5 素材与截图

| 项目 | 判定 | 处置 |
| :--- | :--- | :--- |
| `docs/screenshots/*.png` | 界面截图；**发布前需逐张复核**是否含个人信息、题目卷头、私有路径、key | README 仅引用两张界面空/答题截图；其余截图不随主 README 展示；最终 push 前复扫 |
| `assets/avatar/avatar.svg` + `avatar_preview.png` | 本项目原创矢量头像（土地庙/田埂 + 学习科技元素） | 自有版权，可公开 |
| `assets/` 内上游营销图（banner、demo.gif、微信群二维码等） | 属于上游宣传素材/个人联系方式 | 新 README 不引用；公开提交时不纳入（见 §4 待办） |

---

## 3. 已发现并处理的问题

1. **本地知识库教材版权内容**：未进入公开仓库（`.gitignore` 排除 chunks/catalog/sources/cache）。
2. **私有绝对路径**：代码中 `~/Library/Application Support/SkydiveTutor/...` 为按用户家目录展开的通用应用数据目录（`expanduser` / `NSHomeDirectory`），不属于硬编码隐私路径，可保留；`tools/` 下脚本中硬编码的私有家目录路径（本地教材库、本地工作目录）为私有路径——**本轮不改动运行代码**，公开提交时将 `tools/` 脚本中的私有路径版本排除，待后续改为环境变量/参数化（见待办 T-3）。
3. **真实 API Key**：仅存在于未跟踪的 `.env.local`；已确认 git 历史中无 `sk-` 长串、无 token/密码。
4. **LGPL 依赖**：PySide6 义务已记录，未做静态链接规避改动（不在本轮运行代码改动范围内）。
5. **上游署名**：上游 MiniSkydive Apache-2.0 基线在 THIRD_PARTY_NOTICES §1 署名。

## 4. 待办（发布前 / 后续迭代）

| 编号 | 事项 | 责任方 | 状态 |
| :--- | :--- | :--- | :--- |
| T-1 | 最终 push 前逐张复核 `docs/screenshots/` 截图，确认无个人信息、卷头、私有路径、key | 维护者 / 主控 | 待复核 |
| T-2 | 复核 `skills/` markdown 与 DeepTutor/livebook/phet 上游文档重合度，必要时改写为原创表述 | 维护者 | 待复核 |
| T-3 | 将 `tools/extract_v8.js`、`tools/build_kb.py` 中的硬编码私有路径改为环境变量 / CLI 参数 | 后续迭代 | 未开始 |
| T-4 | 评估 PySide6 替换方案（Tkinter 或 Web 前端）以消除 LGPL 义务；商业打包前确认 Qt 授权 | 后续迭代 | 未开始 |
| T-5 | 若公开基准不打算公开，可整体移出 `skydive-arena/`（含 MuJoCo/Three/Noto 资产，约 33M） | 维护者决策 | 未开始 |

## 5. 本地仓库 license 选择理由

根目录保留 **Apache-2.0** LICENSE（与上游基线一致）：
- 允许个人/商业再分发、修改与署名；
- 与上游 Apache-2.0 兼容，不会因叠加授权冲突；
- 比 MIT 保留了专利授权条款，适合包含代理调度与自动化交互代码的项目。
