<div align="center">

<p>
  <img src="assets/branding/avatar_tudiwen_512.png" width="88" alt="Tu Di Wen — author avatar" />
  &nbsp;&nbsp;
  <img src="assets/branding/icon_ar_turtle_512.png" width="112" alt="AR Turtle — AITutorAir project icon" />
</p>

# AITutorAir <sup>ATA</sup>

**AI 巡光伴学 · An open-source, local-first AI tutor that reads your notebook and guides you towards the answer — with a local first response in under 500 ms.**

<p>
  <a href="https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r7"><img src="https://img.shields.io/badge/version-v0.1.0--r7-7c3aed?style=flat-square" alt="Version" /></a>
  <a href="https://github.com/TerraShrine/AITutorAir/stargazers"><img src="https://img.shields.io/github/stars/TerraShrine/AITutorAir?style=flat-square&color=7c3aed" alt="GitHub stars" /></a>
  <a href="https://github.com/TerraShrine/AITutorAir/forks"><img src="https://img.shields.io/github/forks/TerraShrine/AITutorAir?style=flat-square&color=0ea5e9" alt="GitHub forks" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=flat-square" alt="Apache-2.0" /></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/Changelog-v0.1.0--r7-0ea5e9?style=flat-square" alt="Changelog" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/中文-简体中文-d64292?style=flat-square" alt="简体中文" /></a>
  <br />
  <img src="https://img.shields.io/badge/local%20first%20response-%3C500%20ms-10b981?style=flat-square" alt="Local first response under 500 ms" />
  <img src="https://img.shields.io/badge/capture-4K%20%C2%B7%20any--angle%20deskew-7c3aed?style=flat-square" alt="4K capture with any-angle deskew" />
  <img src="https://img.shields.io/badge/platform-macOS%20%7C%20Windows%20%7C%20Linux-0ea5e9?style=flat-square" alt="Platforms" />
  <img src="https://img.shields.io/badge/status-WIP%20%E2%80%94%20early%20release-f59e0b?style=flat-square" alt="Status" />
</p>

**English** &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a>

</div>

---

## What is AITutorAir?

**AITutorAir** (pronounced *AI-Tutor-Air*, short **ATA** — "AI Tutor + Air"; Chinese
identity: **AI 巡光伴学**) is an open-source, local-first AI tutor for the Mac. It
turns a webcam into a **4K notebook reader**: an ordinary photograph of a
worksheet passes through multimodal OCR and vision-language
**deskew / perspective correction**, and emerges as a clean, complete question
in the card at the top of the right-hand rail. From there, the pupil reasons
the problem through on a full-width **interactive whiteboard**, guided by
Socratic hints rather than handed a finished solution.

It is also a practical **AI Agent** workspace for STEM subjects: the vision
pipeline reads printed questions and formulas, interactive widgets draw
functions, geometry, circuits and chemistry apparatus, and the tutor works with
**DeepSeek** or any **OpenAI-compatible** model through a bring-your-own-key
(BYOK) arrangement. The application stays local-first on macOS; you decide
which frame or passage is sent to the cloud model.

AITutorAir began as a personal revision tool and is now released openly so that
other pupils, parents, teachers and independent learners can run it on their
own hardware, with their own model key.

> **Independence note:** AITutorAir is a fresh implementation. It takes
> inspiration from the *idea* of fast, companion-style AI tutoring seen in
> public "Skydive"-style demonstrations, but it **contains no code from any
> Skydive or Skydive-style project**. The tutoring board, widgets, vision-region
> pipeline and Socratic dialogue are all original work.

### Local first response: under half a second

A chat window waits for the cloud before it can react. AITutorAir does not: its
local pipeline wakes on speech, requests a 4K frame and updates the stage
display **before** any network call is made. On our four-core Intel i7 Mac
(macOS 15.7.9) with a UGREEN FineCam 4K CM973, the measured median is
**324.9 ms** — comfortably inside half a second. The 4K capture request is
issued at speech onset, so it overlaps speech recognition instead of waiting
for it.

| Local stage | Median |
| :--- | ---: |
| Speech energy-gate activation (60 ms audio window + processing) | 60.2 ms |
| 4K frame capture request (issued at speech onset, overlaps ASR) | 264.6 ms |
| Stage-status update | 0.1 ms |
| **Local first-response total** | **324.9 ms** |
| Optional preview decode (800×450) | 18.0 ms |
| 4K deskew + question crop (synthetic page) | ~531 ms |

The cloud model's first token is additional and depends on your provider; we
observed roughly **2.5–6.4 s** with a low-cost DeepSeek flash tier. The point is
that the room reacts instantly — the camera, the stage indicator and the local
image pipeline never wait on a remote server. Full method and raw figures:
[`docs/launch/local_500ms_benchmark.json`](docs/launch/local_500ms_benchmark.json).

### 4K capture, straightened at any angle

The vision model is asked to return two things: the question region **and its
rotation angle** (`【角度】θ`). Locally, a projection-based estimator refines
that angle and fuses the two estimates; the 4K frame is then rotated and the
complete question block is cropped into the right-hand card, with no clipped
ink or skewed lines. The result is a full-width board on the left and a
readable, upright question on the right.

### Screenshots

<div align="center">

> All screenshots and demo assets use a **self-written synthetic demo paper**.

*22-second walkthrough (GIF; MP4 in [`docs/launch/demo_aitutorair_r7.mp4`](docs/launch/demo_aitutorair_r7.mp4)):*

![AITutorAir r7 walkthrough](docs/launch/demo_aitutorair_r7.gif)

![Answered question on the board](docs/screenshots/aitutorair_r5_answered_20261227.png)

*Five-stage pipeline widget (Receive → Convert → Process → Downlink → Execute) with custom SVG icons, visible connectors, dual uplink pills (↑ direct / ↻ silent 60s/off), and 本机 → 云端 → 模型 → 白板 topology: idle, each active stage, completed timings, failure, and silent-upload-on states:*

![Five-stage pipeline states](docs/screenshots/aitutorair_r5_stageflow_states_20261227.png)

*Recognized worksheet region crop (example):*

![Recognized region crop](docs/screenshots/demo_region_synthetic_20261227.png)

*r7 — wide screen (2400×1080): the answer board fills the full width, and the right card shows the complete deskewed question region (self-written synthetic paper):*

![r7 wide layout](docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png)

</div>

### About the author

AITutorAir is an independent open-source project founded by a mathematics
enthusiast at **Fudan University High School (Fudan Affiliated High School)** in
Shanghai — 复旦大学附属中学（复旦附中）. What began as a personal revision
tool has grown into a local-first tutoring workspace: a place to think a
problem through properly, rather than have it solved for you. The project is
published openly in the hope that other pupils, parents and teachers can run
it on their own machines, with their own model key.

---

## Why AITutorAir?

- **A local first response in under 500 ms.** The wake-gate, 4K capture request
  and stage display react locally in a measured 324.9 ms median; cloud reasoning
  sits on top and never blocks the room.
- **4K capture, straightened automatically.** The model returns a rotation
  angle; local projection refinement fuses it, straightens any tilt and crops
  the whole question into the right-hand card.
- **Guidance, not a crib.** It asks leading questions, offers staged hints and
  suggests alternative methods, keeping the reasoning with the pupil.
- **Local-first by design.** Application data, session memory and on-device ASR
  stay on your machine; the cloud model sees only the frame or text you choose
  to send.
- **Affordable and transparent.** Bring your own low-cost OpenAI-compatible LLM
  key (DeepSeek's cheap flash/chat tier is a sensible default). No subscription,
  no per-seat pricing, no locked-in account.
- **Made for real schoolwork.** Covers secondary-school and early-university
  mathematics, physics and chemistry, with small offline widgets for graphs,
  circuits, 3D geometry and the periodic table.

### Who it is for

- **Parents** seeking an affordable, patient revision companion for their
  children.
- **Secondary-school pupils** who would rather have a nudge than a finished
  answer.
- **University students and independent learners** exploring a local-first AI
  tutor architecture.

---

## How it works

1. **Look.** A local camera bridge captures the notebook or worksheet; a motion
   gate decides when a frame is worth reading, and the stage display updates
   locally within half a second.
2. **Read and straighten.** The vision model identifies the question region and
   returns its rotation angle alongside the text prompt. A local projection
   estimator refines that angle, fuses the estimates and crops the complete,
   upright question into the card at the top of the right-hand rail.
3. **Coach.** A Socratic module decides whether to hint, suggest a next step or
   offer another method — without giving away the answer first.
4. **Draw.** The interactive board renders formulas (KaTeX), interactive widgets
   and step-by-step notes in a single scrolling conversation.

On-device ASR (SenseVoiceSmall over sherpa-onnx) handles the wake and end words
locally; the cloud LLM is called only for the reasoning step.

---

## Quick start

> Tested primarily on macOS (Intel x86_64). Windows and Linux are in progress.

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

- **Default recommendation:** a DeepSeek-compatible endpoint using the cheap
  flash/chat tier on your own account.
- Any **OpenAI-compatible** `/v1/chat/completions` endpoint will do (another
  provider, or a local model behind an OpenAI-compatible gateway).
- Keep the secret in `.env.local` (gitignored) or enter it in the app settings
  UI — **never** paste it into a committed file, the README or a screenshot.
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

- 📷 **4K camera-based notebook reading** with region crop, motion gating and
  any-angle deskew
- ⚡ **Local first response under 500 ms** — wake-gate, capture request and
  stage display react before the cloud is consulted
- 💬 **Socratic coaching** — hints, next steps and alternative methods; answers
  withheld until asked
- 📓 **Single scrolling board** with history, resume and an answer/proof view
- 🧮 **Mathematical typesetting** (KaTeX) for formulas and equations
- 🧪 **Interactive widgets** (pure Canvas 2D, offline): chemistry lab, circuit,
  3D geometry and periodic table
- 🎤 **On-device wake and end-word ASR** (SenseVoiceSmall + Silero VAD)
- 🧠 **Lightweight local knowledge lookup** (build your own offline KB; see below)
- 🔁 **Session memory** kept locally; nothing leaves the machine unless you send it

### Subjects and widgets

| Subject | Covered | Widget |
| :--- | :--- | :--- |
| Mathematics | Analytic geometry, functions, proofs, worked examples | Graph / 3D geometry |
| Physics | Circuits, mechanics concepts | Circuit board |
| Chemistry | Elements, reactions, laboratory reasoning | Periodic table, chemistry lab |
| General | Revision technique, error analysis, exam confidence | Socratic prompts |

---

## Local knowledge base (not redistributed)

The tutor can inject locally built textbook or handout notes as context. The
public repository **does not include** any third-party textbook excerpts: build
the knowledge base yourself from materials you are licensed to use. See
[`knowledge/README.md`](knowledge/README.md) for the layout and build flow.

---

## Roadmap

- [x] Camera reading + vision question capture + Socratic hint flow
- [x] 4K capture, model-returned rotation angle and local any-angle deskew
- [x] Interactive offline widgets (circuit, chemistry, 3D geometry, periodic table)
- [x] Local wake-word ASR and session history
- [ ] Cross-platform Windows / Linux native builds
- [ ] More subjects (English, history) and richer formula/figure editing
- [ ] Pluggable model provider adapters and a local-LLM first-class path
- [ ] Richer curriculum-aligned practice banks

## Development

```bash
.venv/bin/pytest tutor/ -q    # offline tutor tests, no external LLM call
.venv/bin/python tools/bench_local_500ms.py   # reproduce the local latency figures
```

- Core tutoring flow lives in `tutor/`; the reusable agent runtime is in `src/skydive_agent/`.
- Read [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) before modifying bundled third-party assets.
- Release notes and version history: see [CHANGELOG.md](CHANGELOG.md) and [Releases](https://github.com/TerraShrine/AITutorAir/releases).

---

## License & acknowledgements

- **AITutorAir** code is released under the **Apache-2.0** licence (see [LICENSE](LICENSE)).
- Third-party components and their licences are listed in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Notable: KaTeX (MIT),
  three.js (MIT), MuJoCo (Apache-2.0), Noto Sans (OFL 1.1), NumPy/httpx/
  Starlette/uvicorn/websockets (BSD-3), OpenCV (Apache-2.0), PySide6 (LGPL-3.0).
- On-device speech models (SenseVoiceSmall, Silero VAD) are downloaded locally
  under their own model licences and are **not** bundled here.
- **You may reuse, modify and redistribute AITutorAir**, including commercially,
  under the terms of the Apache License 2.0: retain the [LICENSE](LICENSE) and
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) notices, mark your changes
  and preserve the patent grant.
- AITutorAir takes inspiration from the idea of fast companion-style AI
  tutoring, but ships no code from any Skydive or Skydive-style project.

## Frequently asked questions

**Is there an open-source AI tutor for macOS that reads printed worksheets with a camera?**
Yes. AITutorAir uses a 4K webcam to capture a worksheet, asks a vision-language model for the question region and rotation angle, straightens and crops the complete question locally, and coaches the pupil with Socratic hints on an interactive whiteboard. It is Apache-2.0 open source.

**What does “local first response under 500 ms” mean?**
It is the local path before any cloud call: speech energy-gate activation (60 ms audio window plus processing, 60.2 ms), the 4K capture request issued at speech onset (264.6 ms), and the stage-status update (0.1 ms) — a 324.9 ms median on a four-core Intel i7 Mac.

**Does the model finish answering in 500 ms?**
No. The cloud model’s first token is additional: roughly 2.5–6.4 s in live tests with a low-cost DeepSeek flash tier. AITutorAir makes the room react immediately while the reasoning request runs separately.

**Can it handle tilted, sideways or upside-down worksheets?**
Yes. The model returns a continuous angle (`【角度】θ`); local projection refinement fuses it for small tilts, and for large turns the page is rotated by the model angle first and residual tilt is estimated locally, covering 0–360°. Multi-line question blocks stay intact.

**Which models, platforms and data stay local?**
Use DeepSeek or any OpenAI-compatible `/v1/chat/completions` endpoint with your own key. macOS (Intel) is tested; Windows/Linux packaging is on the roadmap. Wake-word speech recognition, session history and image processing run on the machine; only the frame or text you send reaches your model provider.

More questions: [`docs/launch/faq.md`](docs/launch/faq.md) · [中文 FAQ](docs/launch/faq.zh-CN.md).

---

## Press kit & sharing

Writing about AITutorAir, teaching with it, or sharing it with a parent group? Start here:

- [Press kit](docs/launch/press_kit.md) — quick facts, soundbites, assets and story angles
- [Press release (EN + ZH)](docs/launch/press_release.md)
- [One-click share links](docs/launch/share_links.md) — pre-filled posts for X, LinkedIn, Hacker News, Reddit, Telegram, 微博 and email
- [Outreach playbook](docs/launch/outreach_playbook.md) — teacher emails, blogger pitch and awesome-list PR drafts
- Social cards: [wide 1600×900](docs/launch/social_cards/card_wide_1600x900.png) · [square 1080](docs/launch/social_cards/card_square_1080.png) · [vertical 1242×1660 中文](docs/launch/social_cards/card_vertical_1242x1660_zh.png)
- Technical write-ups: [local first response under 500 ms](docs/launch/blog_01_local_first_tutor_under_500ms.md) · [any-angle deskew](docs/launch/blog_02_4k_any_angle_deskew.md) · [中文版 1](docs/launch/blog_01_local_first_tutor_under_500ms.zh-CN.md) · [中文版 2](docs/launch/blog_02_4k_any_angle_deskew.zh-CN.md)

Citation metadata is in [`CITATION.cff`](CITATION.cff); machine-readable project notes are in [`llms.txt`](llms.txt).

---

## SEO keyword cluster

**English:** AI Tutor, AI Tutoring, AI Agent, AI Study Companion, Camera
Homework Helper, 4K Document Capture, Photo-to-Text, OCR, Multimodal LLM,
Multimodal OCR, Vision-Language Model (VLM), vision-language angle correction,
Deskew / Perspective Correction, Document Deskew, Computer Vision, Socratic
Tutoring, Interactive Whiteboard, Local-first, BYOK (bring your own key),
DeepSeek, OpenAI-compatible, LLM, macOS, Python, STEM learning, EdTech,
Open-source education, high-school math / physics / chemistry tutoring,
study assistant, notebook reader, real-time AI coaching, sub-500ms local
response, Fudan Affiliated High School.

**中文：** AI 家教、AI 助教、AI 伴学、AI 智能体、AI 学习助手、摄像头读题、摄像头作业辅导、拍照解题、4K 试卷识别、4K 文档拍摄、拍照转文字、OCR 文字识别、多模态大模型、多模态 OCR、视觉语言模型（VLM）、任意角度摆正、透视校正、文档摆正、计算机视觉、苏格拉底式辅导、苏格拉底式教学、互动白板、互动教学板、本地优先、离线 AI 伴学、自带模型密钥（BYOK）、DeepSeek 助教、OpenAI 兼容学习应用、大语言模型、macOS、Python、STEM 学习、开源教育、EdTech、教育辅助、高中数学辅导、物理辅导、化学辅导、作业本识别、实时 AI 辅导、自学者工具、500 毫秒本地响应、复旦附中。

---

<div align="center">
<sub>Founded by a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School), Shanghai.</sub>
</div>