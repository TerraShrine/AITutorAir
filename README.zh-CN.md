<div align="center">

<img src="assets/avatar/avatar_preview.png" width="120" alt="AITutorAir 头像" />

# AITutorAir <sup>ATA</sup>

**AI 巡光伴学 · 一款本地优先的开源 AI 学习伴学助手：对着你的作业本，用苏格拉底式提问引导你自己想出来。**

<p>
  <a href="https://github.com/TerraShrine/AITutorAir"><img src="https://img.shields.io/badge/version-v0.1.0--r7-7c3aed?style=flat-square" alt="版本" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=flat-square" alt="Apache-2.0" /></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/更新日志-v0.1.0--r7-0ea5e9?style=flat-square" alt="更新日志" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="README.md"><img src="https://img.shields.io/badge/English-README-0ea5e9?style=flat-square" alt="English" /></a>
  <br />
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9?style=flat-square" alt="平台" />
  <img src="https://img.shields.io/badge/status-WIP%20%E2%80%94%20%E9%A6%96%E7%89%88%E9%A2%84%E8%A7%88-f59e0b?style=flat-square" alt="状态" />
</p>

<a href="README.md">English</a> &nbsp;·&nbsp; **简体中文**

</div>

---

## AITutorAir 是什么？

**AITutorAir**（读作 *AI-Tutor-Air*，简写 **ATA**，取自「AI Tutor + Air」；中文气质：**AI 巡光伴学**）是一个开源、本地优先的 AI 学习伴学助手与 **AI 家教**。它把 Mac 变成一台 **4K 摄像头读题器**：用摄像头或照片拍下作业本，经过多模态 OCR 与**视觉语言模型（VLM）**的任意角度摆正 / 透视校正，在右侧还原出干净完整的题目区域，再在白板式**互动白板**上用苏格拉底式提问带你思考——而不是直接把答案塞给你。

它也是一个面向 STEM 学习的 **AI 智能体**工作台：视觉流程能读印刷题干与公式，互动组件可画函数、平面与立体几何、电路和化学实验装置；模型侧支持 **DeepSeek** 以及任意 **OpenAI 兼容（OpenAI-compatible）**接口，采用**自带模型密钥（BYOK）**的方式。应用在 macOS 上保持本地优先，由你决定哪一帧画面或哪段文字发往云端模型。

它最初是一个**高中生科创项目和自用工具**，现在开源出来，让其他同学、家长和自学者都能在自己的电脑上、用自己的模型密钥跑起来。

> **独立性说明：** AITutorAir 是全新实现。它借鉴了公开的“Skydive 类”快速陪伴式 AI 教学这一**思路**，但**没有引用或改造任何 Skydive / Skydive 风格项目的源代码**。教学板、互动组件、视觉区域识别流程和苏格拉底对话均为自研代码。

### 界面截图

<div align="center">

> 截图与演示素材使用**自编合成模拟题纸**。

![板上讲解完成的题目](docs/screenshots/aitutorair_r5_answered_20261227.png)

*五阶段状态机（接收 → 转换 → 处理 → 下发 → 执行）：定制 SVG 图标、可见连线、双上行指示（↑ 指令式 / ↻ 静默 60s/关）与 本机 → 云端 → 模型 → 白板 拓扑；含待机、各阶段进行中、已完成耗时、失败态与静默上行开启态：*

![五阶段状态机各状态](docs/screenshots/aitutorair_r5_stageflow_states_20261227.png)

*识别出的题目区域裁剪（示例）：*

![识别区域裁剪](docs/screenshots/demo_region_synthetic_20261227.png)

*r7 — 宽屏（2400×1080）：白板左右满屏铺开，右侧显示摆正后的完整清晰题块（自编合成题纸）：*

![r7 宽屏满屏](docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png)

</div>

---


### 品牌素材候选（待确认）

`assets/branding/` 收录两套纯矢量原创品牌方案（SVG + 预览/512 PNG，由 `tools/build_brand_assets.py` 生成）：

| 方案 | 矢量源文件 | 预览 |
| :--- | :--- | :--- |
| 土地文头像 | [`assets/branding/avatar_tudiwen.svg`](assets/branding/avatar_tudiwen.svg) | ![avatar_tudiwen](assets/branding/avatar_tudiwen_512.png) |
| AR Turtle 图标 | [`assets/branding/icon_ar_turtle.svg`](assets/branding/icon_ar_turtle.svg) | ![icon_ar_turtle](assets/branding/icon_ar_turtle_512.png) |

> 目前仅作为**候选素材**入库；AITutorAir 当前应用名、图标与头像保持不变，待确认 AR Turtle 与 AITutorAir 的关系后再决定是否采用。


## 为什么做 AITutorAir？

- **负担得起的辅导。** 自备一个便宜的 OpenAI 兼容大模型密钥（DeepSeek 的 flash/chat 档位是推荐默认），没有订阅、没有按人头收费、不绑定某一家账号。
- **是伴学，不是答案机。** 它用引导式提问、分步提示、另一种解法来陪你思考，先不把答案亮出来。
- **本地优先。** 应用数据、会话记忆和本地语音识别都留在自己电脑上；云端模型只看到你选择上传的画面和文字。
- **面向真实学习。** 覆盖高中到大学低年级的数学、物理、化学等科目，内置公式、电路、立体几何、元素周期表等离线互动组件。

### 适合谁

- **家长**：想给孩子找一个耐心、低成本的学习助手。
- **初高中同学**：遇到不会的题，在放弃前先拿到提示。
- **大学生 / 自学者**：研究本地 AI 助教的架构与实现。

---

## 工作流程

1. **看。** 本地摄像头桥接采集作业本/讲义画面，运动门控判断这一帧值不值得读。
2. **读。** 视觉模型定位题目区域并把题干重新打成文字，方便你确认题目识别正确。
3. **教。** 苏格拉底模块判断该给提示、给下一步、还是给另一种方法——先不揭晓答案。
4. **画。** 互动板在同一个可滚动的对话里渲染公式（KaTeX）、互动组件和分步笔记。

唤醒词 / 结束词由本地 ASR（基于 sherpa-onnx 的 SenseVoiceSmall）识别；只有推理步骤才调用云端大模型。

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

# 5. 启动伴学助手
python tutor/app.py
```

### 自备模型密钥

- **推荐默认：** DeepSeek 兼容端点，使用你账号上便宜的 flash/chat 档位模型。
- 任意 **OpenAI 兼容**的 `/v1/chat/completions` 端点均可（其他厂商，或本地模型经 OpenAI 兼容网关提供）。
- 密钥放在 `.env.local`（已被 Git 忽略）或应用设置界面填写；**绝不要**写进提交的文件、README 或截图。
- 全部变量见 [`.env.example`](.env.example) 与 [`config.example.toml`](config.example.toml)。伴学端读取 `DEEPSEEK_API_KEY` 或别名 `SKYDIVE_API_TOKEN`。

### 配置文件说明

| 文件 | 用途 |
| :--- | :--- |
| `.env.local` | 真实密钥 / 端点（Git 忽略，由 `.env.example` 复制） |
| `config.toml` | 本地运行调优（Git 忽略，由 `config.example.toml` 复制） |
| `tutor/board_config.json` | 教学板调优（Git 忽略，模板：`tutor/board_config.example.json`） |
| `tutor/config.json` | 伴学默认项（Git 忽略，模板：`tutor/config.example.json`） |

---

## 功能

- 📷 **摄像头读题**：区域裁剪 + 运动门控
- 💬 **苏格拉底式引导**：提示、下一步、替代解法；先不给答案
- 📓 **单滚动教学板**：历史记录、断点续看、答案/证明视图
- 🧮 **公式渲染**（KaTeX）
- 🧪 **离线互动组件**（纯 Canvas 2D）：化学实验台、电路、立体几何、元素周期表
- 🎤 **本地唤醒/结束词识别**（SenseVoiceSmall + Silero VAD，设备端运行）
- 🧠 **轻量本地知识检索**（自行构建离线知识库，见下文）
- 🔁 **会话记忆**保留在本地；不上传本机数据，除非你主动发送

### 科目与组件

| 科目 | 覆盖范围 | 组件 |
| :--- | :--- | :--- |
| 数学 | 解析几何、函数、证明、例题 | 函数图像 / 立体几何 |
| 物理 | 电路、力学概念 | 电路板 |
| 化学 | 元素、反应、实验推理 | 元素周期表、化学实验台 |
| 通用 | 学习方法、错题诊断、考试焦虑 | 苏格拉底提示 |

---

## 本地知识库（不随仓库分发）

伴学端可以把本地整理的讲义/教材笔记作为上下文注入。公开仓库**不包含**任何第三方教材正文：请基于你有权使用的资料自行构建知识库。本地知识库结构与构建方式见 [`knowledge/README.md`](knowledge/README.md)。

---

## 路线图

- [x] 摄像头读题 + 视觉抓题 + 苏格拉底提示流程
- [x] 离线互动组件（电路、化学、立体几何、元素周期表）
- [x] 本地唤醒词识别与会话历史
- [ ] Windows / Linux 原生跨端打包
- [ ] 更多科目（英语、历史）与更丰富的公式/图形编辑
- [ ] 可插拔的模型提供方适配，以及本地模型一等公民支持
- [ ] 更完整的课标对齐练习题库

## 开发

```bash
.venv/bin/pytest tutor/ -q    # 伴学端离线测试，不调用外部大模型
```

- 伴学流程在 `tutor/`；可复用的 agent 运行时在 `src/skydive_agent/`。
- 修改打包的第三方资产前，请先阅读 [docs/License审计报告.md](docs/License审计报告.md)。
- 版本记录见 [CHANGELOG.md](CHANGELOG.md) 与 [Releases](https://github.com/TerraShrine/AITutorAir/releases)。

---

## 许可与致谢

- **AITutorAir** 代码以 **Apache-2.0** 许可发布（见 [LICENSE](LICENSE)）。
- 第三方组件及其许可见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。主要包括：KaTeX（MIT）、three.js（MIT）、MuJoCo（Apache-2.0）、Noto Sans（OFL 1.1）、NumPy/httpx/Starlette/uvicorn/websockets（BSD-3）、OpenCV（Apache-2.0）、PySide6（LGPL-3.0）。
- 设备端语音模型（SenseVoiceSmall、Silero VAD）按各自模型许可在本地下载，**未**打包进本仓库。
- **允许二次开发**：在遵守 Apache License 2.0 的前提下，可自由使用、修改、商用与再分发；请保留 [LICENSE](LICENSE) 与 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) 中的声明与署名，标注你所做的修改，并保留专利授权条款。
- AITutorAir 借鉴了快速陪伴式 AI 教学的思路，但未包含任何 Skydive / Skydive 风格项目的代码。

## 关键词聚类（SEO keyword cluster）

**中文：** AI 家教、AI 助教、AI 伴学、AI 智能体、AI 学习助手、摄像头读题、摄像头作业辅导、拍照解题、4K 试卷识别、4K 文档拍摄、拍照转文字、OCR 文字识别、多模态大模型、多模态 OCR、视觉语言模型（VLM）、任意角度摆正、透视校正、文档摆正、计算机视觉、苏格拉底式辅导、苏格拉底式教学、互动白板、互动教学板、本地优先、离线 AI 伴学、自带模型密钥（BYOK）、DeepSeek 助教、OpenAI 兼容学习应用、大语言模型、macOS、Python、STEM 学习、开源教育、EdTech、教育辅助、高中数学辅导、物理辅导、化学辅导、作业本识别、实时 AI 辅导、自学者工具。

**English:** AI Tutor, AI Tutoring, AI Agent, AI Study Companion, Camera Homework Helper, 4K Document Capture, Photo-to-Text, OCR, Multimodal LLM, Multimodal OCR, Vision-Language Model (VLM), vision-language angle correction, Deskew / Perspective Correction, Document Deskew, Computer Vision, Socratic Tutoring, Interactive Whiteboard, Local-first, BYOK (bring your own key), DeepSeek, OpenAI-compatible, LLM, macOS, Python, STEM learning, EdTech, Open-source education, high-school math / physics / chemistry tutoring, study assistant, notebook reader, real-time AI coaching.

---

<div align="center">
<sub>由一名热爱计算机、热爱 AI、热爱学习、也乐于帮助别人的高中生制作。</sub>
</div>
