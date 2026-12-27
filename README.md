<div align="center">

<img src="assets/avatar/avatar_preview.png" width="120" alt="AITutorAir avatar" />

# AITutorAir <sup>ATA</sup>

**AI 巡光伴学 · An open-source, local-first AI study companion that watches your notebook and coaches you Socratically.**

<p>
  <a href="https://github.com/TerraShrine/AITutorAir"><img src="https://img.shields.io/badge/version-v0.1.0--r7-7c3aed?style=flat-square" alt="Version" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=flat-square" alt="Apache-2.0" /></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/Changelog-v0.1.0--r7-0ea5e9?style=flat-square" alt="Changelog" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/中文-简体中文-d64292?style=flat-square" alt="简体中文" /></a>
  <br />
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9?style=flat-square" alt="Platforms" />
  <img src="https://img.shields.io/badge/status-WIP%20%E2%80%94%20early%20release-f59e0b?style=flat-square" alt="Status" />
</p>

**English** &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a>

</div>

---

## What is AITutorAir?

**AITutorAir** (pronounced *AI-Tutor-Air*, short **ATA** — "AI Tutor + Air"; Chinese
identity: **AI 巡光伴学**) is an open-source, local-first AI study companion and
Socratic AI tutor. It turns a Mac into a **4K camera notebook reader**: a
webcam or phone-style photo of a worksheet goes through multimodal OCR and
vision-language **deskew / perspective correction**, becomes a clean question
region on the right, and is explored with Socratic hints on a full-width
**interactive whiteboard** — instead of handing you the answer.

It is also a practical **AI Agent** workspace for STEM learning: the vision
pipeline reads printed questions and formulas, interactive widgets draw
functions, geometry, circuits and chemistry setups, and the tutor works with
**DeepSeek** or any **OpenAI-compatible** model via a bring-your-own-key
(BYOK) setup. The app stays local-first on macOS while you control which frame
or text is sent to the cloud model.

It started as a **high-school science project and a self-use tool**, and it is
open so that other students, parents, and self-learners can run it on their
own machine with their own model key.

> **Independence note:** AITutorAir is a fresh implementation. It is inspired by
> the *idea* of fast, companion-style AI tutoring in the style of public
> "Skydive"-like demos, but it **does not include or adapt any Skydive
  / Skydive-style source code**. Our tutoring board, widgets, vision-region
  pipeline and Socratic flow are our own original code.

### Screenshots

<div align="center">

> All screenshots and demo assets use a **self-written synthetic demo paper** (not a real student worksheet, school, camera frame, or personal information).

![Answered question on the board](docs/screenshots/aitutorair_r5_answered_20261227.png)

*Five-stage pipeline widget (Receive → Convert → Process → Downlink → Execute) with custom SVG icons, visible connectors, dual uplink pills (↑ direct / ↻ silent 60s/off), and 本机 → 云端 → 模型 → 白板 topology: idle, each active stage, completed timings, failure, and silent-upload-on states:*

![Five-stage pipeline states](docs/screenshots/aitutorair_r5_stageflow_states_20261227.png)

*Recognized worksheet region crop (example):*

![Recognized region crop](docs/screenshots/demo_region_synthetic_20261227.png)

*r7 — wide screen (2400×1080): the answer board fills the full width, and the right card shows the complete deskewed question region (self-written synthetic paper):*

![r7 wide layout](docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png)

</div>

---


### Brand asset candidates (pending confirmation)

Two original fully-vector branding proposals are included under `assets/branding/` (SVG + preview/512 PNG, built by `tools/build_brand_assets.py`):

| Proposal | Vector source | Preview |
| :--- | :--- | :--- |
| Tu Di Wen avatar | [`assets/branding/avatar_tudiwen.svg`](assets/branding/avatar_tudiwen.svg) | ![avatar_tudiwen](assets/branding/avatar_tudiwen_512.png) |
| AR Turtle icon | [`assets/branding/icon_ar_turtle.svg`](assets/branding/icon_ar_turtle.svg) | ![icon_ar_turtle](assets/branding/icon_ar_turtle_512.png) |

> These are **candidate assets only**. The current AITutorAir app name, icon and avatar are intentionally unchanged until the relationship between AR Turtle and AITutorAir is confirmed.


## Why AITutorAir?

- **Affordable tutoring.** Bring your own low-cost OpenAI-compatible LLM key
  (DeepSeek's cheap flash/chat tier is a good default). No subscription, no
  per-seat pricing, no account locked in.
- **A companion, not a answer machine.** It asks leading questions, gives
  step-by-step hints, and keeps the reasoning effort in your hands — matching
  Socratic tutoring rather than dumping a finished solution.
- **Local-first.** App data, session memory and local ASR live on your own
  machine. The cloud model only sees the frames/text you choose to send.
- **Built for real study.** Covers high-school and early-college subjects
  (math, physics, chemistry), with small interactive widgets for formulas,
  circuits, 3D geometry and the periodic table.

### Who it is for

- **Parents** who want a low-cost, patient study assistant for their children.
- **Middle- and high-school students** who want hints before giving up on a problem.
- **College / self-learners** exploring a local AI tutor architecture.

---

## How it works

1. **Look.** A local camera bridge captures the notebook / worksheet; a
   motion gate decides when the frame is worth reading.
2. **Read.** The vision model identifies the question region and re-types the
   prompt in text, so you can confirm the problem was picked up correctly.
3. **Coach.** A Socratic module decides whether to hint, suggest a next step,
   or offer another method — without revealing the answer first.
4. **Draw.** The interactive board renders formulas (KaTeX), interactive
   widgets and step notes in a single scrolling conversation.

The on-device ASR (SenseVoiceSmall over sherpa-onnx) handles wake/end words
locally; the cloud LLM is called only for the reasoning step.

---

## Quick start

> Tested primarily on macOS (Intel x86_64). Windows / Linux are in progress.

```bash
# 1. Clone
git clone https://github.com/TerraShrine/AITutorAir.git
cd AITutorAir

# 2. Virtual environment
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -e .

# 3. Configure your own key (never commit this file)
cp .env.example .env.local
#   open .env.local and set DEEPSEEK_API_KEY / SKYDIVE_API_TOKEN
#   with your own OpenAI-compatible model key

# 4. (Optional) copy and tune the local config template
cp config.example.toml config.toml

# 5. Run the tutor
python tutor/app.py
```

### Bring your own model key

- **Default recommendation:** DeepSeek-compatible endpoint, cheap flash/chat
  model on your account.
- Any **OpenAI-compatible** `/v1/chat/completions` endpoint works (other
  providers, or a local model served with an OpenAI-compatible gateway).
- Put the secret in `.env.local` (gitignored) or in the app settings UI —
  **never** paste it into a committed file, README, or screenshot.
- See [`.env.example`](.env.example) and [`config.example.toml`](config.example.toml)
  for every variable. The tutor reads the key from `DEEPSEEK_API_KEY` or the
  `SKYDIVE_API_TOKEN` alias.

### Configuration files

| File | Purpose |
| :--- | :--- |
| `.env.local` | Your real API key / endpoint (gitignored; copied from `.env.example`) |
| `config.toml` | Local runtime tuning (gitignored; copied from `config.example.toml`) |
| `tutor/board_config.json` | Board/tutor tuning (gitignored; template: `tutor/board_config.example.json`) |
| `tutor/config.json` | Tutor defaults (gitignored; template: `tutor/config.example.json`) |

---

## Features

- 📷 **Camera-based notebook reading** with region crop and motion gating
- 💬 **Socratic coaching** — hints, next steps, alternative methods; answers withheld until asked
- 📓 **Single scrolling board** with history, resume, and an answer/proof view
- 🧮 **Math rendering** (KaTeX) for formulas and equations
- 🧪 **Interactive widgets** (pure Canvas 2D, offline): chemistry lab, circuit, 3D geometry, periodic table
- 🎤 **Local wake/end-word ASR** (on-device SenseVoiceSmall + Silero VAD)
- 🧠 **Lightweight local knowledge lookup** (build your own offline KB; see below)
- 🔁 **Session memory** kept locally; nothing leaves the machine unless you send it

### Subjects & widgets

| Subject | Covered | Widget |
| :--- | :--- | :--- |
| Math | Analytic geometry, functions, proofs, worked examples | Graph / 3D geometry |
| Physics | Circuits, mechanics concepts | Circuit board |
| Chemistry | Elements, reactions, lab reasoning | Periodic table, chemistry lab |
| General | Study methods, error diagnosis, exam anxiety | Socratic prompts |

---

## Local knowledge base (not redistributed)

The tutor can inject locally built textbook/handout notes as context. The
public repo **does not include** any third-party textbook excerpts: build the
knowledge base yourself from materials you are licensed to use. See
[`knowledge/README.md`](knowledge/README.md) for the local KB layout and
build flow.

---

## Roadmap

- [x] Camera reading + vision question capture + Socratic hint flow
- [x] Interactive offline widgets (circuit, chemistry, 3D geometry, periodic table)
- [x] Local wake-word ASR and session history
- [ ] Cross-platform Windows / Linux native builds
- [ ] More subjects (English, history) and richer formula/figure editing
- [ ] Pluggable model provider adapters and a local-LLM first-class path
- [ ] Richer curriculum-aligned practice banks

## Development

```bash
.venv/bin/pytest tutor/ -q    # offline tutor tests, no external LLM call
```

- Core tutoring flow lives in `tutor/`; the reusable agent runtime is in `src/skydive_agent/`.
- Read [docs/License审计报告.md](docs/License审计报告.md) before modifying bundled third-party assets.
- Release hygiene: follow [docs/发布流程与敏感信息扫描清单.md](docs/发布流程与敏感信息扫描清单.md).

---

## License & acknowledgements

- **AITutorAir** code is released under the **Apache-2.0** license (see [LICENSE](LICENSE)).
- Third-party components and their licenses are listed in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Notable: KaTeX (MIT),
  three.js (MIT), MuJoCo (Apache-2.0), Noto Sans (OFL 1.1), NumPy/httpx/
  Starlette/uvicorn/websockets (BSD-3), OpenCV (Apache-2.0), PySide6 (LGPL-3.0).
- On-device speech models (SenseVoiceSmall, Silero VAD) are downloaded locally
  under their own model licenses and are **not** bundled here.
- **You may reuse, modify, and redistribute AITutorAir**, including commercially, under the terms of the Apache License 2.0: keep the [LICENSE](LICENSE) and [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) notices, mark your changes, and retain the patent grant.
- AITutorAir is inspired by the idea of fast companion-style AI tutoring, but
  ships no code from any Skydive / Skydive-style project.

## SEO keyword cluster

**English:** AI Tutor, AI Tutoring, AI Agent, AI Study Companion, Camera
Homework Helper, 4K Document Capture, Photo-to-Text, OCR, Multimodal LLM,
Multimodal OCR, Vision-Language Model (VLM), vision-language angle correction,
Deskew / Perspective Correction, Document Deskew, Computer Vision, Socratic
Tutoring, Interactive Whiteboard, Local-first, BYOK (bring your own key),
DeepSeek, OpenAI-compatible, LLM, macOS, Python, STEM learning, EdTech,
Open-source education, high-school math / physics / chemistry tutoring,
study assistant, notebook reader, real-time AI coaching.

**中文：** AI 家教、AI 助教、AI 伴学、AI 智能体、AI 学习助手、摄像头读题、摄像头作业辅导、拍照解题、4K 试卷识别、4K 文档拍摄、拍照转文字、OCR 文字识别、多模态大模型、多模态 OCR、视觉语言模型（VLM）、任意角度摆正、透视校正、文档摆正、计算机视觉、苏格拉底式辅导、苏格拉底式教学、互动白板、互动教学板、本地优先、离线 AI 伴学、自带模型密钥（BYOK）、DeepSeek 助教、OpenAI 兼容学习应用、大语言模型、macOS、Python、STEM 学习、开源教育、EdTech、教育辅助、高中数学辅导、物理辅导、化学辅导、作业本识别、实时 AI 辅导、自学者工具。

---

<div align="center">
<sub>Made by a high-school student who loves computers, AI, learning, and helping others.</sub>
</div>
