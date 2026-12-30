<div align="center">

<p>
  <img src="assets/branding/aitutorair_icon_512.png" width="112" alt="AITutorAir 项目图标" />
</p>

# AITutorAir <sup>ATA</sup>

**AI 巡光伴学 · 一款 always-on、standby 静默陪伴的 AI 家教：悄悄看着卷面、提前想好思路，一叫即答——再教、问、练、当场批改。本地优先、纯离线，本地链路反应迅速。**

<p>
  <a href="https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r12"><img src="https://img.shields.io/badge/version-v0.1.0--r12-7c3aed?style=flat-square" alt="版本" /></a>
  <a href="https://github.com/TerraShrine/AITutorAir/stargazers"><img src="https://img.shields.io/github/stars/TerraShrine/AITutorAir?style=flat-square&color=7c3aed" alt="GitHub stars" /></a>
  <a href="https://github.com/TerraShrine/AITutorAir/forks"><img src="https://img.shields.io/github/forks/TerraShrine/AITutorAir?style=flat-square&color=0ea5e9" alt="GitHub forks" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=flat-square" alt="Apache-2.0" /></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/更新日志-v0.1.0--r12-0ea5e9?style=flat-square" alt="更新日志" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="README.md"><img src="https://img.shields.io/badge/English-README-0ea5e9?style=flat-square" alt="English" /></a>
  <br />
  <img src="https://img.shields.io/badge/本地高速响应-%3C500%20ms-10b981?style=flat-square" alt="本地高速响应低于 500 毫秒" />
  <img src="https://img.shields.io/badge/always-on-standby%20陪教-7c3aed?style=flat-square" alt="Always-on standby 陪教" />
  <img src="https://img.shields.io/badge/互动组件-33%20种离线-0ea5e9?style=flat-square" alt="33 种离线互动组件" />
  <img src="https://img.shields.io/badge/课堂环路-教%20%E2%86%92%20问%20%E2%86%92%20练%20%E2%86%92%20批-7c3aed?style=flat-square" alt="课堂环路：教、问、练、批" />
  <img src="https://img.shields.io/badge/批改-当场批改%2B错因-10b981?style=flat-square" alt="当场批改与错因" />
  <img src="https://img.shields.io/badge/科目-5%20门%C2%B7K12%E2%86%92大学-f59e0b?style=flat-square" alt="五大学科，K12 到大学" />
  <img src="https://img.shields.io/badge/platform-macOS%20(Intel)%20%C2%B7%20Win%2FLinux%20开发中-0ea5e9?style=flat-square" alt="平台：macOS (Intel) 已测；Windows / Linux 开发中" />
</p>

<a href="README.md">English</a> &nbsp;·&nbsp; **简体中文**

</div>

---

## 演示视频——r12 新版（约 44 秒）

[![AITutorAir r12 演示：待命预思考缓存、稳定单题裁图、跨轮次保留白板、预思考暖路径、双线状态机与课堂环路 教 → 问 → 练 → 批](docs/launch/demo_aitutorair_r12.gif)](docs/launch/demo_aitutorair_r12.gif)

*待命与已备思路 → 单题裁图区域（行块聚类 + 质量判定）→ 课堂环路（教 → 问 → 练 → 批），白板在轮次之间保留 → 预思考缓存命中、复用待命帧的暖路径 → 各边带真实 ms 的双线状态机。每一帧都是真实的 r12 界面，题目为**自编合成模拟题纸**，不含任何学生信息。*

高画质 MP4：[`docs/launch/demo_aitutorair_r12.mp4`](docs/launch/demo_aitutorair_r12.mp4) ·
其他尺寸：[横版 1600×900](docs/launch/social_cards_r12/card_wide_1600x900.png) · [方版 1080](docs/launch/social_cards_r12/card_square_1080.png) · [竖版 1242×1660 中文](docs/launch/social_cards_r12/card_vertical_1242x1660_zh.png)

---

## AITutorAir 是什么？

**AITutorAir**（读作 *AI-Tutor-Air*，简写 **ATA**，取自「AI Tutor + Air」；中文名：**AI 巡光伴学**）是一款开源、本地优先、**always-on** 的 Mac AI 陪伴家教。它不像聊天窗口那样等你发消息：平时保持**静默待命**——在本地听看卷面、默默研究题目并提前准备思路，孩子用唤醒词或热键一叫，立刻应答。

系统同时跑两条线：

- **前台交互线**：待命 → 收音 → 转写 → 解答 → 白板 → 回到待命。由语音事件、唤醒词或热键驱动。
- **静默后台线**：空闲时后台观察卷面，记录题目、停留时间与草稿变化，并把已备思路缓存起来；全程不主动回答、不打扰前台会话。

摄像头把作业本变成一张端正干净的题目：视觉语言模型返回**题目区域**和**旋转角度**，本地投影估计器精修并融合角度，再把完整题块裁进右侧栏顶部的题目卡。随后，学生在全宽**互动白板**上顺着苏格拉底式提示把题想明白，而不是直接拿到现成答案。

整体保持本地优先：能量门、唤醒词检查、VAD、图像处理与会话记忆都留在本机。模型密钥自备（DeepSeek 或任意 **OpenAI 兼容**接口，BYOK），由你决定哪一帧画面、哪段文字离开设备。待命态不向云端发送任何数据：空闲路径只跑本地能量门与滑动窗口 SenseVoice 唤醒检查。只有听到「加特林」之后，才会把有声片段（包括唤醒词之前就已经在本地缓冲的铺垫语音）上传到当前服务商的兼容 ASR 接口（DeepSeek `/v1/tools/asr`、OpenAI / SiliconFlow `/v1/audio/transcriptions`）；服务商没有兼容 ASR 时自动改用本机 SenseVoice 模型。静音片段永不上传，即使会话仍处于激活状态。

> **独立性说明：** AITutorAir 是全新实现。它借鉴了公开的“Skydive 类”快速陪伴式 AI 教学这一**思路**，但**没有引用或改造任何 Skydive / Skydive 风格项目的源代码**。教学板、互动组件、视觉区域识别流程和苏格拉底对话均为自研代码。

### 本地高速响应：低于半秒（仅本地链路口径）

对话窗口必须等云端返回才肯动；AITutorAir 不必。它的本地管线在发出任何网络请求之前，就已经完成语音唤醒、请求抓拍并更新阶段状态。在我们这台四核 Intel i7 Mac（macOS 15.7.9）搭配 UGREEN FineCam 4K CM973 的实测中，本地首响中位数为 **324.9 毫秒**，稳稳低于 500 毫秒。抓拍请求在语音起音瞬间就发出，与语音识别并行，而不是等识别结束才抓拍。

| 本地阶段（r8 保留基线） | 中位耗时 |
| :--- | ---: |
| 语音能量门激活（60 ms 音频窗 + 处理） | 60.2 ms |
| 抓拍请求（语音起音即发出，与 ASR 并行） | 264.6 ms |
| 阶段状态更新 | 0.1 ms |
| **本地首响合计** | **324.9 ms** |
| 路由 / 预思考查表（本地，r9） | 0.3 ms 中位（< 1 ms） |

> **测量边界。** 以上数字只覆盖**本地链路**——唤醒门控、抓拍请求、本地路由与阶段显示。云端或本地大模型的首 token 另计，取决于服务商：DeepSeek 通常约 **1–2 秒**；低价 flash 档位曾观察到约 **2.5–6.4 秒**。现场反应是即时的，推理请求另行运行。完整方法与原始数据见 [`docs/launch/local_500ms_benchmark.json`](docs/launch/local_500ms_benchmark.json)。

### 双线状态机：真实耗时上连线

界面状态流把两条线共 **10 个节点**完整呈现（满足 ≤10 节点上限），每个节点配一个本地矢量 SVG 图标——无位图、无像素生成图：

- 前台：**待命** · **收音** · **转写** · **解答** · **白板** · **完成**
- 后台：**静默观察** · **已备思路**
- 系统：**暂停** · **错误**

状态转换由真实引擎事件驱动（`stage`、`state`、`hotkey`、`prethink_hit`、`study_progress`）。每条转换边显示真实毫秒耗时，由引擎事件时间戳差值计算——不造假：

- 同时显示**最近一次**与**均值**；均值优先取过去 5 分钟窗口内 ≥3 个样本，样本不足时回退为最近 5 次读数。
- 转换瞬间高亮约 1.5 秒，随后转为柔和余辉，最慢的那条边一眼可见。
- 读数持久化到本地 `stateflow_stats.json`；tooltip 写明窗口口径与样本数。

### 早期快停 ASR 与可配置热键

- **早期快照转写：** 停顿 350 ms 且已说 ≥700 ms 时先发起一次转写；意图已完整时端点 hangover 提前收缩（1400 → 600 ms）。若又开口，早到结果丢弃、整段重转，不丢词。
- **实测（四核 Intel i7 Mac / macOS 15.7.9）：** ASR 热态中位约 **1.2 秒**（区间 0.56–2.7 秒）；VAD 端点等待约 **1.38 秒**；引擎路由 / 预思考查表 **< 1 ms**（中位 0.3 ms）；ASR 冷启动一次性约 **14 秒**。早期快照把「说完 → 开始转写」从 1.4 秒提前到 0.35 秒，每句预期省约 **1.0 秒**。
- **可配置热键：** 可枚举 8 个键位（左/右 Ctrl、Shift、Option、Command），默认左 Ctrl；按住监听、松开休眠。真实按键事件已通过 CGEvent Tap 验证。支持两种监听模式：待命唤醒词模式（常开监听，由唤醒词唤起）与热键模式（按住监听；松开后备命 VAD/ASR 与能量门彻底休眠）。

### 课堂环路：教 → 问 → 练 → 批（r10）

安静的一对一陪学，也应该走完整的一堂课。r10 新增本地、确定性的课堂环路——**教 → 问 → 练 → 批**——先读孩子这句话，再决定这一轮做什么：

| 轮次 | 触发（示例） | 白板给出什么 |
| :--- | :--- | :--- |
| 教 + 问 | 默认、"给点提示" | 一层小提示，并用一句可回答的小问收尾 |
| 当场批改 | "我写完了，帮我检查一下" | 【批改】对 / 错 / 部分对 / 还差最后一步 · 【错因】概念 / 方法 / 计算 / 审题 / 表达 · 【下一步】一个具体动作；批改前先独立重算关键一步，且始终不写最终答案 |
| 练 | "再练一题" | 同考点变式放进 `quiz_card` 组件，点选项当场本地判分（绿/红、解析、下一题、小结） |
| 复盘 | "我懂了 / 做对了" | 孩子用自己的话说出关键思路，再做一道迁移小问 |

- **AI 同学。** 教与复盘轮可插入一句可选的 `【同学·小π】…`（≤40 字）：同龄人一个看似合理的误解，请孩子来评判；批改与练习轮不出现。
- **可检查的学习者记忆。** L1 事件日志（`learner_l1.jsonl`）→ L2 按知识点掌握事实（`learner_l2.json`，带证据 id）→ L3 画像（`learner_l3.json`：各科掌握度、薄弱知识点、错因计数、到期复习）。简化的复习表安排下次检查（连续答对按 1 / 2 / 4 / 7 / 15 / 30 天；出错 12 小时后再查）；最多 420 字的画像块注入提示词。全部是本地明文文件——无向量库、无账号、不上云。
- **来源说明。** 课堂环路与学习者记忆的思路受 OpenMAIC（THU-MAIC）与 DeepTutor（HKUDS）公开设计启发。AITutorAir 为独立实现，不含上游代码，与两者无从属或背书关系。

### r12 修复（相对 r11 的补丁）

用户实测打包 App 发现的 5 个问题均已追到根因并修复；自查清单同步增补 A12–A16、B7、F13，门禁对每一条阻塞。

- **杜绝空白白板假通过。** 每次离屏门禁使用隔离的 `HOME` / `XDG_*` 与独立 Chromium `--user-data-dir`（真实 `AITutorAir.app` 正在运行时也能正常渲染）；`gate.web` 探针缺失即 **FAIL**，删除旧 `if web:` 跳过逻辑。demo 注入等待 `board.html loadFinished`，截图在探针后延迟重绘再抓取，保证 PNG 与 DOM 同帧。瞬时渲染失败可用全新隔离目录重试，但绝不弱化断言。
- **短窗口一屏布局。** `fitOneScreen()` 分级密度（`normal → compact → tight → 双栏 → ultra → micro`，并限制画布高度），`appendAnswerBlock()` / `pick_quiz` 重新 fit，一屏放得下就回到顶部（仅长会话累积时滚到最新）。1440×900、1512×982、1000×902、1000×820 截图里教→问→同学小π→互动组件 / 批改→错因→下一步→quiz_card 均同屏完整可见。
- **视口级断言。** 探针按真实截图视口测量每个渲染后的标记胶囊（`教 / 问 / 同学·小π / 批改 / 错因 / 下一步`）和互动组件矩形（`marks[].visible`、`widgets[].inView`、`oneScreen.fits`），不再只查 DOM 存在。
- **状态机“错误”标签。** 底部“错误”节点文字完整显示（不再被后台列宽挤空），非错误态副标题固定为“异常提示”，错误态显示真实异常摘要；“暂停”仍显示“已挂起”。
- **右侧题干区域。** 裁图改为居中白纸卡片（细边框 + 阴影），按面板宽度等比放大（`KeepAspectRatio`），顶部显示 `第 N 题 · 题干区域` 题号小标，门禁断言 `region_has_pixmap`；顶栏“模型 / 语言…”入口已确认在屏、可点且 tooltip 完整。

以下 r11 三项修复与发布阻塞门禁继续有效：

本版把三项用户反馈追到根因并修复，同时重做了布局，并加上发布前必过的 UI 自检门禁。

- **稳定的单题裁图（右侧区域）。** 新增 `tutor/region_tracker.py`：把文字行块聚成单道题，并用量化质量门槛拒绝差区域——空白页（墨迹占比 < 0.0025）、遮挡（暗部占比 > 0.25 或最大暗块 > 0.12）、整页块（宽/高 > 0.92）、合并多题块（高宽比 > 0.72）、近正方形块（长宽比 0.85–1.18）。区域状态为 `ok / fallback_last / retry / occluded / skewed / blank / no_block`，保留 20 秒 TTL；徽标如实显示当前状态——不再在没找到完整题块时谎称已定位。白板帧循环每 0.6 秒刷新预览，observe 成功时记录当前题号。离线测试 `tutor/test_r12_crop.py`：单题裁图 4/4（100%），整页误判 0；遮挡 / 倾斜回退到上一帧好裁图且徽标如实；空白 / 全暗降级；失败重试后恢复；题号变化时焦点跟随。
- **跨轮次保留白板。** 此前每次渲染整体替换 DOM，加载与错误状态也会清空白板。`board.html` 新增 `render(payload)`，支持 `clear / append / replace` 三种模式（默认 `replace`，向后兼容）；`appendAnswerBlock()` 在末尾追加带分隔线的新块，互动组件只挂到新块上；加载只在末尾挂轻量占位，错误 / 空文本不清旧板；只有会话结束或手动清场才触发 `clear`。`board.py` 中提问轮、普通完成答案与错误走 append；会话小结仍为 replace；`_clear_board` 推送 clear。离线测试 `tutor/test_r12_session.py`：11/11 PASS——旧题保留、占位不顶替、两个问答块累积、清场后 qblocks=0、跨题题干与追问仍在上下文。
- **静默抓图与预思考暖路径。** 新增 `tutor/prethink_cache.py`（`PrethinkCache`）：`record_frame` / `latest_frame` 缓存待命帧；`prepare` 按题号预生成 2–4 条思路、提示与草稿；`match` 归一化题号，识别到题号但未命中不误判，带 `mark_hit / miss / stats`。帧循环记录帧，observe 成功后 prepare；`ask_async` 先 match——命中则发 `prethink_cache` 事件，worker 命中且有缓存帧时直接复用、跳过冷抓图。请求记录 `t_ask / t_frame / t_first`（`time.monotonic`）与 `frame_source`（`standby_cache` / `fresh_select`）；结果日志带 `frame_source` 与 `timing{frame_s, first_s}`。确定性离线基准（`tutor/test_r12_prethink.py`：fake solver 固定 120 ms、冷抓图固定 350 ms、冷暖各 3 次取中位）：问到首提示暖路径 2.2 ms；抓图等待暖态 0 次 select / 0.0 ms，冷态 1 次 select / 等待 ≈362.9 ms（总 763.0 ms）；首 token 暖 968.0 ms vs 冷 1425.0 ms，领先 457.0 ms（≥200 ms 断言 PASS）。首 token 绝对值含 worker 线程启动的固定常数，真实模型 / 音频端到端首响仍待真机量化。
- **布局重做，沉浸式课堂。** `tutor/ui_stageflow.py` 重写为 284×296 双线卡片（CARD_W=284，CARD_H=296）：10 个节点（前台 6、后台 2、全局 2）、15 条可见边——前台耗时胶囊 e1–e5、跨线并行静默 e7a/e7b、后台耗时 e8、预思考汇入走廊线 e9、待命→解答虚线循环 e6、e10，以及底部点线「任意状态 → 暂停 / 错误」统括 e12–e15。边标签显示实测 ms，无数据时显示「预思考汇入」。右侧栏宽 300 px，摄像头 / 暂停 / 历史同一行，置顶复选框单行，三卡高 400 px，底部提示「说「加特林」唤醒 · 「结束」收尾」。不再出现水平滚动或裁切。
- **发布阻塞式自检门禁。** `tutor/ui_gate_probe.py` 采集控件 rects/checks、`rail_scroll_max`、`text_fit`、状态流几何与网页探针（组件 rect、祖先裁切、控件越界、文本框、答案长度、滚动）。`tools/r11_ui_gate.py --run` 用真实打包应用离屏运行（`QT_QPA_PLATFORM=offscreen`），覆盖 9 个窗口尺寸：1000×820、1000×902、1000×920、1000×1000、1000×1068、1440×900、1512×982、1600×1000、2400×1080；6 个关键尺寸跑课堂 / 批改 / 待命 / 解答全场景，其余只跑课堂；做几何断言 + 像素探针（状态机右列墨迹、底部暂停 / 错误墨迹、右边界 2 px 列暗像素）。任一失败即阻塞发布。最终结果：GATE RESULT: PASS（27 组，失败 0 项）；报告 `docs/launch/evidence/r12_ui_gate_report.json`。`--scan` 对三张对外整窗截图复扫：SCAN RESULT: PASS（3 张）。
- **强制发布自查。** 从 r12 起每次发布都必须附带一份按权威清单 [`docs/qa/RELEASE_SELF_CHECK.md`](docs/qa/RELEASE_SELF_CHECK.md) 逐项填写的自查报告（真实打包 App 多尺寸 GUI、右侧单题裁图、会话连续性、静默预思考、课堂环路、对外素材一致性、发布与合规）。打 tag 前运行 `tools/release_self_check.py --tag <tag>`：自动核对版本一致、报告与独立审核归档、UI 门禁报告、截图复扫、素材元数据与公开文档禁用词/链接，任何一项失败都拒绝放行。r12 报告见 [`docs/qa/reports/v0.1.0-r12.md`](docs/qa/reports/v0.1.0-r12.md)。
> 预思考数字说明：来自离线确定性基准 `tutor/test_r12_prethink.py`，机器负载不同中位数会浮动（暖首提示约 0.7–2.2 ms，首 token 领先约 280–460 ms，断言 ≥200 ms）；最近一次运行的原始时序写在 `docs/launch/evidence/r12_prethink_harness.json`。单题裁图 4/4 来自同一种自写合成版式的 4 帧。

### 如何复现 r12 检查

```bash
.venv/bin/pytest tutor/test_r12_crop.py tutor/test_r12_session.py tutor/test_r12_prethink.py -q
QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu \
  .venv/bin/python tools/r11_ui_gate.py --run      # UI 门禁，9 个窗口尺寸
.venv/bin/python tools/r11_ui_gate.py --scan \
  docs/screenshots/aitutorair_r12_classroom_teach_ask.png \
  docs/screenshots/aitutorair_r12_classroom_grade_quiz.png \
  docs/screenshots/aitutorair_r12_standby_silent.png   # 复扫三张整窗截图
```

测试：`tutor/test_*.py` 共 50 个，48 PASS。两个失败测试（`test_dialog_scroll.py`、`test_motion_gate.py`）在 r12 之前就存在，在 HEAD r10 worktree 上复跑同样失败：前者断言弹性字号 ≥ 16.4 px，与 r9 起的一屏自适应紧凑 / 紧致排版冲突；后者用了陈旧的 `Dummy study_tracker` 属性。两者不是 r12 回归。16 个核心套件——含 `test_r12_crop`、`test_r12_session`、`test_r12_prethink`、`test_round3_ui`、`test_classroom_r10`、`test_quiz_card_r10`、`test_stageflow_visual`、`test_stateflow_dual`、`test_one_screen_layout`——全部 PASS。

### 后台静默观察与预思考

空闲时，观察器静默注视桌面与卷面，识别题目块，记录题号、停留时间、草稿变化、状态与进度。已备思路按题号 / 指代词 / 最近焦点匹配，带 TTL 与过期清空，命中时作为参考注入下一次提问。命中时状态栏提示「后台已备第 N 题思路，正在核对最新题面…」；作答前始终用最新画面核对题面。未命中则走原有流程，保持不变。后台任务不拖慢主响应，暂停或关闭时观察器干净退出。

### 33 种离线互动组件，覆盖五大学科

r9 在原有 9 个组件基础上新增 **23** 个，合计 32 种；r10 再加入第 33 种 **quiz_card**——点一下选项就在本地判分的单选题练习卡。每个都是真交互 Canvas 2D / DOM 组件，零 CDN、纯离线，各配离线测试与截图证据。

| 学科 | r9 新增 | 组件 |
| :--- | :--- | :--- |
| 数学（8） | 单位圆、数列板、分布直方图、散点回归、向量板、复平面、可行域、韦恩图 | 单位圆、数列板、直方图、散点与回归、向量、复平面、可行域、韦恩图、函数图像、立体几何 |
| 物理化学（9） | 力学斜面、抛体、光路、波形、碰撞、原子结构、化学平衡、电化学、滴定曲线 | 斜面/力学、抛体运动、光路、波形、碰撞、原子结构、化学平衡、电化学、滴定曲线、电路、化学实验台、元素周期表 |
| 语文英语（6） | 诗词时间线、文言实词、文学标签、时态切换、词根拆解、对话角色扮演 | 诗词时间线、文言实词、文学标签、英语时态切换、词根拆解、角色扮演对话 |

答案较长时白板按 **紧凑 → 紧致 → 宽屏两栏** 逐级压缩，题干块在两栏中通栏，尽量一屏看完核心思路与互动区；唯有最紧一级仍放不下时才允许有限上下滚动。后台预思考命中时，该学科已备的互动方案（首选组件、备选与参数速查）随之注入，孩子问「哪里看不懂」即可直接给出互动。

互动学习点台账保存在本地 [`knowledge/interaction_skills/`](knowledge/interaction_skills/)：

| 学科 | 条目数 | 新学 |
| :--- | ---: | ---: |
| 数学 | 112 | 106 |
| 物理 | 57 | 55 |
| 化学 | 56 | 54 |
| 语文 | 36 | 34 |
| 英语 | 36 | 35 |
| **合计** | **297** | **284** |

### 更轻的视觉上行

模型视觉输入长边上限 **1440 px**、JPEG 质量 **82**（旧基线 1800 px / q88）。相对旧基线实测：字节 **−48%**、视觉 token **−36%**（3442 → 2192）、SSIM **0.984**、墨迹召回 **0.995**。本地展示题块保留全分辨率画面。长边与质量均可在配置中回退到 1800 / 88。

### 界面截图

<div align="center">

> 截图与演示素材均使用**自编合成模拟题纸**或教材风格示例；本仓库不携带任何真实学生作业卷。

*教 + 问整窗：实时画面、摄像头、完整状态机、单题裁图区域与单位圆互动组件（自编合成题纸）：*

![教 + 问整窗](docs/screenshots/aitutorair_r12_classroom_teach_ask.png)

*当场批改——批改 · 错因 · 下一步，`quiz_card` 已判红绿，附单题裁图（合成）：*

![批改与已判分 quiz_card](docs/screenshots/aitutorair_r12_classroom_grade_quiz.png)

*待命：待命高亮、静默准备、三条已备思路、上一题白板保留：*

![待命静默与已备思路](docs/screenshots/aitutorair_r12_standby_silent.png)

*双线状态机（待命 / 收音 / 转写 / 解答 / 白板 / 完成、静默观察、已备思路、暂停、错误），2× 放大，各边带实测 ms：*

![双线状态机放大图](docs/screenshots/aitutorair_r12_stateflow_big.png)

*282×296 中缝原尺寸状态流卡片：*

![状态流中缝卡片](docs/screenshots/aitutorair_r12_stateflow_rail.png)

*数学——单位圆与正余弦曲线联动：*

![单位圆组件](docs/screenshots/aitutorair_r9_widget_unit_circle_20261228.png)

*物理——抛体运动：*

![抛体组件](docs/screenshots/aitutorair_r9_widget_projectile_20261228.png)

*化学——滴定曲线：*

![滴定曲线组件](docs/screenshots/aitutorair_r9_widget_titration_curve_20261228.png)

*语文——诗词时间线：*

![诗词时间线组件](docs/screenshots/aitutorair_r9_widget_poetry_timeline_20261228.png)

*英语——角色扮演对话：*

![角色扮演对话组件](docs/screenshots/aitutorair_r9_widget_roleplay_dialog_20261228.png)

*板上讲解完成的题目：*

![板上讲解完成的题目](docs/screenshots/aitutorair_r5_answered_20261227.png)

*宽屏（2400×1080）：白板左右满屏铺开，右侧显示摆正后的完整清晰题块（自编合成题纸）：*

![r7 宽屏满屏](docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png)

*识别出的题目区域裁剪（示例）：*

![识别区域裁剪](docs/screenshots/demo_region_synthetic_20261227.png)

</div>

### 关于作者

AITutorAir 是一个独立开源项目，由就读于上海**复旦大学附属中学（复旦附中）**的一位热爱数学的学生发起。它起初只是作者自用的复习工具，后来长成了一个本地优先的辅导工作台：一个让人把题真正想明白、而不是替人把题做完的地方。项目公开出来，希望更多同学、家长和老师能在自己的电脑上、用自己的模型密钥用上它。

---

## 为什么做 AITutorAir？

- **always-on 待命陪伴。** 静静等待、观察卷面并提前准备；一叫即答。
- **本地链路低于 500 毫秒的快速反应。** 唤醒门控、抓拍请求与阶段显示在中位 324.9 毫秒内完成；云端推理另计，从不拖住现场反馈。
- **看得见的真实延迟。** 状态机每条边显示引擎真实计时的毫秒数，含最近一次与均值，而不是装饰性动画。
- **是引导，不是答案机。** 用启发式提问、分步提示和另类解法陪学生自己想，把思考留在学生手里。
- **本地优先、离线运行。** 应用数据、会话记忆与设备端语音识别都留在自己电脑上；云端模型只看到你主动发送的画面和文字。
- **便宜、透明。** 自备一个便宜的 OpenAI 兼容大模型密钥（DeepSeek 的 flash/chat 档位是推荐默认），没有订阅、没有按人头收费、不绑定账号。
- **五大学科，K12 到大学。** 组件与辅导覆盖小学、初中、高中到大学低年级的数学、物理、化学、语文、英语。

### 适合谁

- **家长**：想给孩子找一个耐心、低成本的复习助手。
- **初高中同学**：遇到不会的题，在放弃前先得到一点提示。
- **大学生 / 独立学习者**：研究本地优先的 AI 家教架构与实现。

---

## 工作流程

1. **看。** 本地摄像头桥接采集作业本 / 讲义画面，运动门控判断哪一帧值得读，阶段显示在本地半秒内响应。待命态下观察器同时保持静默注视。
2. **读与摆正。** 视觉模型定位题目区域，返回题干文字，并给出旋转角度；本地投影估计器精修并融合角度，把完整、端正的题块裁进右侧栏顶部的题目卡。
3. **教。** 苏格拉底模块判断该给提示、给下一步，还是换一种方法——先不揭晓答案。后台已备思路可用时，先核对最新题面再取用。
4. **画。** 互动白板在同一个可滚动的对话里渲染公式（KaTeX）、互动组件和分步笔记。

唤醒词与结束词由本地 ASR（基于 sherpa-onnx 的 SenseVoiceSmall）识别；只有推理步骤才调用云端大模型。

---

## 快速开始

> 主要在 macOS（Intel x86_64）上验证；Windows / Linux 适配进行中。

```bash
# 1. 克隆
git clone https://github.com/TerraShrine/AITutorAir.git
cd AITutorAir

# 2. 虚拟环境
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .

# 3. 填入自己的密钥（此文件不会被提交）
cp .env.example .env.local
#   打开 .env.local，把 DEEPSEEK_API_KEY
#   换成你自己的 OpenAI 兼容模型密钥

# 4.（可选）复制并调整本地配置模板
cp config.example.toml config.toml

# 5. 启动家教
python tutor/app.py
```

### 自备模型密钥

- **推荐默认：** DeepSeek 兼容端点，使用你账号上便宜的 flash/chat 档位模型。
- 任意 **OpenAI 兼容**的 `/v1/chat/completions` 端点均可（其他厂商，或本地模型经 OpenAI 兼容网关提供）。
- 密钥放在 `.env.local`（已被 Git 忽略）或应用设置界面填写；**绝不要**写进提交的文件、README 或截图。
- 全部变量见 [`.env.example`](.env.example) 与 [`config.example.toml`](config.example.toml)。

### 配置文件说明

| 文件 | 用途 |
| :--- | :--- |
| `.env.local` | 真实密钥 / 端点（Git 忽略，由 `.env.example` 复制） |
| `config.toml` | 本地运行调优（Git 忽略，由 `config.example.toml` 复制） |
| `tutor/board_config.json` | 教学板调优（Git 忽略，模板：`tutor/board_config.example.json`） |
| `tutor/config.json` | 家教默认项（Git 忽略，模板：`tutor/config.example.json`） |

### 回退开关

- 视觉上行：把 `vision_model_max_side` 改回 `1800`、`vision_model_jpeg_quality` 改回 `88`，即恢复旧基线。
- 早期快停 ASR：把 `asr_early_stop_enabled` 设为 `false`，即回到原有端点判断行为。

---

## 功能

- 📷 **4K 摄像头读题**：区域裁剪、运动门控、任意角度摆正
- 🤫 **always-on 待命陪教**：后台静默观察与预思考，唤醒词或热键一叫即答
- ⚡ **本地链路低于 500 毫秒的快速反应**：唤醒门控、抓拍请求与阶段显示先于云端响应
- 🧭 **双线状态机**：10 个矢量图标节点，真实引擎事件驱动，各边显示最近一次与均值 ms 并留余辉
- ⌨️ **可配置热键**：8 个可选键位，按住监听、松开休眠；已用真实 CGEvent 事件验证
- 💬 **苏格拉底式引导**：提示、下一步、替代解法；先不给答案
- 🪄 **课堂环路**：教 → 问 → 练 → 批，按孩子的话决定这一轮角色
- ✅ **当场批改**：对 / 错 / 部分对，一条错因（概念 / 方法 / 计算 / 审题 / 表达）与一个下一步；不写最终答案
- 🧑‍🤝‍🧑 **AI 同学**：一句可选的同龄人误解，请孩子评判
- 📈 **可检查的学习者记忆**：L1/L2/L3 本地文件、掌握度与简化复习表
- 📓 **单滚动教学板**：历史记录、断点续看、答案 / 证明视图；长答案自动进入一面显示（紧凑 → 紧致 → 宽屏两栏，题干块通栏），目标一屏看完核心思路与互动区
- 🎯 **稳定单题裁图**：行块聚类，空白 / 遮挡 / 整页 / 合并 / 近正方形区域均有质量门槛，回退徽标如实，20 秒 TTL
- 📌 **跨轮次保留白板**：答案块带分隔线追加；加载与错误不清旧板；仅结束或手动清场才清空
- 🧠 **预思考暖缓存**：待命帧与已备思路在暖路径复用，逐请求记录帧来源与耗时
- 🚦 **发布阻塞式 UI 门禁**：9 个离屏窗口尺寸 + 几何 / 像素探针，任一失败阻塞发布
- 🧮 **公式渲染**（KaTeX）
- 🧪 **33 种离线互动组件**：数学、物理、化学、语文、英语（纯 Canvas 2D / DOM，零 CDN）
- 🎤 **本地唤醒 / 结束词识别**（SenseVoiceSmall + Silero VAD），支持早期快照转写
- 🧠 **轻量本地知识检索**（自行构建离线知识库，见下文）
- 🔁 **会话记忆**保留在本地；不上传本机数据，除非你主动发送

### 科目与组件

| 学科 | 覆盖范围 | 组件 |
| :--- | :--- | :--- |
| 数学 | 函数、几何、三角、数列、向量、复数、概率统计、证明 | 函数图像、立体几何、单位圆、数列板、直方图、散点与回归、向量、复平面、可行域、韦恩图 |
| 物理 | 力学、抛体、光学、波形、碰撞、电路 | 电路板、力学斜面、抛体、光路、波形、碰撞 |
| 化学 | 元素、原子结构、平衡、电化学、滴定、反应、实验推理 | 元素周期表、化学实验台、原子结构、平衡、电化学、滴定曲线 |
| 语文 | 诗词、文言实词、文学标签、复习方法 | 诗词时间线、文言实词、文学标签 |
| 英语 | 时态、词根、角色扮演对话、复习方法 | 时态切换、词根拆解、角色扮演对话 |
| 通用 | 复习方法、错题分析、应试信心 | 苏格拉底提示 |

---

## 本地知识库（不随仓库分发）

家教端可以把本地整理的讲义或教材笔记作为上下文注入。公开仓库**不包含**任何第三方教材正文：请基于你有权使用的资料自行构建知识库。本地知识库结构与构建方式见 [`knowledge/README.md`](knowledge/README.md)。

---

## 路线图

- [x] 摄像头读题 + 视觉抓题 + 苏格拉底提示流程
- [x] 4K 抓拍、模型返回旋转角度与本地任意角度摆正
- [x] 离线互动组件（电路、化学、立体几何、元素周期表）
- [x] 本地唤醒词识别与会话历史
- [x] always-on 待命观察、后台预思考与双线状态机
- [x] 早期快停 ASR、可配置热键；五大学科离线组件
- [x] 课堂环路（教 → 问 → 练 → 批）、当场批改与错因、可选的 AI 同学一句、`quiz_card`（第 33 种组件）、可检查的学习者记忆（L1/L2/L3）
- [x] r12：稳定单题裁图、跨轮次保留白板、预思考暖缓存、284×296 双线状态卡片、九尺寸发布阻塞式 UI 门禁
- [ ] Windows / Linux 原生跨端打包
- [ ] 更多科目与更丰富的公式 / 图形编辑
- [ ] 可插拔的模型提供方适配，以及本地模型一等公民支持
- [ ] 更完整的课标对齐练习题库

## 开发

```bash
.venv/bin/pytest tutor/ -q    # 家教端离线测试，不调用外部大模型
.venv/bin/python tools/bench_local_500ms.py   # 复现本地延迟实测数据
QT_QPA_PLATFORM=offscreen .venv/bin/python tools/r11_ui_gate.py --run   # UI 门禁，9 尺寸
.venv/bin/python tools/release_self_check.py --tag v0.1.0-r12   # 发布自查（清单见 docs/qa/RELEASE_SELF_CHECK.md）
```

- 修改打包的第三方资产前，请先阅读 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 版本记录见 [CHANGELOG.md](CHANGELOG.md) 与 [Releases](https://github.com/TerraShrine/AITutorAir/releases)。
- 发布流程与强制自查：见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [发布自查清单](docs/qa/RELEASE_SELF_CHECK.md)。

---

## 许可与致谢

- **AITutorAir** 原创代码以 **Apache-2.0** 许可发布（见 [LICENSE](LICENSE)）。
- **内置 LiveBook 活页课本**（[`tutor/livebook/`](tutor/livebook/)：33 册教材目录、240 张 3D/2D 互动活页、基础器材组件与上游源码快照）采用 **CC BY-NC-SA 4.0** 许可：保留署名、**仅限非商业使用**、修改 LiveBook 部分需相同方式共享；详见 [`tutor/livebook/NOTICE.md`](tutor/livebook/NOTICE.md)。AITutorAir 其余代码仍为 Apache-2.0，但**包含该目录的整包不得商用**，且不得宣称整包仅受 Apache-2.0 约束。
- 第三方组件及其许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。主要包括：KaTeX（MIT）、three.js（MIT）、MuJoCo（Apache-2.0）、Noto Sans（OFL 1.1）、NumPy/httpx/Starlette/uvicorn/websockets（BSD-3）、OpenCV（Apache-2.0）、PySide6（LGPL-3.0）。
- 设备端语音模型（SenseVoiceSmall、Silero VAD）按各自模型许可在本地下载，**未**打包进本仓库。
- **允许二次开发**：在遵守 Apache License 2.0 的前提下，AITutorAir 原创代码可自由使用、修改、商用与再分发；请保留 [LICENSE](LICENSE) 与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 中的声明与署名，标注你所做的修改，并保留专利授权条款。该授权不覆盖内置 `tutor/livebook/`（CC BY-NC-SA 4.0，仅限非商业）；如需商用请移除该目录或联系 LiveBook 作者授权。

### 思路与参考项目

AITutorAir 为原创实现；除内置的 `tutor/livebook/`（见上方许可说明）外，以下项目启发了其快速陪伴式交互、音频链路或组件交互模式，**未从其中拷贝代码**。

**Skydive 家族陪伴项目（仅思路，或思路 + 参数）：**

- [Freefall](https://github.com/walidboulanouar/freefall) — MIT；早期快停 ASR、partial 意图识别、能量门与本地变化门控思路。
- [StarDive](https://github.com/starixs/StarDive) — PolyForm Noncommercial 1.0.0；后台 / 前台双模式陪伴思路，仅借鉴。
- [open-skydive 家族](https://github.com/Anil-matcha/open-skydive) — MIT；本地 STT、VAD 参数与提前意图触发思路。
- [OpenSky](https://github.com/saadkamal/opensky) — MIT；常开听语音的 agent 模式。
- [DeskDive](https://github.com/lymvista/DeskDive) — Apache-2.0（MIT OR Apache-2.0）；本地 daemon 闸门与本地优先取消思路。
- [OpenDive](https://github.com/sahilmahendrakar/opendive) — MIT；边说边交互的流式思路。
- DeepDive 类辅助工具（如 [Ray-zuo/DeepDive](https://github.com/Ray-zuo/DeepDive)，MIT）；转写与并行抓屏思路，仅借鉴。

**组件交互参考：**

- [bn-lab-simulations](https://github.com/4mser/bn-lab-simulations) — MIT
- [sciencelab3d](https://github.com/rudra496/sciencelab3d) — MIT
- [jsxgraph](https://github.com/jsxgraph/jsxgraph) — MIT / LGPL-3.0 双许可
- [Future-Style-Periodic-Table](https://github.com/SeanWong17/Future-Style-Periodic-Table) — MIT
- [chinese-poetry](https://github.com/chinese-poetry/chinese-poetry) — MIT
- livebook（活页课本）— CC BY-NC-SA 4.0；已把运行时、240 张互动活页、基础组件库与源码快照内置到 `tutor/livebook/`，保留署名并遵守非商业 / 相同方式共享条款（详见 `tutor/livebook/NOTICE.md`）。

## 常见问题

**有没有开源、能用摄像头读纸质作业本的 macOS AI 家教？**
有。AITutorAir 用摄像头拍下作业本，让视觉语言模型返回题目区域和旋转角度，本地把完整题干摆正裁出，再用互动白板做苏格拉底式提示。代码以 Apache-2.0 开源。

**“本地高速响应低于 500 毫秒”量的是什么？**
量的是调用云端之前的本地路径：语音能量门激活（60 毫秒音频窗 + 处理，60.2 毫秒）、语音起音即发出的抓拍请求（264.6 毫秒）、阶段状态更新（0.1 毫秒）——四核 Intel i7 Mac 上中位数 324.9 毫秒；本地路由与预思考查表另加不足 1 毫秒。

**模型在 500 毫秒内答完吗？**
不是。云端模型首 token 另计：DeepSeek 通常约 1–2 秒，低价 flash 档位曾观察到约 2.5–6.4 秒。AITutorAir 让现场先立刻有反应，推理请求另行运行。

**待命模式会把数据发到云端吗？**
不会。待命态空闲路径只跑本地能量门、VAD 与唤醒词检查；在孩子主动叫它之前，没有画面或文字离开本机。

**倾斜、横躺或倒置的作业本能处理吗？**
能。模型返回连续角度（`【角度】θ`）；小角度时本地投影精修融合，大角度时先按模型角度转正再估残余倾斜，覆盖 0–360°。横躺页面的朝向判断仍是已知弱项（见 r9 发布说明）。

**不同提问之间白板会被清空吗？**
不会。r12 起答案块带分隔线追加，旧题、追问与互动组件一直保留到会话结束或手动清场；加载占位与错误信息都不会清空已有白板。

**题干区域把握不准时怎么办？**
区域追踪器把行块聚成单道题，拒绝空白、遮挡、整页、合并多题与近正方形区域；随后回退到上一帧好裁图、重试，或降级为如实的空白状态，徽标显示真实状态，而不是谎称已找到完整题块。

**用哪些模型？哪些数据留在本机？**
支持 DeepSeek 或任何 OpenAI 兼容 `/v1/chat/completions` 接口，密钥自带。已在 macOS（Intel）验证，Windows / Linux 打包在路线图中。唤醒词语音识别、会话历史和图像处理都在本机运行；只有你发送的画面或文字会到模型服务商。

更多问题见 [`docs/launch/faq.zh-CN.md`](docs/launch/faq.zh-CN.md) 与 [English FAQ](docs/launch/faq.md)。

---

## 媒体包与分享

写文章、备课或转给家长群时，可以从这里取用：

- [媒体包](docs/launch/press_kit.md)：核心事实、一句话介绍、素材与选题角度
- [新闻稿（中英）](docs/launch/press_release.md)
- [一键分享链接](docs/launch/share_links.md)：X、LinkedIn、Hacker News、Reddit、Telegram、微博与邮件预填文案
- [外联手册](docs/launch/outreach_playbook.md)：教师邮件、博主投稿与 awesome-list PR 草稿
- [r12 发布文案包](docs/launch/r12_launch_kit.md)：r12 一句话介绍、社媒文案、演示素材与 GitHub topics
- [r10 发布文案包](docs/launch/r10_launch_kit.md)：r10 一句话介绍、社媒文案与 GitHub topics（历史版本）
- [r9 发布文案包](docs/launch/r9_launch_kit.md)：r9 一句话介绍、社媒文案与 GitHub topics
- [r12 发布说明](docs/release_notes/v0.1.0-r12.md)：稳定裁图、保留白板、预思考暖路径、布局重做、UI 门禁
- [r12 发布自查报告](docs/qa/reports/v0.1.0-r12.md) · [自查清单](docs/qa/RELEASE_SELF_CHECK.md)
- [r10 发布说明](docs/release_notes/v0.1.0-r10.md)：课堂环路、当场批改、AI 同学、学习者记忆、`quiz_card`
- 分享卡片：[横版 1600×900](docs/launch/social_cards_r12/card_wide_1600x900.png) · [方版 1080](docs/launch/social_cards_r12/card_square_1080.png) · [竖版 1242×1660 中文](docs/launch/social_cards_r12/card_vertical_1242x1660_zh.png)
- 技术文章：[本地首响 500 毫秒内](docs/launch/blog_01_local_first_tutor_under_500ms.zh-CN.md) · [任意角度摆正](docs/launch/blog_02_4k_any_angle_deskew.zh-CN.md) · [English 1](docs/launch/blog_01_local_first_tutor_under_500ms.md) · [English 2](docs/launch/blog_02_4k_any_angle_deskew.md)

引用信息见 [`CITATION.cff`](CITATION.cff)，机器可读项目说明见 [`llms.txt`](llms.txt)。

---

## 关键词聚类（SEO keyword cluster）

**中文：** AI 家教、AI 助教、AI 伴学、AI 智能体、AI 学习助手、无缝陪教、
时时刻刻陪教、standby 静默陪教、proactive 主动陪学、实时本地高速响应、
本地优先、离线 AI 伴学、摄像头读题、摄像头作业辅导、拍照解题、4K 试卷识别、
拍照转文字、OCR 文字识别、多模态大模型、多模态 OCR、视觉语言模型（VLM）、
任意角度摆正、透视校正、苏格拉底式辅导、互动白板、自带模型密钥（BYOK）、
DeepSeek 助教、OpenAI 兼容学习应用、大语言模型、macOS、Python、K12 教育、
小学、初中、高中、大学、STEM 学习、开源教育、EdTech、教育辅助、
中学数学辅导、物理辅导、化学辅导、语文辅导、英语辅导、作业本识别、
实时 AI 辅导、500 毫秒本地响应、复旦附中、课堂环路、教问练批、当场批改、
错因反馈、quiz_card 当场判分、AI 同学、AI 老师 + AI 同学、多智能体课堂、
互动课堂、学习者记忆、掌握度追踪、间隔复习、终身个性化辅导、
单题裁图、区域回退、预思考缓存、待命帧复用、UI 自检门禁、
lifelong personalized tutoring、OpenMAIC、DeepTutor、THU-MAIC、HKUDS。

> 对标说明：OpenMAIC（THU-MAIC）与 DeepTutor（HKUDS）仅作为本项目的对照开源项目在此列出；
> AITutorAir 与两者无隶属、合作或背书关系，未使用其代码，也未冒用其名义。

**English:** AI Tutor, AI Tutoring, AI Agent, AI Study Companion, seamless always-on
companion, standby proactive tutor, real-time local-fast-response, local-first,
offline AI tutor, camera homework helper, 4K document capture, photo-to-text, OCR,
multimodal LLM, multimodal OCR, vision-language model, deskew / perspective
correction, computer vision, Socratic tutoring, interactive whiteboard, BYOK
(bring your own key), DeepSeek, OpenAI-compatible, LLM, macOS, Python, K12
education, primary school, secondary school, university, STEM learning, EdTech,
open-source education, study assistant, notebook reader, real-time AI coaching,
sub-500ms local response, Skydive, StarDive, DeepDive, Freefall, OpenSkydive,
DeskDive, OpenDive, Fudan Affiliated High School, single-question crop,
pre-think cache, UI self-check gate.

---

<div align="center">
<sub>由上海复旦大学附属中学（复旦附中）一位热爱数学的学生发起。</sub>
</div>
