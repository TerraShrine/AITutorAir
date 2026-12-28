# AITutorAir r10 — launch kit

r10 positioning: **always-on / standby silent AI companion tutor** that also runs a
complete classroom loop — **teach → ask → practise → grade** — with on-the-spot
grading and an error cause, an optional AI classmate line, inspectable learner memory
and 33 offline interactive widgets. Local-first and offline, with a fast local reflex.
Brand name: **AITutorAir (ATA)** · 中文名 **AI 巡光伴学**.
Repository: https://github.com/TerraShrine/AITutorAir · Release:
https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r10 · Demo (43 s):
[`demo_aitutorair_r10.mp4`](demo_aitutorair_r10.mp4) / [`demo_aitutorair_r10.gif`](demo_aitutorair_r10.gif)

---

## One-liners

### 中文（≤120 字）

AITutorAir r10 是一款开源、本地优先的 always-on AI 陪教：待命时静默看卷、提前想好
思路，一叫即答；还会走完 教 → 问 → 练 → 批 的课堂环路，当场批改并指出错因，配一句
AI 同学【同学·小π】、可检查的学习者记忆和 33 种离线互动组件；自带 DeepSeek /
OpenAI 兼容密钥。

### English (≤120 words)

AITutorAir r10 is an open-source, local-first, always-on AI companion tutor. It keeps a
silent standby — watching the workbook and thinking ahead — and answers the moment you
address it by wake word or hotkey. r10 adds a classroom loop (teach → ask → practise →
grade): on-the-spot grading with an error cause and one next step (never the final
answer), a one-line AI classmate voicing a peer misconception, inspectable learner
memory in plain local files, and a 33rd offline widget, `quiz_card`, marked the moment
an option is tapped. The local chain reacts in a measured 324.9 ms median; cloud model
generation is additional. Bring your own DeepSeek or OpenAI-compatible key. Apache-2.0.

---

## What is new in r10 (fact-check list)

- **Classroom loop** (`tutor/classroom_loop.py`): local deterministic state machine
  teach → ask → practise → grade → review; the turn role is set by what the pupil says.
- **On-the-spot grading**: 【批改】 right / wrong / partly right / one step short ·
  【错因】 concept / method / calculation / misread / expression · 【下一步】 one next
  move; the key step is re-computed first and the final answer is never revealed.
- **`quiz_card`**: the 33rd offline widget — a multiple-choice card marked locally on
  tap (red/green, explanation, next question).
- **AI classmate** (`classroom_peer_enabled`, name `小π`): one optional line
  `【同学·小π】`, ≤40 characters, only on teach and review turns.
- **Learner memory** (`tutor/learner_memory.py`): L1 episode log (`learner_l1.jsonl`) →
  L2 mastery facts with evidence ids (`learner_l2.json`) → L3 profile
  (`learner_l3.json`); spaced review 1 / 2 / 4 / 7 / 15 / 30 days, 12 h after a slip;
  prompt block capped at 420 characters.
- **Synthetic A/B check** (10 scenarios, real DeepSeek flash API): grading verdict
  0/6 → 6/6, three-part grading 0/6 → 6/6, error cause 6/6, answer leaks 0, unrelated
  widgets on grading turns 4/6 → 0/6, median latency 2.35 s → 1.53 s, output tokens
  211 → 132, `quiz_card` valid 0/2 → 2/2.
- **Carried from r9**: always-on standby and pre-think, dual-line state machine with
  real ms per edge, early-stop ASR, eight configurable hotkeys, 4K any-angle deskew,
  1440 px / q82 vision upload (−48 % bytes, −36 % tokens, SSIM 0.984), 33 offline
  widgets, 324.9 ms local first response.
- **Independence**: the classroom loop and learner memory were compared against the
  public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS); AITutorAir contains no
  code from either and is not affiliated with or endorsed by them.

---

## Social posts

### 1. X (English)

> Show HN: AITutorAir r10 — an always-on, local-first AI tutor that watches your workbook, thinks ahead, and now runs the whole lesson: teach → ask → practise → grade
>
> Silent standby, answers on wake word or hotkey. Say "done" and the board answers with 批改 · 错因 · 下一步 — never the final answer. A one-line AI classmate voices a peer misconception; learner memory lives in plain local files. 33 offline widgets (quiz_card marks on tap). Local chain reacts in 324.9 ms median; cloud LLM is extra. BYOK DeepSeek / OpenAI-compatible, Apache-2.0.
>
> https://github.com/TerraShrine/AITutorAir
>
> #AI #EdTech #AIagent #LocalFirst #K12 #OpenSource

### 2. 微博（中文）

> 做了个开源的 AI 陪教 AITutorAir r10（ATA）：平时待命静默看卷、提前想思路，喊一声
> 或按热键立刻答疑；更走完整的课堂环路——教 → 问 → 练 → 批。说一句“写完了帮我检查”，
> 白板当场批改、给错因和下一步，但不直接给答案；还有一句 AI 同学【同学·小π】和本地
> 学习者记忆。33 种离线互动组件，数学 / 物理 / 化学 / 语文 / 英语。密钥自备，
> Apache-2.0。本地链路半秒内有反应，大模型回答另计。github.com/TerraShrine/AITutorAir

### 3. 小红书（中文）

**标题：** 不直接给答案的开源 AI 陪教：待命看卷，教问练批，当场批改

**正文：**
- 平时静静盯着作业本，后台提前备好思路，喊唤醒词或按住热键才开口
- 课堂环路：教 → 问 → 练 → 批；说“写完了”，它先重算关键一步，再给批改 / 错因 / 下一步，就是不给最终答案
- AI 同学【同学·小π】说一句似是而非的同伴误解，让孩子自己判断
- 学习者记忆：掌握度、薄弱考点、错因统计、该复习什么，全是本地纯文本
- 练一练用 quiz_card 点选项当场判分；33 种离线互动组件（函数、抛体、光路、滴定、诗词、时态……）
- 语音识别、历史记录、图像处理都在自己电脑上，密钥自备，不用订阅
- 本地链路实测中位 324.9 毫秒，大模型回答另算（DeepSeek 通常 1–2 秒）
- 开源 Apache-2.0：github.com/TerraShrine/AITutorAir

### 4. Show HN / Reddit / Product Hunt 角度

- "Ask for a hint and it refuses to finish the problem. r10 lets you say 'I have
  finished — check it', and it marks the step, names the error cause, suggests one
  next move, and stops."
- "The state machine is local and deterministic: the classroom turn is chosen by
  parsing the pupil's sentence, not by a second LLM call."
- "Everything about the learner is a plain local file you can open and read."

---

## GitHub About

### Description (≤160 characters — identical to `github_about.md`)

```
Always-on local-first AI tutor: standby watch, pre-think, wake/hotkey answer; 33 offline widgets, on-the-spot grading, AI classmate, learner memory, BYOK.
```

(Character count: 154. Homepage: `https://github.com/TerraShrine/AITutorAir`)

### Topics (20 — GitHub's ceiling)

```
ai-tutor
ai-teacher
ai-classmates
multi-agent-classroom
interactive-classroom
instant-grading
error-cause-feedback
lifelong-personalized-tutoring
learner-memory
mastery-learning
socratic-tutoring
always-on
standby
local-first
offline
companion
k12
camera-homework
openmaic
deeptutor
```

Rationale and what was traded away: see [`github_about.md`](github_about.md).
`openmaic` / `deeptutor` are search terms describing the independent comparison;
AITutorAir does not claim to be an official implementation of either project.

---

## Demo & visual assets (r10)

| Asset | File | Size |
| :--- | :--- | :--- |
| Demo GIF (43 s, 10 fps, 1280×720) | [`demo_aitutorair_r10.gif`](demo_aitutorair_r10.gif) | 694 KB |
| Demo MP4 (H.264) | [`demo_aitutorair_r10.mp4`](demo_aitutorair_r10.mp4) | 6.2 MB |
| Social preview 1280×640 | [`social_preview_1280x640.png`](social_preview_1280x640.png) | 194 KB |
| Wide card 1600×900 | [`social_cards/card_wide_1600x900.png`](social_cards/card_wide_1600x900.png) | |
| Square card 1080 | [`social_cards/card_square_1080.png`](social_cards/card_square_1080.png) | |
| Vertical 中文 1242×1660 | [`social_cards/card_vertical_1242x1660_zh.png`](social_cards/card_vertical_1242x1660_zh.png) | |
| Screens: teach + ask + AI classmate | [`../screenshots/aitutorair_r10_teach_ask_peer_20261228.png`](../screenshots/aitutorair_r10_teach_ask_peer_20261228.png) | |
| Screens: on-the-spot grading | [`../screenshots/aitutorair_r10_grade_spot_20261228.png`](../screenshots/aitutorair_r10_grade_spot_20261228.png) | |
| Screens: quiz_card before / marked | [`../screenshots/aitutorair_r10_quiz_card_before_20261228.png`](../screenshots/aitutorair_r10_quiz_card_before_20261228.png) · [`marked`](../screenshots/aitutorair_r10_quiz_card_marked_20261228.png) | |

The demo walks through: title → always-on standby and the dual-line state flow (10
vector-icon nodes, real per-edge ms with afterglow) → the classroom loop (teach → ask →
practise → grade) → teach + ask with an AI classmate line → on-the-spot grading →
`quiz_card` before and after tapping an option → 33 widgets across five subjects →
324.9 ms local reflex, 4K upload compression (−48 % bytes / −36 % tokens), hotkeys →
call to action.

All frames are real r9–r10 screens driven by a **self-written synthetic worksheet**; no
real pupil's paper is used. Visuals are drawn deterministically with Pillow + OpenCV
(no generative image models): regenerate with

```bash
.venv/bin/python tools/make_r10_screens.py        # four r10 screenshots (offscreen)
.venv/bin/python tools/build_launch_assets_r10.py # GIF, MP4, social preview, cards
```

---

## Release checklist for v0.1.0-r10

- [x] Tag `v0.1.0-r10` on main
- [x] `docs/release_notes/v0.1.0-r10.md` (EN + 中文)
- [x] README.md / README.zh-CN.md: r10 badges, demo embed, screenshots, classroom loop
- [x] `CHANGELOG.md` r10 section; `pyproject.toml` 2.7.0; `CITATION.cff` 0.1.0-r10; `llms.txt`
- [x] Demo GIF / MP4 / social preview / social cards refreshed for r10
- [x] Press kit, press release, launch kits, FAQ, outreach and share links updated to r10
- [ ] GitHub Release page for `v0.1.0-r10` created with `demo_aitutorair_r10.gif` and `social_preview_1280x640.png`
- [ ] GitHub About description / homepage / 20 topics applied (`github_about.md`)
- [ ] Social preview image uploaded in repository Settings → Manage social preview