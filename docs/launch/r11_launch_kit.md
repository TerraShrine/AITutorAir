# AITutorAir r11 — launch kit

r11 positioning: **always-on / standby silent AI companion tutor** with a stable
single-question crop, a board that survives every turn, a pre-think warm path, an
immersive classroom layout and a release-blocking UI self-check gate. Local-first and
offline, with a fast local reflex. Brand name: **AITutorAir (ATA)** · 中文名 **AI 巡光伴学**.
Repository: https://github.com/TerraShrine/AITutorAir · Release:
https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11 · Demo (~44 s):
[`demo_aitutorair_r11.mp4`](demo_aitutorair_r11.mp4) / [`demo_aitutorair_r11.gif`](demo_aitutorair_r11.gif)

---

## One-liners

### 中文（≤120 字）

AITutorAir r11 是一款开源、本地优先的 always-on AI 陪教：待命静默看卷、提前备好
思路，一叫即答；本版把单题裁图做稳（行块聚类 + 质量门槛，把握不准如实降级），
跨轮次不再清空白板，预思考命中时复用待命帧跳过冷抓图；课堂环路教 → 问 → 练 →
批、当场批改、33 种离线互动组件不变；自带 DeepSeek / OpenAI 兼容密钥。

### English (≤120 words)

AITutorAir r11 is an open-source, local-first, always-on AI companion tutor. It keeps a
silent standby — watching the workbook and thinking ahead — and answers the moment you
address it by wake word or hotkey. r11 makes the single-question crop stable (line-block
clustering and explicit quality gates, with a truthful fallback badge), keeps the white
board across every turn, and reuses a standby frame on the pre-think warm path. The
classroom loop (teach → ask → practise → grade) and on-the-spot grading stay as before;
33 offline widgets; a nine-size UI self-check gate blocks the release on any failure. The
local chain reacts in a measured 324.9 ms median; cloud model generation is additional.
Bring your own DeepSeek or OpenAI-compatible key. Apache-2.0.

---

## What is new in r11 (fact-check list)

- **Stable single-question crop** (`tutor/region_tracker.py`): line-block clustering;
  quality gates reject blank (ink < 0.0025), occlusion (dark ratio > 0.25 or largest dark
  block > 0.12), whole-page (b/w or b/h > 0.92), merged multi-question (b/h > 0.72) and
  near-square (0.85–1.18) blocks; states `ok / fallback_last / retry / occluded / skewed /
  blank / no_block`, 20 s TTL; badge reports the real state; preview refreshes every 0.6 s.
- **Board preserved across turns** (`tutor/board.html`, `tutor/board.py`):
  `render(payload)` modes `clear / append / replace` (default `replace`); appended blocks
  carry a divider; widgets mount on new blocks only; loading and errors never wipe the
  board; `clear` only at session end or manual clear.
- **Pre-think warm path** (`tutor/prethink_cache.py`): standby frame cache, 2–4 prepared
  ideas/hints/drafts by question number, normalised question-number match, no false hit;
  warm hit reuses the cached frame and skips the cold capture; frame source and timing
  logged per request.
- **Layout overhaul** (`tutor/ui_stageflow.py`): 284×296 dual-line card, 10 nodes, 15
  visible edges; rail 300 px; camera/pause/history one row; pin checkbox single-row; three
  cards 400 px high; footer “说「加特林」唤醒 · 「结束」收尾”; no horizontal scroll or
  clipping.
- **Release-blocking UI gate** (`tutor/ui_gate_probe.py`, `tools/r11_ui_gate.py`): real
  packaged app offscreen, nine window sizes, geometry assertions + pixel probes; GATE
  RESULT: PASS (21 groups, 0 fails); `--scan` SCAN RESULT: PASS (3).
- **Measured (offline harness, median of 3 warm / 3 cold):** ask → first hint 2.2 ms warm;
  capture wait 0 selections / 0.0 ms warm vs 1 selection / ≈362.9 ms cold (763.0 ms
  total); first token 968.0 ms warm vs 1425.0 ms cold, lead 457.0 ms (≥200 ms PASS).
  First-token absolute figures include a fixed worker-thread startup constant; real-model
  end-to-end first response still pending real-device measurement.
- **Tests:** 50 tests, 48 PASS; the 2 stale failing tests pre-date r11 and also fail on
  the HEAD r10 worktree (not a regression); 16 core suites all PASS.
- **Carried from r10:** classroom loop teach → ask → practise → grade, on-the-spot
  grading with error cause, optional AI classmate, `quiz_card` marked locally, inspectable
  learner memory (L1/L2/L3), 33 offline widgets, 324.9 ms local first response.
- **Independence:** the classroom loop and learner memory were compared against the
  public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS); AITutorAir contains no
  code from either and is not affiliated with or endorsed by them.

---

## Social posts

### 1. X (English)

> Show HN: AITutorAir r11 — an always-on, local-first AI tutor with a stable single-question crop, a board that survives every turn, and a pre-think warm path
>
> Silent standby, answers on wake word or hotkey. The crop clusters line blocks and degrades honestly when the page is occluded or skewed; the whiteboard keeps every previous answer; a pre-think hit reuses a standby frame instead of a cold capture. Classroom loop teach → ask → practise → grade, on-the-spot grading, 33 offline widgets. A nine-size UI gate blocks release on any failure. Local chain reacts in 324.9 ms median; cloud LLM is extra. BYOK DeepSeek / OpenAI-compatible, Apache-2.0.
>
> https://github.com/TerraShrine/AITutorAir
>
> #AI #EdTech #AIagent #LocalFirst #K12 #OpenSource

### 2. 微博（中文）

> 做了个开源的 AI 陪教 AITutorAir r11（ATA）：待命静默看卷、提前备思路，喊一声或按
> 热键立刻答疑。本版把单题裁图做稳——行块聚类、遮挡倾斜如实降级；白板跨轮次不再
> 清空；预思考命中时复用待命帧跳过冷抓图。课堂环路教 → 问 → 练 → 批，当场批改给
> 错因和下一步，但不直接给答案；33 种离线互动组件。密钥自备，Apache-2.0，本地链路
> 半秒内有反应，大模型回答另计。github.com/TerraShrine/AITutorAir

### 3. 小红书（中文）

**标题：** 不直接给答案的开源 AI 陪教：裁图更稳，白板不丢，待命就想好思路

**正文：**
- 平时静静盯着作业本，后台提前备好思路，喊唤醒词或按住热键才开口
- 单题裁图：行块聚成一道题，遮挡、歪斜、整页、多题合并都有门槛，把握不准就回退到上一帧，徽标如实显示
- 跨轮次白板不清空：上一题的解答、追问和互动图都还在，只有结束或手动清场才清空
- 预思考缓存：待命帧和已备思路在题号命中时复用，跳过冷抓图；暖路径首提示 2.2 ms
- 课堂环路：教 → 问 → 练 → 批；说“写完了”，它先重算关键一步，再给批改 / 错因 / 下一步，就是不给最终答案
- 33 种离线互动组件（函数、抛体、光路、滴定、诗词、时态……）
- 语音识别、历史记录、图像处理都在自己电脑上，密钥自备，不用订阅
- 本地链路实测中位 324.9 毫秒，大模型回答另算（DeepSeek 通常 1–2 秒）
- 开源 Apache-2.0：github.com/TerraShrine/AITutorAir
> Note on the pre-think numbers: they come from the deterministic offline harness (`tutor/test_r11_prethink.py`); on a busy machine the medians vary (warm hint ≈0.7–2.2 ms, first-token lead ≈280–460 ms, assertion ≥200 ms). Raw timings of the latest run are written to `docs/launch/evidence/r11_prethink_harness.json`. The 4/4 crop figure comes from four synthetic frames of one self-written layout.

### 4. Show HN / Reddit / Product Hunt 角度

- "The crop no longer grabs the whole page: it clusters line blocks, and when the region
  is occluded or skewed it falls back honestly instead of showing a false badge."
- "The whiteboard stops disappearing between turns. New answers append with a divider;
  only session end or a manual clear wipes it."
- "Before shipping, a nine-size offscreen UI gate runs geometry and pixel probes; any
  failure blocks the release."

---

## GitHub About

### Description (≤200 characters — identical to `github_about.md`)

```
Always-on local-first AI tutor: standby watch, pre-think cache, single-question crop, wake/hotkey answer; 33 offline widgets, on-the-spot grading, UI self-check gate, BYOK.
```

(Character count: 172. Homepage: `https://github.com/TerraShrine/AITutorAir`)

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

## Demo & visual assets (r11)

| Asset | File | Size |
| :--- | :--- | :--- |
| Demo GIF (960×540, ≈44 s) | [`demo_aitutorair_r11.gif`](demo_aitutorair_r11.gif) | 828 KB |
| Demo MP4 (1280×720, 10 fps, H.264, ≈44.2 s) | [`demo_aitutorair_r11.mp4`](demo_aitutorair_r11.mp4) | 7.6 MB |
| Social preview 1280×640 | [`social_preview_r11_1280x640.png`](social_preview_r11_1280x640.png) | 179 KB |
| Wide card 1600×900 | [`social_cards_r11/card_wide_1600x900.png`](social_cards_r11/card_wide_1600x900.png) | 308 KB |
| Square card 1080 | [`social_cards_r11/card_square_1080.png`](social_cards_r11/card_square_1080.png) | 242 KB |
| Vertical 中文 1242×1660 | [`social_cards_r11/card_vertical_1242x1660_zh.png`](social_cards_r11/card_vertical_1242x1660_zh.png) | 408 KB |
| Screens: teach + ask, full window | [`../screenshots/aitutorair_r11_classroom_teach_ask.png`](../screenshots/aitutorair_r11_classroom_teach_ask.png) | 183 KB |
| Screens: grading + marked quiz card | [`../screenshots/aitutorair_r11_classroom_grade_quiz.png`](../screenshots/aitutorair_r11_classroom_grade_quiz.png) | 185 KB |
| Screens: standby silent, prepared ideas | [`../screenshots/aitutorair_r11_standby_silent.png`](../screenshots/aitutorair_r11_standby_silent.png) | 181 KB |
| State flow 2× enlargement | [`../screenshots/aitutorair_r11_stateflow_big.png`](../screenshots/aitutorair_r11_stateflow_big.png) | 89 KB |
| State flow rail card, native size | [`../screenshots/aitutorair_r11_stateflow_rail.png`](../screenshots/aitutorair_r11_stateflow_rail.png) | 32 KB |

The demo walks through: standby with prepared ideas → single-question crop region →
classroom loop teach → ask → practise → grade with the board preserved between turns →
pre-think warm path reusing a standby frame → dual-line state flow with per-edge real ms.

All frames are real r11 screens driven by a **self-written synthetic worksheet**; no
real pupil's paper is used. Visuals are drawn deterministically with Pillow + OpenCV
(no generative image models): regenerate with

```bash
.venv/bin/python tools/make_r11_screens.py        # r11 screenshots (offscreen)
.venv/bin/python tools/build_launch_assets_r11.py # GIF, MP4, social preview, cards
```

Gate and evidence:

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python tools/r11_ui_gate.py --run   # 9 sizes
.venv/bin/python tools/r11_ui_gate.py --scan                            # 3 screenshots
# reports: docs/launch/evidence/r11_ui_gate_report.json,
#          docs/launch/evidence/launch_assets_r11_build.json
```

---

## Release checklist for v0.1.0-r11

- [x] Tag `v0.1.0-r11` on main
- [x] `docs/release_notes/v0.1.0-r11.md` (EN + 中文)
- [x] README.md / README.zh-CN.md: r11 badges, demo embed, screenshots, r11 hardening
- [x] `CHANGELOG.md` r11 section; `llms.txt`
- [x] Demo GIF / MP4 / social preview / social cards refreshed for r11
- [x] Press kit, press release, launch kits, FAQ, outreach and share links updated to r11
- [ ] GitHub Release page for `v0.1.0-r11` created with `demo_aitutorair_r11.gif` and `social_preview_r11_1280x640.png`
- [ ] GitHub About description / homepage / 20 topics applied (`github_about.md`)
- [ ] Social preview image uploaded in repository Settings → Manage social preview
