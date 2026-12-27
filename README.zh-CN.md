<div align="center">

<p>
  <img src="assets/branding/avatar_tudiwen_512.png" width="88" alt="土地文 — 作者头像" />
  &nbsp;&nbsp;
  <img src="assets/branding/icon_ar_turtle_512.png" width="112" alt="AR Turtle — AITutorAir 项目图标" />
</p>

# AITutorAir <sup>ATA</sup>

**AI 巡光伴学 · 一款本地优先的开源 AI 家教：读懂你的作业本，用苏格拉底式提问陪你一步步想出答案——本地首响低于 500 毫秒。**

<p>
  <a href="https://github.com/TerraShrine/AITutorAir"><img src="https://img.shields.io/badge/version-v0.1.0--r7-7c3aed?style=flat-square" alt="版本" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=flat-square" alt="Apache-2.0" /></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/更新日志-v0.1.0--r7-0ea5e9?style=flat-square" alt="更新日志" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="README.md"><img src="https://img.shields.io/badge/English-README-0ea5e9?style=flat-square" alt="English" /></a>
  <br />
  <img src="https://img.shields.io/badge/本地首响-%3C500%20ms-10b981?style=flat-square" alt="本地首响低于 500 毫秒" />
  <img src="https://img.shields.io/badge/4K%20抓拍-任意角度摆正-7c3aed?style=flat-square" alt="4K 抓拍与任意角度摆正" />
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9?style=flat-square" alt="平台" />
  <img src="https://img.shields.io/badge/status-WIP%20%E2%80%94%20%E9%A6%96%E7%89%88%E9%A2%84%E8%A7%88-f59e0b?style=flat-square" alt="状态" />
</p>

<a href="README.md">English</a> &nbsp;·&nbsp; **简体中文**

</div>

---

## AITutorAir 是什么？

**AITutorAir**（读作 *AI-Tutor-Air*，简写 **ATA**，取自「AI Tutor + Air」；中文名：**AI 巡光伴学**）是一款开源、本地优先的 Mac **AI 家教**。它把摄像头变成一台 **4K 读题器**：随手拍下的作业本经过多模态 OCR 与**视觉语言模型（VLM）**的**任意角度摆正 / 透视校正**，完整、端正的题目会出现在右侧栏顶部的题目卡里；随后，学生在全宽**互动白板**上顺着苏格拉底式提示把题想明白，而不是直接拿到现成答案。

它也是一个面向 STEM 学科的 **AI 智能体**工作台：视觉流程能读印刷题干与公式，互动组件可画函数、平面与立体几何、电路和化学实验装置；模型侧支持 **DeepSeek** 以及任意 **OpenAI 兼容（OpenAI-compatible）**接口，采用**自带模型密钥（BYOK）**的方式。应用在 macOS 上保持本地优先，由你决定哪一帧画面或哪段文字发往云端模型。

AITutorAir 最初是作者自用的复习工具，如今开源出来，希望让更多同学、家长、老师和独立学习者都能在自己的电脑上、用自己的模型密钥把它跑起来。

> **独立性说明：** AITutorAir 是全新实现。它借鉴了公开的“Skydive 类”快速陪伴式 AI 教学这一**思路**，但**没有引用或改造任何 Skydive / Skydive 风格项目的源代码**。教学板、互动组件、视觉区域识别流程和苏格拉底对话均为自研代码。

### 本地首响：低于半秒

对话窗口必须等云端返回才肯动；AITutorAir 不必。它的本地管线在发出任何网络请求之前，就已经完成语音唤醒、请求 4K 抓拍并更新阶段状态。在我们这台四核 Intel i7 Mac（macOS 15.7.9）搭配 UGREEN FineCam 4K CM973 的实测中，本地首响中位数为 **324.9 毫秒**，稳稳低于 500 毫秒。4K 抓拍请求在语音起音瞬间就发出，与语音识别并行，而不是等识别结束才抓拍。

| 本地阶段 | 中位耗时 |
| :--- | ---: |
| 语音能量门激活（60 ms 音频窗 + 处理） | 60.2 ms |
| 4K 抓拍请求（语音起音即发出，与 ASR 并行） | 264.6 ms |
| 阶段状态更新 | 0.1 ms |
| **本地首响合计** | **324.9 ms** |
| 可选预览解码（800×450） | 18.0 ms |
| 4K 摆正 + 题区裁剪（合成题纸） | 约 531 ms |

云端模型的首个 token 另计，取决于你的服务商；使用低价 DeepSeek flash 档位时，我们观察到约 **2.5–6.4 秒**。关键在于：现场反应是即时的——摄像头、阶段指示和本地图像管线从不等候远程服务器。完整方法与原始数据见 [`docs/launch/local_500ms_benchmark.json`](docs/launch/local_500ms_benchmark.json)。

### 4K 抓拍，任意角度自动摆正

视觉模型需要返回两样东西：**题目区域**以及它的**旋转角度**（`【角度】θ`）。本地再用投影法估计器对该角度精修并与模型角度融合，随后对 4K 原图旋转、裁切，把完整题块放进右侧题目卡，不切字、不歪行。于是左侧是铺满宽屏的白板，右侧是清晰端正的题目。

### 界面截图

<div align="center">

> 截图与演示素材使用**自编合成模拟题纸**。

*22 秒演示（GIF；MP4 见 [`docs/launch/demo_aitutorair_r7.mp4`](docs/launch/demo_aitutorair_r7.mp4)）：*

![AITutorAir r7 演示](docs/launch/demo_aitutorair_r7.gif)

![板上讲解完成的题目](docs/screenshots/aitutorair_r5_answered_20261227.png)

*五阶段状态机（接收 → 转换 → 处理 → 下发 → 执行）：定制 SVG 图标、可见连线、双上行指示（↑ 指令式 / ↻ 静默 60s/关）与 本机 → 云端 → 模型 → 白板 拓扑；含待机、各阶段进行中、已完成耗时、失败态与静默上行开启态：*

![五阶段状态机各状态](docs/screenshots/aitutorair_r5_stageflow_states_20261227.png)

*识别出的题目区域裁剪（示例）：*

![识别区域裁剪](docs/screenshots/demo_region_synthetic_20261227.png)

*r7 — 宽屏（2400×1080）：白板左右满屏铺开，右侧显示摆正后的完整清晰题块（自编合成题纸）：*

![r7 宽屏满屏](docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png)

</div>

### 关于作者

AITutorAir 是一个独立开源项目，由就读于上海**复旦大学附属中学（复旦附中）**的一位热爱数学的学生发起。它起初只是作者自用的复习工具，后来长成了一个本地优先的辅导工作台：一个让人把题真正想明白、而不是替人把题做完的地方。项目公开出来，是希望更多同学、家长和老师能在自己的电脑上、用自己的模型密钥用上它。

---

## 为什么做 AITutorAir？

- **本地首响低于 500 毫秒。** 语音能量门、4K 抓拍请求与阶段显示在中位 324.9 毫秒内完成；云端推理另计，从不拖住现场反馈。
- **4K 抓拍，自动摆正。** 模型返回旋转角度，本地投影精修融合后把任意倾斜的题纸摆正，完整裁进右侧题目卡。
- **是引导，不是答案机。** 用启发式提问、分步提示和另类解法陪学生自己想，把思考留在学生手里。
- **默认本地优先。** 应用数据、会话记忆与设备端语音识别都留在自己电脑上；云端模型只看到你主动发送的画面和文字。
- **便宜、透明。** 自备一个便宜的 OpenAI 兼容大模型密钥（DeepSeek 的 flash/chat 档位是推荐默认），没有订阅、没有按人头收费、不绑定账号。
- **为真实作业场景而做。** 覆盖中学到大学低年级的数学、物理、化学，内置函数图像、电路、立体几何、元素周期表等离线互动组件。

### 适合谁

- **家长**：想给孩子找一个耐心、低成本的复习助手。
- **初高中同学**：遇到不会的题，在放弃前先得到一点提示。
- **大学生 / 独立学习者**：研究本地优先的 AI 家教架构与实现。

---

## 工作流程

1. **看。** 本地摄像头桥接采集作业本 / 讲义画面，运动门控判断哪一帧值得读，阶段显示在本地半秒内响应。
2. **读与摆正。** 视觉模型定位题目区域，返回题干文字，并给出旋转角度；本地投影估计器精修并融合角度，把完整、端正的题块裁进右侧栏顶部的题目卡。
3. **教。** 苏格拉底模块判断该给提示、给下一步，还是换一种方法——先不揭晓答案。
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
#   打开 .env.local，把 DEEPSEEK_API_KEY / SKYDIVE_API_TOKEN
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
- 全部变量见 [`.env.example`](.env.example) 与 [`config.example.toml`](config.example.toml)。家教端读取 `DEEPSEEK_API_KEY` 或别名 `SKYDIVE_API_TOKEN`。

### 配置文件说明

| 文件 | 用途 |
| :--- | :--- |
| `.env.local` | 真实密钥 / 端点（Git 忽略，由 `.env.example` 复制） |
| `config.toml` | 本地运行调优（Git 忽略，由 `config.example.toml` 复制） |
| `tutor/board_config.json` | 教学板调优（Git 忽略，模板：`tutor/board_config.example.json`） |
| `tutor/config.json` | 家教默认项（Git 忽略，模板：`tutor/config.example.json`） |

---

## 功能

- 📷 **4K 摄像头读题**：区域裁剪、运动门控、任意角度摆正
- ⚡ **本地首响低于 500 毫秒**：唤醒门控、抓拍请求与阶段显示先于云端响应
- 💬 **苏格拉底式引导**：提示、下一步、替代解法；先不给答案
- 📓 **单滚动教学板**：历史记录、断点续看、答案 / 证明视图
- 🧮 **公式渲染**（KaTeX）
- 🧪 **离线互动组件**（纯 Canvas 2D）：化学实验台、电路、立体几何、元素周期表
- 🎤 **本地唤醒 / 结束词识别**（SenseVoiceSmall + Silero VAD，设备端运行）
- 🧠 **轻量本地知识检索**（自行构建离线知识库，见下文）
- 🔁 **会话记忆**保留在本地；不上传本机数据，除非你主动发送

### 科目与组件

| 科目 | 覆盖范围 | 组件 |
| :--- | :--- | :--- |
| 数学 | 解析几何、函数、证明、例题 | 函数图像 / 立体几何 |
| 物理 | 电路、力学概念 | 电路板 |
| 化学 | 元素、反应、实验推理 | 元素周期表、化学实验台 |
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
- [ ] Windows / Linux 原生跨端打包
- [ ] 更多科目（英语、历史）与更丰富的公式 / 图形编辑
- [ ] 可插拔的模型提供方适配，以及本地模型一等公民支持
- [ ] 更完整的课标对齐练习题库

## 开发

```bash
.venv/bin/pytest tutor/ -q    # 家教端离线测试，不调用外部大模型
.venv/bin/python tools/bench_local_500ms.py   # 复现本地延迟实测数据
```

- 家教流程在 `tutor/`；可复用的 agent 运行时在 `src/skydive_agent/`。
- 修改打包的第三方资产前，请先阅读 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。
- 版本记录见 [CHANGELOG.md](CHANGELOG.md) 与 [Releases](https://github.com/TerraShrine/AITutorAir/releases)。

---

## 许可与致谢

- **AITutorAir** 代码以 **Apache-2.0** 许可发布（见 [LICENSE](LICENSE)）。
- 第三方组件及其许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。主要包括：KaTeX（MIT）、three.js（MIT）、MuJoCo（Apache-2.0）、Noto Sans（OFL 1.1）、NumPy/httpx/Starlette/uvicorn/websockets（BSD-3）、OpenCV（Apache-2.0）、PySide6（LGPL-3.0）。
- 设备端语音模型（SenseVoiceSmall、Silero VAD）按各自模型许可在本地下载，**未**打包进本仓库。
- **允许二次开发**：在遵守 Apache License 2.0 的前提下，可自由使用、修改、商用与再分发；请保留 [LICENSE](LICENSE) 与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 中的声明与署名，标注你所做的修改，并保留专利授权条款。
- AITutorAir 借鉴了快速陪伴式 AI 教学的思路，但未包含任何 Skydive / Skydive 风格项目的代码。

## 关键词聚类（SEO keyword cluster）

**中文：** AI 家教、AI 助教、AI 伴学、AI 智能体、AI 学习助手、摄像头读题、摄像头作业辅导、拍照解题、4K 试卷识别、4K 文档拍摄、拍照转文字、OCR 文字识别、多模态大模型、多模态 OCR、视觉语言模型（VLM）、任意角度摆正、透视校正、文档摆正、计算机视觉、苏格拉底式辅导、苏格拉底式教学、互动白板、互动教学板、本地优先、离线 AI 伴学、自带模型密钥（BYOK）、DeepSeek 助教、OpenAI 兼容学习应用、大语言模型、macOS、Python、STEM 学习、开源教育、EdTech、教育辅助、高中数学辅导、物理辅导、化学辅导、作业本识别、实时 AI 辅导、自学者工具、500 毫秒本地响应、复旦附中。

**English:** AI Tutor, AI Tutoring, AI Agent, AI Study Companion, Camera Homework Helper, 4K Document Capture, Photo-to-Text, OCR, Multimodal LLM, Multimodal OCR, Vision-Language Model (VLM), vision-language angle correction, Deskew / Perspective Correction, Document Deskew, Computer Vision, Socratic Tutoring, Interactive Whiteboard, Local-first, BYOK (bring your own key), DeepSeek, OpenAI-compatible, LLM, macOS, Python, STEM learning, EdTech, Open-source education, high-school math / physics / chemistry tutoring, study assistant, notebook reader, real-time AI coaching, sub-500ms local response, Fudan Affiliated High School.

---

<div align="center">
<sub>由上海复旦大学附属中学（复旦附中）一位热爱数学的学生发起。</sub>
</div>