<div align="center">

<p>
  <img src="assets/branding/aitutorair_icon_512.png" width="112" alt="AITutorAir project icon" />
</p>

# AITutorAir <sup>ATA</sup>

**AI 巡光伴学 · An always-on, standby silent AI companion tutor: it quietly watches the workbook, thinks ahead, and answers the moment you call — then teaches, asks, sets practice and grades on the spot. Local-first, offline, with a fast local reflex.**

<p>
  <a href="https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r12"><img src="https://img.shields.io/badge/version-v0.1.0--r12-7c3aed?style=flat-square" alt="Version" /></a>
  <a href="https://github.com/TerraShrine/AITutorAir/stargazers"><img src="https://img.shields.io/github/stars/TerraShrine/AITutorAir?style=flat-square&color=7c3aed" alt="GitHub stars" /></a>
  <a href="https://github.com/TerraShrine/AITutorAir/forks"><img src="https://img.shields.io/github/forks/TerraShrine/AITutorAir?style=flat-square&color=0ea5e9" alt="GitHub forks" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-Apache--2.0-475569?style=flat-square" alt="Apache-2.0" /></a>
  <a href="CHANGELOG.md"><img src="https://img.shields.io/badge/Changelog-v0.1.0--r12-0ea5e9?style=flat-square" alt="Changelog" /></a>
  <a href="https://www.python.org/"><img src="https://img.shields.io/badge/Python-3.11+-3776ab?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" /></a>
  <a href="README.zh-CN.md"><img src="https://img.shields.io/badge/中文-简体中文-d64292?style=flat-square" alt="简体中文" /></a>
  <br />
  <img src="https://img.shields.io/badge/local%20fast%20response-%3C500%20ms-10b981?style=flat-square" alt="Local fast response under 500 ms" />
  <img src="https://img.shields.io/badge/always-on-standby%20companion-7c3aed?style=flat-square" alt="Always-on standby companion" />
  <img src="https://img.shields.io/badge/interactive%20widgets-33%20offline-0ea5e9?style=flat-square" alt="33 offline interactive widgets" />
  <img src="https://img.shields.io/badge/classroom%20loop-teach%20%E2%86%92%20ask%20%E2%86%92%20practise%20%E2%86%92%20grade-7c3aed?style=flat-square" alt="Classroom loop: teach, ask, practise, grade" />
  <img src="https://img.shields.io/badge/grading-on%20the%20spot-10b981?style=flat-square" alt="On-the-spot grading with error cause" />
  <img src="https://img.shields.io/badge/subjects-5%20%C2%B7%20K12%E2%86%92University-f59e0b?style=flat-square" alt="Five subjects, K12 to university" />
  <img src="https://img.shields.io/badge/platform-macOS%20(Intel)%20%C2%B7%20Win%2FLinux%20in%20progress-0ea5e9?style=flat-square" alt="Platforms: macOS (Intel) tested; Windows and Linux in progress" />
</p>

**English** &nbsp;·&nbsp; <a href="README.zh-CN.md">简体中文</a>

</div>

---

## See it in action — the r12 demo (~44 s)

[![AITutorAir r12 demo: standby with a pre-think cache, stable single-question crop, preserved board across turns, pre-think warm path, dual-line state flow and classroom loop teach → ask → practise → grade]](docs/launch/demo_aitutorair_r12.gif)

*Standby with prepared ideas → the single-question crop region (clustered, quality-checked)
→ the classroom loop (teach → ask → practise → grade) with the board preserved between
turns → pre-think cache reusing a standby frame on a warm path → the dual-line state flow
with per-edge real ms readings. Every frame is a real r12 screen driven by a
**self-written synthetic worksheet** — no pupil data is used anywhere.*

Higher-quality MP4: [`docs/launch/demo_aitutorair_r12.mp4`](docs/launch/demo_aitutorair_r12.mp4) ·
Other sizes: [wide 1600×900](docs/launch/social_cards_r12/card_wide_1600x900.png) · [square 1080](docs/launch/social_cards_r12/card_square_1080.png) · [vertical 1242×1660 中文](docs/launch/social_cards_r12/card_vertical_1242x1660_zh.png)

---

## What is AITutorAir?

**AITutorAir** (pronounced *AI-Tutor-Air*, short **ATA** — "AI Tutor + Air"; Chinese
identity: **AI 巡光伴学**) is an open-source, local-first, always-on AI companion
tutor for the Mac. Unlike a chat window that waits for a message, AITutorAir keeps a
**silent standby** state: it listens and watches the workbook locally, quietly studies
the page and prepares ideas ahead of time, and responds the instant the pupil addresses
it by wake word or hotkey.

The companion runs two lines at once:

- **Foreground interaction line** — standby → capture speech → transcribe → reason →
  whiteboard → back to standby. Driven by voice events, the wake word or the hotkey.
- **Silent background line** — while idle, the observer watches the page, records
  questions, dwell time and drafts, and keeps a prepared idea in cache. It never answers
  unprompted and never disturbs the foreground session.

A webcam turns a worksheet into a clean, upright question: a vision-language model
returns the question region **and its rotation angle**, a local projection estimator
refines and fuses that angle, and the complete question block is cropped into the card
at the top of the right-hand rail. From there the pupil reasons through on a full-width
**interactive whiteboard**, guided by Socratic hints rather than handed a finished
solution.

The stack stays local-first: the energy gate, wake-word check, VAD, image processing
and session history remain on the machine. You bring your own DeepSeek or any
**OpenAI-compatible** model key (BYOK), and you choose which frame or passage ever
leaves the device. In standby, nothing is sent to the cloud: the idle path runs only a
local energy gate and a trailing-window SenseVoice wake check. When the wake word is
heard — and only then — voiced blocks (including any spoken preamble buffered locally
before the wake word) are uploaded to the active provider's compatible ASR endpoint
(DeepSeek `/v1/tools/asr`, OpenAI or SiliconFlow `/v1/audio/transcriptions`); providers
without a compatible ASR interface automatically use the on-device SenseVoice model.
Silence is never uploaded, even inside an active session.

> **Independence note:** AITutorAir is a fresh implementation. It takes inspiration
> from the *idea* of fast, companion-style AI tutoring seen in public
> "Skydive"-style demonstrations, but it **contains no code from any Skydive or
> Skydive-style project**. The tutoring board, widgets, vision-region pipeline and
> Socratic dialogue are all original work.

### Local fast response: under half a second (local chain only)

A chat window waits for the cloud before it can react. AITutorAir does not: its local
pipeline wakes on speech, requests a frame and updates the stage display **before** any
network call is made. On our four-core Intel i7 Mac (macOS 15.7.9) with a UGREEN FineCam
4K CM973, the measured local first-response median is **324.9 ms** — comfortably inside
half a second. The capture request is issued at speech onset, so it overlaps speech
recognition instead of waiting for it.

| Local stage (r8 retained baseline) | Median |
| :--- | ---: |
| Speech energy-gate activation (60 ms audio window + processing) | 60.2 ms |
| Frame capture request (issued at speech onset, overlaps ASR) | 264.6 ms |
| Stage-status update | 0.1 ms |
| **Local first-response total** | **324.9 ms** |
| Routing / pre-think lookup (local, r9) | 0.3 ms median (< 1 ms) |

> **Measurement boundary.** The figures above cover the **local chain only** — wake
> gate, capture request, local routing and stage display. The cloud or local LLM's
> first token is additional and depends on the provider: typically roughly **1–2 s**
> with DeepSeek, and up to about **2.5–6.4 s** observed on a low-cost flash tier. The
> room reacts instantly; the reasoning request runs separately. Full method and raw
> figures: [`docs/launch/local_500ms_benchmark.json`](docs/launch/local_500ms_benchmark.json).

### Dual-line state machine with real measured latency

The on-board stage flow renders both lines as **10 nodes** in total (well within the
10-node ceiling), each with its own local vector SVG icon — no bitmap, no pixel-generated
art:

- Foreground: **standby** · **listening** · **recognising** · **solving** · **whiteboard** · **done**
- Background: **watching silently** · **idea prepared**
- System: **paused** · **error**

Transitions are driven by real engine events (`stage`, `state`, `hotkey`,
`prethink_hit`, `study_progress`). Each edge carries a real latency in milliseconds,
computed from engine event timestamps — not simulated:

- **Latest** reading plus a **mean**; the mean uses a 5-minute window with at least
  three samples, falling back to the last five readings when the window is too thin.
- A transition lights up for about 1.5 s, then settles into a soft afterglow so the
  slowest edge remains visible at a glance.
- Readings persist locally to `stateflow_stats.json`; the window and sample count are
  shown in the tooltip.

### Early-stop ASR and configurable hotkeys

- **Early snapshot ASR:** once a pause of 350 ms is heard after at least 700 ms of
  speech, a first transcription begins; a completed intent shortens the endpoint
  hangover (1400 → 600 ms). If the pupil speaks again, the early result is dropped and
  the utterance is re-transcribed from scratch — no word is lost.
- **Measured on the four-core Intel i7 Mac (macOS 15.7.9):** ASR warm median about
  **1.2 s** (range 0.56–2.7 s); VAD endpoint wait about **1.38 s**; engine routing /
  pre-think lookup **< 1 ms** (median 0.3 ms); ASR cold start is a one-off about
  **14 s**. The early snapshot moves "speech end → ASR start" from 1.4 s to 0.35 s,
  saving about **1.0 s** per utterance in expectation.
- **Configurable hotkey:** eight keys are selectable (left/right Ctrl, Shift, Option,
  Command); the default is the left Ctrl. Hold to listen, release to sleep. Real
  key events were verified through CGEvent taps. Two listen modes are supported:
  standby wake-word mode (always listening, addressed by the wake word) and hotkey mode
  (hold to listen; on release, standby VAD/ASR and the energy gate sleep completely).

### Classroom loop: teach → ask → practise → grade (r10)

A quiet one-to-one companion still runs a full lesson loop. r10 adds a local,
deterministic classroom loop — **teach → ask → practise → grade** — that reads the
pupil's sentence and sets the role of the turn:

| Turn | Trigger (examples) | What the board delivers |
| :--- | :--- | :--- |
| Teach + ask | default, "给点提示" | one small hint, closed by a short answerable question |
| Grade on the spot | "我写完了，帮我检查一下" | 【批改】 right / wrong / partly right / one step short · 【错因】 concept / method / calculation / misread / expression · 【下一步】 one concrete next move — the key step is re-computed first, and the final answer is never revealed |
| Practise | "再练一题" | one same-topic variant inside a `quiz_card` widget, marked locally on tap (green/red, explanation, next, summary) |
| Review | "我懂了 / 做对了" | the pupil states the key idea in their own words, then answers one transfer question |

- **AI classmate.** In teach and review turns the board may add a single optional
  line `【同学·小π】…` (≤40 characters): a plausible misconception voiced by a peer,
  which the pupil is invited to judge. It is optional and never shown on grading or
  practise turns.
- **Inspectable learner memory.** L1 episode log (`learner_l1.jsonl`) → L2 per-topic
  mastery facts with evidence ids (`learner_l2.json`) → L3 profile
  (`learner_l3.json`: mastery per subject, weak topics, error-type counts, due
  reviews). A simplified review table schedules the next check (1 / 2 / 4 / 7 / 15 /
  30 days on a correct streak; 12 hours after a slip); a profile block of at most 420
  characters is injected into the prompt. Everything is plain local files — no vector
  database, no account, no cloud.
- **Provenance.** The classroom-loop and learner-memory ideas are inspired by the
  public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS). AITutorAir is an
  independent implementation, contains no upstream code, and is not affiliated with
  or endorsed by either project.

### What r12 fixes (patch on r11)

Five problems found by the user when testing the packaged app were traced to root causes and fixed; the checklist was extended (A12–A16, B7, F13) and the UI gate now blocks on every one of them.

- **No more false PASS from a blank board.** Each offscreen gate run now uses an isolated `HOME` / `XDG_*` and its own Chromium `--user-data-dir` (so it renders correctly even while the real `AITutorAir.app` is running). A missing `gate.web` probe is an immediate **FAIL** — the old `if web:` skip is gone. Demo injection waits for `board.html loadFinished`, and screenshots are taken after a delayed repaint so the PNG always matches the probed DOM. Transient renderer failures may be retried in a fresh isolated directory, but assertions are never weakened.
- **One-screen layout on short windows.** `fitOneScreen()` now steps through graded densities (`normal → compact → tight → two-column → ultra → micro`, with a canvas height cap), and `appendAnswerBlock()` / `pick_quiz` re-fit and scroll to the top when everything fits (only long accumulated sessions scroll to the newest block). The 1440×900, 1512×982, 1000×902 and 1000×820 screenshots show the whole teach → ask → classmate → widget / grade → cause → next-step flow plus the interactive widget in one screen.
- **Viewport-level assertions.** The probe measures each rendered marker capsule (`教 / 问 / 同学·小π / 批改 / 错因 / 下一步`) and each widget rectangle against the real screenshot viewport (`marks[].visible`, `widgets[].inView`, `oneScreen.fits`), rather than merely checking DOM existence.
- **State-flow error label.** The bottom `错误` node now keeps its full label (room calculation no longer reserves the background column) and shows `异常提示` when not in an error state, or the real error summary when it is; `暂停` continues to show `已挂起`.
- **Right-hand question region.** The crop is drawn as a centred white paper card with a subtle shadow/border, scaled up proportionally (`KeepAspectRatio`) to the panel width and topped by a `第 N 题 · 题干区域` tag; `region_has_pixmap` is asserted. The top-bar `模型 / 语言…` entry is confirmed on-screen, clickable and with the full tooltip.

The three earlier r11 fixes and the release-blocking gate remain in force:

- **Stable single-question crop (right-hand region).** New `tutor/region_tracker.py`
  clusters line blocks into a single question and rejects poor regions with explicit
  quality gates: a blank page (ink ratio < 0.0025), occlusion (dark ratio > 0.25 or
  largest dark block > 0.12), a whole-page block (b/w or b/h > 0.92), a merged
  multi-question block (b/h > 0.72), and a near-square block (aspect 0.85–1.18). Region
  states are `ok / fallback_last / retry / occluded / skewed / blank / no_block`, held
  for a 20 s TTL, and the rail badge reports the real state — it no longer claims a
  complete block was located when it was not. The board frame loop refreshes the preview
  every 0.6 s; a successful observe records the focused question id. Offline test
  `tutor/test_r12_crop.py`: 4/4 single-question crops (100 %), zero whole-page
  misjudgments; occlusion or skew falls back to the last good crop with a truthful
  badge; blank or all-dark frames degrade; a failure retries and recovers; focus follows
  the question-number change.
- **Board preserved across turns.** Previously every render replaced the whole DOM, and
  loading or error states wiped the existing board. `board.html` now exposes
  `render(payload)` with modes `clear / append / replace` (default `replace`, backwards
  compatible); `appendAnswerBlock()` appends a new block with a divider, and widgets
  mount only onto new blocks. Loading adds a lightweight trailing placeholder; errors
  and empty text leave the old board intact; `clear` fires only at session end or a
  manual clear. In `board.py`, question turns, ordinary done answers and errors append;
  session synthesis still replaces; `_clear_board` pushes `clear`. Offline test
  `tutor/test_r12_session.py`: 11/11 PASS — previous answers survive, placeholders do
  not take over, two answer blocks accumulate, qblocks = 0 after clear, and earlier
  stems and follow-ups stay in context.
- **Silent capture and pre-think warm path.** New `tutor/prethink_cache.py`
  (`PrethinkCache`) keeps standby frames (`record_frame` / `latest_frame`) and
  pre-generates 2–4 ideas, hints and drafts keyed by question number; `match`
  normalises the number and recognises a number without a false hit, with
  `mark_hit / miss / stats`. The frame loop records frames, prepares after a successful
  observe, and `ask_async` matches first: a hit emits a `prethink_cache` event, and a
  worker that hits with a cached frame reuses it and skips the cold capture. Requests
  record `t_ask / t_frame / t_first` (`time.monotonic`) and `frame_source`
  (`standby_cache` / `fresh_select`); result logs carry `frame_source` and
  `timing{frame_s, first_s}`. Deterministic offline harness (`tutor/test_r12_prethink.py`,
  fake solver 120 ms, cold capture 350 ms, three warm/cold runs, median): ask → first
  hint 2.2 ms on the warm path; capture wait 0 selections / 0.0 ms warm versus 1 selection
  / ≈362.9 ms cold (total 763.0 ms); first token 968.0 ms warm versus 1425.0 ms cold — a
  457.0 ms lead (≥200 ms assertion PASS). The first-token absolute figures include a
  fixed worker-thread startup constant; real-model and audio end-to-end first response
  still awaits real-device measurement.
- **Layout overhaul, immersive classroom.** `tutor/ui_stageflow.py` is rewritten as a
  284×296 dual-line card (CARD_W = 284, CARD_H = 296): 10 nodes (6 foreground, 2
  background, 2 global) over 15 visible edges — foreground elapsed capsules e1–e5,
  cross-line parallel-silent e7a/e7b, background elapsed e8, pre-think merge corridor e9,
  standby→solving dashed loop e6, e10, and the bottom dotted “any state → pause / error”
  summarising e12–e15. Edge labels show measured ms; with no data they read “预思考汇入”.
  The rail is 300 px wide; camera, pause and history share one row; the pin checkbox is
  single-row; the three cards are 400 px high; the footer reads “说「加特林」唤醒 · 「结束」收尾”.
  No horizontal scroll or clipping remains.
- **Release-blocking self-check gate.** `tutor/ui_gate_probe.py` collects control
  rects/checks, `rail_scroll_max`, `text_fit`, flow geometry and web probes (widget
  rects, ancestor clipping, out-of-bounds controls, text boxes, answer length, scroll).
  `tools/r11_ui_gate.py --run` drives the real packaged app offscreen
  (`QT_QPA_PLATFORM=offscreen`) across nine window sizes — 1000×820, 1000×902,
  1000×920, 1000×1000, 1000×1068, 1440×900, 1512×982, 1600×1000, 2400×1080 — four key
  sizes running the full classroom / grade / standby / solving scenarios, the rest
  classroom only, with geometry assertions plus pixel probes (state-machine right-column
  ink, bottom pause/error ink, 2 px dark column at the right edge). Any failure blocks
  the release. Final result: GATE RESULT: PASS (27 groups, 0 fails); report
  `docs/launch/evidence/r12_ui_gate_report.json`. `--scan` re-checks the three external
  full-window screenshots: SCAN RESULT: PASS (3).
- **Mandatory release self-check.** Every release from r12 onwards ships a self-check
  report written against the authoritative checklist
  [`docs/qa/RELEASE_SELF_CHECK.md`](docs/qa/RELEASE_SELF_CHECK.md) (real-app multi-size GUI
  checks, single-question crop, session continuity, standby pre-think, classroom loop,
  external-asset consistency, release & compliance). Run
  `tools/release_self_check.py --tag <tag>` before tagging: it verifies version
  consistency, the archived report and audit, the UI gate report, a screenshot rescan,
  launch-asset metadata and public-doc hygiene, and refuses to pass on any failure. The
  r12 report is [`docs/qa/reports/v0.1.0-r12.md`](docs/qa/reports/v0.1.0-r12.md).
> Note on the pre-think numbers: they come from the deterministic offline harness (`tutor/test_r12_prethink.py`); on a busy machine the medians vary (warm hint ≈0.7–2.2 ms, first-token lead ≈280–460 ms, assertion ≥200 ms). Raw timings of the latest run are written to `docs/launch/evidence/r12_prethink_harness.json`. The 4/4 crop figure comes from four synthetic frames of one self-written layout.

### How to reproduce the r12 checks

```bash
.venv/bin/pytest tutor/test_r12_crop.py tutor/test_r12_session.py tutor/test_r12_prethink.py -q
QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu \
  .venv/bin/python tools/r11_ui_gate.py --run      # UI gate, 9 window sizes
.venv/bin/python tools/r11_ui_gate.py --scan \
  docs/screenshots/aitutorair_r12_classroom_teach_ask.png \
  docs/screenshots/aitutorair_r12_classroom_grade_quiz.png \
  docs/screenshots/aitutorair_r12_standby_silent.png   # rescan the three full-window screenshots
```

Tests: `tutor/test_*.py` totals 50, 48 PASS. The two failing tests (`test_dialog_scroll.py`,
`test_motion_gate.py`) pre-date r12 and were already failing on the HEAD r10 worktree:
one asserts an elastic font ≥ 16.4 px, which conflicts with the r9 one-screen
compact/tight typography; the other uses a stale `Dummy study_tracker` attribute. They
are not r12 regressions. The 16 core suites — including `test_r12_crop`,
`test_r12_session`, `test_r12_prethink`, `test_round3_ui`, `test_classroom_r10`,
`test_quiz_card_r10`, `test_stageflow_visual`, `test_stateflow_dual`,
`test_one_screen_layout` — all PASS.

### Background silent observation and pre-think

While idle, the observer silently watches the desktop and workbook, detects question
blocks and records question numbers, dwell time, draft changes, status and progress.
A prepared idea — matched by question number, pronoun or recent focus, with a TTL and
expiry clearing — is injected as reference on the next question. If the cache hits,
the status bar shows that a prepared idea for the current question is being checked
against the latest page; the newest image is still always verified before answering.
If the cache misses, the original flow runs unchanged. The background task never
slows the foreground response, and pause or close stops the observer cleanly.

### 33 offline interactive widgets across five subjects

r9 added **23** new offline interactive widgets alongside the previous nine (32 kinds);
r10 adds a 33rd, **quiz_card** — a multiple-choice practice card that marks answers
locally the moment an option is tapped. Each is a genuine interactive Canvas 2D / DOM
component, zero CDN, fully offline, with an offline test and a proof screenshot.

When an answer runs long, the board steps down through **compact → tight** typography
and, on wide screens, a **two-column** body with the question block spanning both
columns, so the core reasoning and the widget are meant to be read in a single screen;
limited vertical scrolling remains only when the tightest level cannot fit. A
background pre-thought hit also injects that subject's prepared interaction plan
(preferred widget, alternatives and parameter hints), so "I don't follow this part"
can be answered with an interactive widget straight away.

| Subject | New in r9 | Widgets |
| :--- | :--- | :--- |
| Mathematics (8) | unit circle, sequence board, distribution histogram, scatter regression, vector board, complex plane, feasible region, Venn diagram | unit circle, sequence board, histogram, scatter & regression, vectors, complex plane, feasible region, Venn diagram, graph, 3D geometry |
| Physics & Chemistry (9) | mechanics slope, projectile, optics ray, wave, collision, atom structure, equilibrium, electrochemistry, titration curve | slope/mechanics, projectile motion, ray optics, waves, collision, atomic structure, chemical equilibrium, electrochemistry, titration, circuit, chemistry lab, periodic table |
| Chinese & English (6) | poetry timeline, classical word, literary tags, tense switch, word root, role-play dialogue | poetry timeline, classical Chinese word, literary tags, English tense switch, word-root breakdown, role-play dialogue |

The interaction-knowledge ledger is held locally under
[`knowledge/interaction_skills/`](knowledge/interaction_skills/):

| Subject | Entries | Newly learned |
| :--- | ---: | ---: |
| Mathematics | 112 | 106 |
| Physics | 57 | 55 |
| Chemistry | 56 | 54 |
| Chinese | 36 | 34 |
| English | 36 | 35 |
| **Total** | **297** | **284** |

### Lighter vision upload

The model vision input is capped at **1440 px** on the long side, JPEG quality **82**
(previous baseline: 1800 px / q88). Against that baseline the measured result is:
bytes **−48 %**, vision tokens **−36 %** (3442 → 2192), SSIM **0.984**, ink recall
**0.995**. The local display crop keeps the full-resolution frame. Both the side and
the quality can be rolled back to 1800 / 88 in the config if preferred.

### Screenshots

<div align="center">

> All screenshots and demo assets use **self-written synthetic demo papers** or
> textbook-style examples; no real pupil's worksheet is shipped in this repository.

*Teach + ask on the full-window board: live feed, camera, complete state machine, the
single-question crop region and an interactive unit-circle widget (self-written synthetic
worksheet):*

![Teach + ask full window](docs/screenshots/aitutorair_r12_classroom_teach_ask.png)

*On-the-spot grading — 批改 · 错因 · 下一步, with the `quiz_card` marked red/green and the
single-question crop (synthetic):*

![Grading with marked quiz card](docs/screenshots/aitutorair_r12_classroom_grade_quiz.png)

*Standby: standby highlight, silent preparation, three prepared ideas, the previous board
preserved:*

![Standby silent with prepared ideas](docs/screenshots/aitutorair_r12_standby_silent.png)

*Dual-line state flow (standby / listening / recognising / solving / whiteboard / done,
watching, idea prepared, paused, error), 2× enlargement with measured ms on each edge:*

![Dual-line state flow, enlarged](docs/screenshots/aitutorair_r12_stateflow_big.png)

*State-flow card at its native 282×296 rail size:*

![State flow rail card](docs/screenshots/aitutorair_r12_stateflow_rail.png)

*Mathematics — unit circle linked to sine and cosine curves:*

![Unit circle widget](docs/screenshots/aitutorair_r9_widget_unit_circle_20261228.png)

*Physics — projectile motion:*

![Projectile widget](docs/screenshots/aitutorair_r9_widget_projectile_20261228.png)

*Chemistry — titration curve:*

![Titration curve widget](docs/screenshots/aitutorair_r9_widget_titration_curve_20261228.png)

*Chinese — poetry timeline:*

![Poetry timeline widget](docs/screenshots/aitutorair_r9_widget_poetry_timeline_20261228.png)

*English — role-play dialogue:*

![Role-play dialogue widget](docs/screenshots/aitutorair_r9_widget_roleplay_dialog_20261228.png)

*Answered question on the board:*

![Answered question on the board](docs/screenshots/aitutorair_r5_answered_20261227.png)

*Wide screen (2400×1080): the answer board fills the full width; the right card shows
the complete deskewed question region (self-written synthetic paper):*

![r7 wide layout](docs/screenshots/aitutorair_r7_wide_2400x1080_20261227.png)

*Recognised worksheet region crop (example):*

![Recognised region crop](docs/screenshots/demo_region_synthetic_20261227.png)

</div>

### About the author

AITutorAir is an independent open-source project founded by a mathematics enthusiast
at **Fudan University High School (Fudan Affiliated High School)** in Shanghai —
复旦大学附属中学（复旦附中）. What began as a personal revision tool has grown into a
local-first tutoring workspace: a place to think a problem through properly, rather
than have it solved for you. The project is published openly so that other pupils,
parents and teachers can run it on their own machines, with their own model key.

---

## Why AITutorAir?

- **An always-on, standby companion.** It waits silently, observes the page and prepares
  ahead; the pupil is answered the moment they call.
- **A local fast reflex under 500 ms.** The wake gate, capture request and stage
  display react locally in a measured 324.9 ms median; cloud reasoning sits on top and
  never blocks the room.
- **Real latency you can see.** The state machine shows genuine engine-timed ms on
  every edge, with latest reading and mean, instead of a decorative animation.
- **Guidance, not a crib.** It asks leading questions, offers staged hints and suggests
  alternative methods, keeping the reasoning with the pupil.
- **Local-first and offline.** Application data, session memory and on-device ASR stay
  on your machine; the cloud model sees only the frame or text you choose to send.
- **Affordable and transparent.** Bring your own low-cost OpenAI-compatible LLM key
  (DeepSeek's cheap flash/chat tier is a sensible default). No subscription, no
  per-seat pricing, no locked-in account.
- **Five subjects, K12 to university.** Widgets and coaching span primary, junior and
  senior secondary school through early university mathematics, physics, chemistry,
  Chinese and English.

### Who it is for

- **Parents** seeking an affordable, patient revision companion for their children.
- **Secondary-school pupils** who would rather have a nudge than a finished answer.
- **University students and independent learners** exploring a local-first AI tutor
  architecture.

---

## How it works

1. **Watch.** A local camera bridge captures the notebook or worksheet; a motion gate
   decides when a frame is worth reading, and the stage display updates locally within
   half a second. In standby the observer also keeps a silent watch over the page.
2. **Read and straighten.** The vision model identifies the question region and returns
   its rotation angle alongside the text prompt. A local projection estimator refines
   that angle, fuses the estimates and crops the complete, upright question into the
   card at the top of the right-hand rail.
3. **Coach.** A Socratic module decides whether to hint, suggest a next step or offer
   another method — without giving away the answer first. A prepared background idea,
   when available, is checked against the latest page before being used.
4. **Draw.** The interactive board renders formulas (KaTeX), interactive widgets and
   step-by-step notes in a single scrolling conversation.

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
#   open .env.local and set DEEPSEEK_API_KEY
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
- Keep the secret in `.env.local` (gitignored) or enter it in the app settings UI —
  **never** paste it into a committed file, the README or a screenshot.
- See [`.env.example`](.env.example) and [`config.example.toml`](config.example.toml)
  for every variable.

### Configuration files

| File | Purpose |
| :--- | :--- |
| `.env.local` | Your real API key / endpoint (gitignored; copied from `.env.example`) |
| `config.toml` | Local runtime tuning (gitignored; copied from `config.example.toml`) |
| `tutor/board_config.json` | Board/tutor tuning (gitignored; template: `tutor/board_config.example.json`) |
| `tutor/config.json` | Tutor defaults (gitignored; template: `tutor/config.example.json`) |

### Rollback switches

- Vision upload: set `vision_model_max_side` back to `1800` and
  `vision_model_jpeg_quality` back to `88` to restore the previous baseline.
- Early-stop ASR: set `asr_early_stop_enabled = false` to return to the previous
  endpointing behaviour.

---

## Features

- 📷 **4K camera-based notebook reading** with region crop, motion gating and
  any-angle deskew
- 🤫 **Always-on standby companion** — silent background watch and pre-think, answered
  on wake word or hotkey
- ⚡ **Local fast response under 500 ms** — wake gate, capture request and stage
  display react before the cloud is consulted
- 🧭 **Dual-line state machine** — 10 vector-icon nodes, real engine-event driven,
  per-edge latest and mean ms with afterglow
- ⌨️ **Configurable hotkey** — eight selectable keys, hold to listen, release to
  sleep; verified with real CGEvent events
- 💬 **Socratic coaching** — hints, next steps and alternative methods; answers
  withheld until asked
- 🪄 **Classroom loop** — teach → ask → practise → grade, set per turn by what the
  pupil says
- ✅ **On-the-spot grading** — right / wrong / partly right, one error cause
  (concept, method, calculation, misread, expression) and one next step; the final
  answer stays hidden
- 🧑‍🤝‍🧑 **AI classmate** — an optional one-line peer misconception to judge
- 📈 **Inspectable learner memory** — L1/L2/L3 local files, mastery and a simplified
  spaced-review table
- 📓 **Single scrolling board** with history, resume and an answer/proof view
- 🎯 **Stable single-question crop** — line-block clustering, quality gates for blank /
  occluded / whole-page / merged / near-square regions, a truthful fallback badge, 20 s TTL
- 📌 **Board preserved across turns** — answer blocks append with a divider; loading and
  errors never wipe the previous board; clear fires only at session end or manually
- 🧠 **Pre-think warm cache** — standby frames and prepared ideas reused on a warm path;
  frame source and per-request timing are logged
- 🚦 **Release-blocking UI gate** — nine offscreen window sizes, geometry and pixel
  probes; any failure blocks the release
- 🧮 **Mathematical typesetting** (KaTeX) for formulas and equations
- 🧪 **33 offline interactive widgets** across mathematics, physics, chemistry,
  Chinese and English (pure Canvas 2D / DOM, zero CDN)
- 🎤 **On-device wake and end-word ASR** (SenseVoiceSmall + Silero VAD) with early
  snapshot transcription
- 🧠 **Lightweight local knowledge lookup** (build your own offline KB; see below)
- 🔁 **Session memory** kept locally; nothing leaves the machine unless you send it

### Subjects and widgets

| Subject | Covered | Widgets |
| :--- | :--- | :--- |
| Mathematics | Functions, geometry, trigonometry, sequences, vectors, complex numbers, probability and statistics, proofs | Graph, 3D geometry, unit circle, sequences, histograms, scatter & regression, vectors, complex plane, feasible region, Venn diagram |
| Physics | Mechanics, projectile motion, optics, waves, collision, circuits | Circuit board, mechanics slope, projectile, ray optics, wave, collision |
| Chemistry | Elements, atomic structure, equilibrium, electrochemistry, titration, reactions, laboratory reasoning | Periodic table, chemistry lab, atom structure, equilibrium, electrochemistry, titration curve |
| Chinese | Poetry, classical Chinese, literary tags, revision method | Poetry timeline, classical word, literary tags |
| English | Tense, word roots, role-play dialogue, revision method | Tense switch, word root, role-play dialogue |
| General | Revision technique, error analysis, exam confidence | Socratic prompts |

---

## Local knowledge base (not redistributed)

The tutor can inject locally built textbook or handout notes as context. The
public repository **does not include** any third-party textbook excerpts: build the
knowledge base yourself from materials you are licensed to use. See
[`knowledge/README.md`](knowledge/README.md) for the layout and build flow.

---

## Roadmap

- [x] Camera reading + vision question capture + Socratic hint flow
- [x] 4K capture, model-returned rotation angle and local any-angle deskew
- [x] Offline interactive widgets (circuit, chemistry, 3D geometry, periodic table)
- [x] Local wake-word ASR and session history
- [x] Always-on standby observation, background pre-think and dual-line state machine
- [x] Early-stop ASR and configurable hotkeys; offline widgets across five subjects
- [x] Classroom loop (teach → ask → practise → grade), on-the-spot grading with error
      cause, an optional AI classmate line, `quiz_card` (33 widgets) and inspectable
      learner memory (L1/L2/L3)
- [x] r12: stable single-question crop, board preserved across turns, pre-think warm
      cache, 284×296 dual-line stage card, nine-size release-blocking UI gate
- [ ] Cross-platform Windows / Linux native builds
- [ ] More subjects and richer formula/figure editing
- [ ] Pluggable model provider adapters and a local-LLM first-class path
- [ ] Richer curriculum-aligned practice banks

## Development

```bash
.venv/bin/pytest tutor/ -q    # offline tutor tests, no external LLM call
.venv/bin/python tools/bench_local_500ms.py   # reproduce the local latency figures
QT_QPA_PLATFORM=offscreen .venv/bin/python tools/r11_ui_gate.py --run   # UI gate, 9 sizes
.venv/bin/python tools/release_self_check.py --tag v0.1.0-r12   # release self-check (docs/qa/RELEASE_SELF_CHECK.md)
```

- Read [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) before modifying bundled
  third-party assets.
- Release notes and version history: see [CHANGELOG.md](CHANGELOG.md) and
  [Releases](https://github.com/TerraShrine/AITutorAir/releases).
- Release process and the mandatory release self-check: see [CONTRIBUTING.md](CONTRIBUTING.md)
  and the [release self-check checklist](docs/qa/RELEASE_SELF_CHECK.md).

---

## License & acknowledgements

- **AITutorAir** original code is released under the **Apache-2.0** licence (see [LICENSE](LICENSE)).
- **Bundled LiveBook interactive textbooks** under [`tutor/livebook/`](tutor/livebook/) (33 textbooks, 240 interactive 3D/2D lab pages, kit components and upstream source snapshot) are licensed under **CC BY-NC-SA 4.0** — attribution required, **non-commercial use only**, share-alike for modifications. See [`tutor/livebook/NOTICE.md`](tutor/livebook/NOTICE.md). The rest of AITutorAir remains Apache-2.0, but any package containing `tutor/livebook/` is **not for commercial distribution** and must keep the CC BY-NC-SA 4.0 notice.
- Third-party components and their licences are listed in
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Notable: KaTeX (MIT),
  three.js (MIT), MuJoCo (Apache-2.0), Noto Sans (OFL 1.1), NumPy/httpx/
  Starlette/uvicorn/websockets (BSD-3), OpenCV (Apache-2.0), PySide6 (LGPL-3.0).
- On-device speech models (SenseVoiceSmall, Silero VAD) are downloaded locally
  under their own model licences and are **not** bundled here.
- **You may reuse, modify and redistribute AITutorAir's original code**, including commercially,
  under the terms of the Apache License 2.0: retain the [LICENSE](LICENSE) and
  [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) notices, mark your changes
  and preserve the patent grant. This does **not** grant commercial rights to the
  bundled LiveBook directory (`tutor/livebook/`, CC BY-NC-SA 4.0); remove that
  directory or obtain permission from its author for commercial use.

### Inspiration and references

AITutorAir is an original implementation. Except for the bundled LiveBook runtime
under `tutor/livebook/` (see the licence note above), the projects below informed the
design of its fast companion-style interaction, its audio pipeline, or the interaction
patterns of its widgets; no code is copied from them.

**Skydive-family companions (ideas, or ideas and parameters only):**

- [Freefall](https://github.com/walidboulanouar/freefall) — MIT; early-stop ASR,
  partial intent recognition, energy gate and local change-gating ideas.
- [StarDive](https://github.com/starixs/StarDive) — PolyForm Noncommercial 1.0.0;
  background/foreground dual-mode companion idea only.
- [open-skydive family](https://github.com/Anil-matcha/open-skydive) — MIT; local STT,
  VAD parameters and early intent-trigger ideas.
- [OpenSky](https://github.com/saadkamal/opensky) — MIT; always-on listening agent
  pattern.
- [DeskDive](https://github.com/lymvista/DeskDive) — Apache-2.0 (MIT OR Apache-2.0);
  local daemon gating and local-first cancellation ideas.
- [OpenDive](https://github.com/sahilmahendrakar/opendive) — MIT; streaming
  on-speech interaction ideas.
- DeepDive-class helpers (e.g. [Ray-zuo/DeepDive](https://github.com/Ray-zuo/DeepDive),
  MIT); transcription-and-parallel-capture idea only.

**Widget interaction references:**

- [bn-lab-simulations](https://github.com/4mser/bn-lab-simulations) — MIT
- [sciencelab3d](https://github.com/rudra496/sciencelab3d) — MIT
- [jsxgraph](https://github.com/jsxgraph/jsxgraph) — MIT / LGPL-3.0 dual licence
- [Future-Style-Periodic-Table](https://github.com/SeanWong17/Future-Style-Periodic-Table) — MIT
- [chinese-poetry](https://github.com/chinese-poetry/chinese-poetry) — MIT
- livebook (活页课本) — CC BY-NC-SA 4.0; the runtime, 240 interactive lab pages, kit
  components and source snapshot are bundled under `tutor/livebook/` with attribution
  and non-commercial / share-alike terms (see `tutor/livebook/NOTICE.md`).

## Frequently asked questions

**Is there an open-source AI tutor for macOS that reads printed worksheets with a camera?**
Yes. AITutorAir uses a webcam to capture a worksheet, asks a vision-language model for
the question region and rotation angle, straightens and crops the complete question
locally, and coaches the pupil with Socratic hints on an interactive whiteboard. It is
Apache-2.0 open source.

**What does "local fast response under 500 ms" mean?**
It is the local path before any cloud call: speech energy-gate activation (60 ms audio
window plus processing, 60.2 ms), the capture request issued at speech onset
(264.6 ms), and the stage-status update (0.1 ms) — a 324.9 ms median on a four-core
Intel i7 Mac. Routing and pre-think lookup add under 1 ms locally.

**Does the model finish answering in 500 ms?**
No. The cloud model's first token is additional: typically about 1–2 s with DeepSeek,
and up to roughly 2.5–6.4 s observed with a low-cost flash tier. AITutorAir makes the
room react immediately while the reasoning request runs separately.

**Does the standby mode send anything to the cloud?**
No. In standby the idle path runs only a local energy gate, VAD and wake-word check;
no frame or text leaves the machine until the pupil addresses it.

**Can it handle tilted, sideways or upside-down worksheets?**
Yes. The model returns a continuous angle (`【角度】θ`); local projection refinement
fuses it for small tilts, and for large turns the page is rotated by the model angle
first and residual tilt is estimated locally, covering 0–360°. A sideways-lying page
remains a known weak spot (see the r9 release notes).

**Does the board clear between questions?**
No. Since r12, answer blocks append with a divider; previous answers, follow-ups and
interactive widgets stay on the board until the session ends or the pupil clears it
manually. Loading placeholders and error messages never wipe the existing board.

**What if the question region looks uncertain?**
The region tracker clusters line blocks into a single question and rejects blank,
occluded, whole-page, merged or near-square regions; it then falls back to the last good
crop, retries, or degrades to an honest blank state, and the badge shows that real state
instead of claiming a complete block was found.

**Which models, platforms and data stay local?**
Use DeepSeek or any OpenAI-compatible `/v1/chat/completions` endpoint with your own
key. macOS (Intel) is tested; Windows/Linux packaging is on the roadmap. Wake-word
speech recognition, session history and image processing run on the machine; only the
frame or text you send reaches your model provider.

More questions: [`docs/launch/faq.md`](docs/launch/faq.md) · [中文 FAQ](docs/launch/faq.zh-CN.md).

---

## Press kit & sharing

Writing about AITutorAir, teaching with it, or sharing it with a parent group? Start here:

- [Press kit](docs/launch/press_kit.md) — quick facts, soundbites, assets and story angles
- [Press release (EN + ZH)](docs/launch/press_release.md)
- [One-click share links](docs/launch/share_links.md) — pre-filled posts for X, LinkedIn, Hacker News, Reddit, Telegram, 微博 and email
- [Outreach playbook](docs/launch/outreach_playbook.md) — teacher emails, blogger pitch and awesome-list PR drafts
- [r12 launch kit](docs/launch/r12_launch_kit.md) — r12 one-liners, social posts, demo assets and GitHub topics
- [r10 launch kit](docs/launch/r10_launch_kit.md) — r10 one-liners, social posts and GitHub topics (history)
- [r9 launch kit](docs/launch/r9_launch_kit.md) — r9 one-liners, social posts and GitHub topics
- [r12 release notes](docs/release_notes/v0.1.0-r12.md) — stable crop, board preservation, pre-think warm path, layout overhaul, UI gate
- [r12 release self-check report](docs/qa/reports/v0.1.0-r12.md) · [checklist](docs/qa/RELEASE_SELF_CHECK.md)
- [r10 release notes](docs/release_notes/v0.1.0-r10.md) — classroom loop, on-the-spot grading, AI classmate, learner memory, `quiz_card`
- Social cards: [wide 1600×900](docs/launch/social_cards_r12/card_wide_1600x900.png) · [square 1080](docs/launch/social_cards_r12/card_square_1080.png) · [vertical 1242×1660 中文](docs/launch/social_cards_r12/card_vertical_1242x1660_zh.png)
- Technical write-ups: [local first response under 500 ms](docs/launch/blog_01_local_first_tutor_under_500ms.md) · [any-angle deskew](docs/launch/blog_02_4k_any_angle_deskew.md) · [中文版 1](docs/launch/blog_01_local_first_tutor_under_500ms.zh-CN.md) · [中文版 2](docs/launch/blog_02_4k_any_angle_deskew.zh-CN.md)

Citation metadata is in [`CITATION.cff`](CITATION.cff); machine-readable project notes are in [`llms.txt`](llms.txt).

---

## SEO keyword cluster

**English:** AI Tutor, AI Tutoring, AI Agent, AI Study Companion, seamless always-on
companion, standby proactive tutor, real-time local-fast-response, local-first,
offline AI tutor, camera homework helper, 4K document capture, photo-to-text, OCR,
multimodal LLM, multimodal OCR, vision-language model, deskew / perspective
correction, computer vision, Socratic tutoring, interactive whiteboard, BYOK
(bring your own key), DeepSeek, OpenAI-compatible, LLM, macOS, Python, K12
education, primary school, secondary school, university, STEM learning, EdTech,
open-source education, study assistant, notebook reader, real-time AI coaching,
sub-500ms local response, Skydive, StarDive, DeepDive, Freefall, OpenSkydive,
DeskDive, OpenDive, Fudan Affiliated High School, classroom loop, teach-ask-practise-grade,
on-the-spot grading, instant grading, error-cause feedback, quiz card, AI classmate,
AI teacher + AI classmates, multi-agent classroom, interactive classroom, learner memory,
mastery tracking, spaced review, lifelong personalized tutoring, single-question crop,
question-region fallback, pre-think cache, standby frame reuse, UI self-check gate,
OpenMAIC, DeepTutor, THU-MAIC, HKUDS, 多智能体课堂, 互动课堂, 当场批改, AI 家教, AI 老师 + AI 同学,
教问练批, 学习者记忆, 终身个性化辅导.

**Benchmark keywords (independent project, not affiliated):** OpenMAIC (THU-MAIC),
DeepTutor (HKUDS) — listed to describe the open-source tutoring projects the r10
classroom loop and learner memory were compared against; AITutorAir shares no code
with them and is not endorsed by them.

**中文：** AI 家教、AI 助教、AI 伴学、AI 智能体、AI 学习助手、无缝陪教、
时时刻刻陪教、standby 静默陪教、proactive 主动陪学、实时本地高速响应、
本地优先、离线 AI 伴学、摄像头读题、摄像头作业辅导、拍照解题、4K 试卷识别、
拍照转文字、OCR 文字识别、多模态大模型、多模态 OCR、视觉语言模型（VLM）、
任意角度摆正、透视校正、苏格拉底式辅导、互动白板、自带模型密钥（BYOK）、
DeepSeek 助教、OpenAI 兼容学习应用、大语言模型、macOS、Python、K12 教育、
小学、初中、高中、大学、STEM 学习、开源教育、EdTech、教育辅助、
中学数学辅导、物理辅导、化学辅导、语文辅导、英语辅导、作业本识别、
实时 AI 辅导、500 毫秒本地响应、复旦附中。

---

<div align="center">
<sub>Founded by a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School), Shanghai.</sub>
</div>
