# Changelog

本项目的正式版本记录。版本号与 Git tag / GitHub Release 一一对应。

## v0.1.0-r12 — 2026-12-29 · 2.8.1 (build 29)

> Tag: `v0.1.0-r12` · Patch release fixing five problems reported after testing the packaged app, and hardening the release gate so they cannot regress. Checklist extended with A12–A16 / B7 / F13.

### Added

- **Hybrid cloud ASR with strict three-stage gating (`tutor/hybrid_asr.py`, `tutor/board.py`).**
  A low-cost energy gate drops silence before any model runs; a local SenseVoice-Small
  probe checks a trailing window for `加特林` **anywhere in the sentence**. Nothing is
  uploaded while the wake word is absent. When it is heard — even mid-sentence after a
  long preamble — the locally buffered voiced audio from before the wake word, plus
  subsequent voiced blocks, is uploaded in ordered chunks to the active provider's ASR
  endpoint (DeepSeek `/v1/tools/asr`; OpenAI / SiliconFlow
  `/v1/audio/transcriptions`). Silence is never uploaded, even in an active session and
  even if `结束` is never spoken. Providers without a compatible ASR interface
  (Moonshot/Kimi, Qwen compatible channel, Zhipu GLM) automatically stay on the local
  SenseVoice model; cloud failures also fall back locally. The settings dialog gains an
  automatic/local ASR selector, and `tutor/test_hybrid_asr.py` covers zero-upload
  standby, mid-sentence retroactive upload, silent-session gating, provider fallback
  and chunk ordering.

### Fixed

- **False PASS when the board was blank (`tools/r11_ui_gate.py`, `tutor/ui_gate_probe.py`).**
  Every offscreen run now uses an isolated `HOME`, `XDG_*` directories and its own
  Chromium `--user-data-dir`, so it renders correctly even while the real
  `AITutorAir.app` is running. A missing `gate.web` probe is an immediate FAIL; the old
  `if web:` skip that let four blank screenshots pass is removed. Demo injection waits
  for `board.html loadFinished`; transient renderer failures may be retried in a fresh
  isolated directory, but assertions are never skipped or weakened. Screenshots are
  captured after a delayed repaint so the PNG matches the probed DOM.
- **Short-window one-screen layout (`tutor/board.html`, `tools/make_r11_scenes.py`).**
  The old scene script scrolled the board to the bottom and left only the widget (or
  half a classmate line) in 1440×900 / 1512×982 screenshots. `fitOneScreen()` now steps
  through graded densities (normal → compact → tight → two-column → ultra → micro, with a
  canvas height cap); `appendAnswerBlock()` and `pick_quiz` re-fit and scroll to the top
  when everything fits, and only long accumulated sessions scroll to the newest block.
  All four scenes fit on one screen at 1440×900, 1512×982, 1000×902 and 1000×820.
- **Viewport visibility assertions.** The probe checks each rendered marker capsule
  (`教 / 问 / 同学·小π / 批改 / 错因 / 下一步`) and each widget rectangle against the real
  screenshot viewport (`marks[].visible`, `widgets[].inView`, `oneScreen.fits`), instead of
  merely checking DOM existence.
- **State-flow error label (`tutor/ui_stageflow.py`).** The bottom `错误` node keeps its
  full text (global nodes no longer reserve the background column width); its subtitle is
  `异常提示` unless the state really is `error`. `暂停` still shows `已挂起`.
- **Right-hand question region (`tutor/board.py`).** The crop is drawn as a centred white
  paper card with subtle shadow/border, scaled proportionally to the panel width and
  labelled `第 N 题 · 题干区域`; `region_has_pixmap` is asserted. The top-bar
  `模型 / 语言…` entry is verified on-screen, clickable and with the full tooltip.

### QA

- Authoritative checklist extended with A12–A16, B7 and F13; `tools/release_self_check.py`
  now enforces the extended report coverage and checks that every gate group has
  `oneScreen.fits=true`, visible marks and in-view widgets.
- New r12 report/audit/evidence and regenerated r12 screenshots, social preview/cards,
  demo GIF/MP4 and press kit (r11 assets remain on disk but are no longer linked).

## v0.1.0-r11 — 2026-12-29 · 2.8.0 (build 28)

> Tag: `v0.1.0-r11` · 定位：把三项用户反馈追到根因并修复——右侧题干裁图不稳、会话中途白板被清空、静默抓图与预思考提速；同时重做沉浸式课堂布局，并加上发布阻塞式 UI 自检门禁。全部本地确定性逻辑，离线可复现。

### Fixed

- **Stable single-question crop (`tutor/region_tracker.py`, new).** The old logic treated a
  whole page or a multi-question block as the question and did not degrade under occlusion
  or skew. The new tracker clusters line blocks into a single question and rejects poor
  regions with explicit quality gates:
  - blank page: ink ratio < 0.0025;
  - occlusion: dark ratio > 0.25, or largest dark block > 0.12;
  - whole-page block: b/w or b/h > 0.92;
  - merged multi-question block: b/h > 0.72;
  - near-square block: aspect 0.85–1.18.
  Region states are `ok / fallback_last / retry / occluded / skewed / blank / no_block`,
  held for a 20 s TTL; the rail badge reports the real state (it no longer claims a
  complete block was located when it was not). The `board.py` frame loop refreshes the
  region preview every 0.6 s; a successful observe records the focused question id.
- **Board preserved across turns (`tutor/board.html`, `tutor/board.py`).** The old render
  replaced the whole DOM on every turn, and loading or error states wiped the existing
  board. `render(payload)` now supports modes `clear / append / replace` (default
  `replace`, backwards compatible); `appendAnswerBlock()` appends a new block with a
  divider, and `_mountOne` / `mountWidgetsIn` mount interaction widgets onto new blocks
  only. Loading adds a lightweight trailing placeholder; errors and empty text leave the
  old board intact; `clear` fires only at session end or a manual clear. In `board.py`,
  `_on_question`, `_on_done` (ordinary answer) and `_on_error` append; `session_synthesis`
  still replaces; `_clear_board` pushes `clear`.
- **Silent capture and pre-think warm path (`tutor/prethink_cache.py`, new).**
  `PrethinkCache` keeps standby frames (`record_frame` / `latest_frame`) and pre-generates
  2–4 ideas, hints and drafts keyed by question number; `match` normalises the number,
  recognises a number without a false hit, and exposes `mark_hit / miss / stats`. The
  frame loop records frames and prepares after a successful observe; `ask_async` matches
  first, a hit emits a `prethink_cache` event, and a worker that hits with a cached frame
  reuses it and skips the cold capture. Requests record `t_ask / t_frame / t_first`
  (`time.monotonic`) and `frame_source` (`standby_cache` / `fresh_select`); result logs
  carry `frame_source` and `timing{frame_s, first_s}`. The Bridge carries the
  `prethink_cache` signal and `_on_prethink_cache` shows the state corner badge “预” plus a
  log entry.

### Changed

- **Layout overhaul (`tutor/ui_stageflow.py` rewritten).** The dual-line card is now
  284×296 (CARD_W = 284, CARD_H = 296): 10 nodes (6 foreground, 2 background, 2 global)
  over 15 visible edges — foreground elapsed capsules e1–e5, cross-line parallel-silent
  e7a/e7b, background elapsed e8, pre-think merge corridor e9, standby→solving dashed loop
  e6, e10, and the bottom dotted “any state → pause / error” summarising e12–e15. Edge
  labels show measured ms; with no data they read “预思考汇入”. `board.py`: rail width
  300 px; camera, pause and history share one row; the pin checkbox is single-row; the
  three cards are 400 px high; the footer reads “说「加特林」唤醒 · 「结束」收尾”. No
  horizontal scroll or clipping remains.
- **Release-blocking self-check gate.** `tutor/ui_gate_probe.py` (new) collects control
  rects/checks, `rail_scroll_max`, `text_fit`, flow geometry and web probes (widget
  rects, ancestor clipping, out-of-bounds controls, text boxes, answer length, scroll).
  `tools/r11_ui_gate.py --run` (new) drives the real packaged app offscreen
  (`QT_QPA_PLATFORM=offscreen`) across nine window sizes — 1000×820, 1000×902,
  1000×920, 1000×1000, 1000×1068, 1440×900, 1512×982, 1600×1000, 2400×1080. Four key
  sizes run the full classroom / grade / standby / solving scenarios; the rest run the
  classroom flow only. Geometry assertions plus pixel probes (state-machine right-column
  ink, bottom pause/error ink, 2 px dark column at the right edge) run for every size;
  any failure blocks the release. `--scan` re-checks the three external full-window
  screenshots.
> Note on the pre-think numbers: they come from the deterministic offline harness (`tutor/test_r11_prethink.py`); on a busy machine the medians vary (warm hint ≈0.7–2.2 ms, first-token lead ≈280–460 ms, assertion ≥200 ms). Raw timings of the latest run are written to `docs/launch/evidence/r11_prethink_harness.json`. The 4/4 crop figure comes from four synthetic frames of one self-written layout.

### Measured (deterministic offline harness, `tutor/test_r11_prethink.py`)

Fake solver fixed sleep 120 ms; cold capture fixed 350 ms; three warm and three cold runs,
median. The harness is offline and does not call any model.

| Dimension | Warm (pre-think hit) | Cold (fresh select) |
| :--- | ---: | ---: |
| Ask → first hint | 2.2 ms | — |
| Capture selections / wait | 0 selections / 0.0 ms | 1 selection / ≈362.9 ms |
| Total cold path | — | 763.0 ms |
| First token | 968.0 ms | 1425.0 ms |
| Warm lead on first token | **457.0 ms** (≥200 ms assertion PASS) | — |

The first-token absolute figures include a fixed worker-thread startup constant; real-model
and audio end-to-end first response still awaits real-device measurement.

### UI gate result

- `tools/r11_ui_gate.py --run`: **GATE RESULT: PASS** (21 groups, 0 fails); report
  `docs/launch/evidence/r11_ui_gate_report.json`.
- `tools/r11_ui_gate.py --scan`: **SCAN RESULT: PASS (3)** over the three external
  full-window screenshots.

### Known limitations

- The two failing tests (`test_dialog_scroll.py`, `test_motion_gate.py`) pre-date r11 and
  were already failing on the HEAD r10 worktree: one asserts an elastic font ≥ 16.4 px,
  which conflicts with the r9 one-screen compact/tight typography; the other uses a stale
  `Dummy study_tracker` attribute. They are not r11 regressions.
- First-token absolute numbers come from a deterministic offline harness; the real
  model and audio end-to-end first response has not yet been quantified on a real device.
- Crop fallback remains heuristic; a heavily occluded or highly skewed frame degrades to
  the last good crop rather than guessing a new block.

### Tests

- `tutor/test_r11_crop.py` — 4/4 single-question crops (100 %), 0 whole-page misjudgments;
  occlusion/skew → fallback_last with truthful badge; blank/all-dark degrade; failure →
  retry → recover; focus follows the question number. PASS.
- `tutor/test_r11_session.py` — 11/11 PASS: previous answers survive, placeholders do not
  take over, two answer blocks accumulate, qblocks = 0 after clear, earlier stems and
  follow-ups stay in context.
- `tutor/test_r11_prethink.py` — offline pre-think warm/cold harness, PASS (see Measured).
- Core suites all PASS: `test_round3_ui`, `test_classroom_r10`, `test_quiz_card_r10`,
  `test_stageflow_visual`, `test_stateflow_dual`, `test_one_screen_layout` and others.
- Totals: `tutor/test_*.py` 50 tests, 48 PASS; the 2 stale tests are listed above.

### Docs & launch assets (post-release refresh)

- **Demo refreshed for r11:** `docs/launch/demo_aitutorair_r11.gif` (960×540, ≈44 s) /
  `.mp4` (1280×720, 10 fps, ≈44.2 s). Real r11 screens on a self-written synthetic
  worksheet; no pupil data.
- **Screens:** `docs/screenshots/aitutorair_r11_classroom_teach_ask.png` (1000×1068),
  `aitutorair_r11_classroom_grade_quiz.png`, `aitutorair_r11_standby_silent.png`,
  `aitutorair_r11_stateflow_big.png` (2× 568×592), `aitutorair_r11_stateflow_rail.png`
  (282×296).
- **Social preview & cards** rebuilt for r11 (Pillow + OpenCV deterministic drawing, no
  generative image models) by `tools/build_launch_assets_r11.py`:
  `social_preview_r11_1280x640.png`, `social_cards_r11/card_wide_1600x900.png`,
  `card_square_1080.png`, `card_vertical_1242x1660_zh.png`. Provenance:
  `docs/launch/evidence/launch_assets_r11_build.json`.
- **New tools (under `tools/`, gitignored; submitted with `-f` at release):**
  `tools/make_r11_synth.py`, `tools/make_r11_scenes.py`, `tools/r11_ui_gate.py`,
  `tools/make_r11_screens.py`, `tools/build_launch_assets_r11.py`.
- **Launch copy to r11:** `docs/launch/r11_launch_kit.md` (new), `github_about.md`,
  `press_kit.md`, `press_release.md`, `faq.md`, `faq.zh-CN.md`, `launch_kit_en.md`,
  `launch_kit_zh.md`, `share_links.md`, `outreach_playbook.md`, `7_day_launch_plan.md`,
  `awesome_lists_and_pr_targets.md`, `llms.txt`, `docs/launch/README.md`; README.md /
  README.zh-CN.md embed the r11 demo and new screenshots. Old r10 files are retained.

## v0.1.0-r10 — 2026-12-28 · 2.7.0 (build 27)

> Tag: `v0.1.0-r10` · 定位：在 always-on 陪教之上补全「教 → 问 → 练 → 批」的课堂环路：当场批改 + 错因、可选的 AI 同学一句、`quiz_card` 当场判分、可检查的学习者记忆（L1/L2/L3 + 掌握度 + 简化间隔复习）。全部本地确定性逻辑，零新增依赖，零新增网络请求。

### Added

- **Classroom loop (`tutor/classroom_loop.py`).** A local, deterministic state machine
  reads each pupil sentence and assigns the turn's role:
  - **teach + ask** (default): one small hint, closed by a short answerable question;
  - **grade on the spot** ("我写完了/帮我检查一下/对吗"): the board returns three fixed
    parts — `【批改】` right / wrong / partly right / one step short · `【错因】`
    concept / method / calculation / misread / expression · `【下一步】` one concrete
    move. The prompt requires the key step to be re-computed independently before
    judging, and the final answer is never written;
  - **practise** ("再练一题/来一道类似的"): one same-topic variant as a `quiz_card`
    widget spec, marked locally;
  - **review** ("我懂了/做对了/我来讲一遍"): the pupil states the key idea in their own
    words, then answers one transfer question.
  - Phase labels (`PHASE_LABELS`) and per-turn prompt blocks; last 30 sessions kept in
    `classroom_state.json` under the app data directory.
- **AI classmate (optional).** Teach and review turns may add a single
  `【同学·小π】…` line (≤40 characters): a plausible peer misconception for the pupil
  to judge. Configurable name (`classroom_peer_name`), never shown on grading or
  practise turns, designed to appear roughly every two to three turns.
- **`quiz_card` widget — the 33rd offline widget (`tutor/widgets/quiz_card.js`).**
  Multiple-choice practice card, pure DOM, zero CDN: tap an option and it is marked
  locally (green right / red wrong), with explanation, next, summary and retry; KaTeX
  typesetting via the existing local bundle.
- **Inspectable learner memory (`tutor/learner_memory.py`).**
  - L1 episode log (`learner_l1.jsonl`: ask / graded / practice / review, with id,
    timestamp, subject, topic, verdict, error type);
  - L2 per-topic mastery facts (`learner_l2.json`: counts, streak, interval, next due,
    status new / review / weak / mastered, error-type counts, evidence ids);
  - L3 profile (`learner_l3.json`: mastery by subject, weak topics, error-type counts,
    due reviews);
  - simplified spaced review: intervals 1 / 2 / 4 / 7 / 15 / 30 days on correct
    streaks, 12 hours after a slip; three correct in a row marks a topic mastered;
  - a deterministic 38-rule topic guesser across five subjects; a profile block of at
    most 420 characters injected into the prompt;
  - stored under `SKYDIVE_LEARNER_DIR` or
    `~/Library/Application Support/SkydiveTutor/learner`; reset by deleting the folder.
- **Five new config keys** (all in `tutor/board_config.example.json`):
  `classroom_loop_enabled` (default true), `classroom_peer_enabled` (true),
  `classroom_peer_name` ("小π"), `learner_memory_enabled` (true),
  `learner_memory_max_chars` (420).

### Changed

- `WIDGET_TYPES` 32 → 33 (`quiz_card`), in both `tutor/board.py` and `tutor/board.html`;
  widget tests updated to the 33-widget contract.
- Board system prompt now states 33 widgets; during the classroom loop a phase block
  and the learner profile block are appended to the system prompt, and the closing
  instruction is phrase-tailored per phase.

### Measured (real DeepSeek flash API, thinking disabled, temperature 0.1)

Ten synthetic scenarios × two arms (r9 prompt vs r10 prompt), 20 calls; worksheets
are self-written, not a pupil's work. Sample is small and indicative only.

| Dimension | r9 arm | r10 arm |
| :--- | ---: | ---: |
| Grade verdict correct on 6 written attempts | 0/6 | 6/6 |
| Three-part grade (批改 / 错因 / 下一步) complete | 0/6 | 6/6 |
| Error cause plausible | — | 6/6 |
| Final answer leaked on grade turns | 0 | 0 |
| Unrelated widget attached on grade turns | 4/6 | 0/6 |
| Mean latency on grade turns | 2.35 s | 1.53 s |
| Mean output tokens on grade turns | 211 | 132 |
| Practice `quiz_card` valid (4 options, answer index, explanation, closing line) | 0/2 | 2/2 |
| Teach turn closed by a question | 0/2 | 2/2 |
| Optional `【同学·小π】` line present | 0/2 | 1/2 (by design, occasional) |

Two hardening rules came out of the experiment: an independent re-computation of the
key step before grading (a wrong arithmetic line had been accepted), and verifying the
`answer` index against the explanation when composing a `quiz_card`.

### Known limitations

- Grading is single-pass LLM judgement over a photographed page, not symbolic
  verification; a clean photograph and legible final answers are assumed.
- Topic tagging is a 38-rule deterministic guesser (no embeddings, no model call);
  mis-tags land in a near-by topic but never lose the episode.
- Simplified spaced review (fixed interval table), not a full FSRS scheduler.
- The `quiz_card` answer key is model-authored; the prompt asks the model to compute
  before fixing the index, and the widget marks locally, but a wrong key remains
  possible.
- The AI classmate line is a single optional peer remark, not a concurrent
  multi-agent classroom.

### Provenance

The classroom loop, on-the-spot grading and inspectable learner memory were informed
by the public designs of **OpenMAIC** (THU-MAIC) and **DeepTutor** (HKUDS) as
comparison points. AITutorAir is an independent implementation containing no upstream
code, and is not affiliated with, sponsored by, or endorsed by either project.

### Tests

- `tutor/test_classroom_r10.py` — 122 checks, PASS.
- `tutor/test_quiz_card_r10.py` — offscreen Qt WebEngine interaction, PASS; proof
  screenshot `docs/screenshots/aitutorair_r10_quiz_card_20261228.png`.
- `tutor/test_board_widgets_r9_all.py` — 33 widgets consistent, PASS 11/11;
  `tutor/test_widget_routing.py` — PASS.
- Tutorial r9 self-checks (`test_interaction_skills.py` 49/49, `test_early_stop.py`,
  `test_hotkey_background.py`) — PASS; `pytest tests -q` baseline unchanged (see log).

### Docs & launch assets (post-release refresh)

- **Demo refreshed for r10:** `docs/launch/demo_aitutorair_r10.gif` / `.mp4` (43 s) —
  standby and dual-line state flow, classroom loop teach → ask → practise → grade,
  AI classmate line, on-the-spot grading, `quiz_card` before/marked, 33 widgets,
  324.9 ms local reflex, 4K compression and hotkeys. Real r9–r10 screens on a
  self-written synthetic worksheet; no pupil data.
- **Screens:** `docs/screenshots/aitutorair_r10_teach_ask_peer_20261228.png`,
  `aitutorair_r10_grade_spot_20261228.png`, `aitutorair_r10_quiz_card_before_20261228.png`,
  `aitutorair_r10_quiz_card_marked_20261228.png`.
- **Social preview & cards** rebuilt for r10 (Pillow + OpenCV, no generative image
  models) by `tools/build_launch_assets_r10.py`.
- **Launch copy to r10:** `docs/launch/r10_launch_kit.md` (new), `github_about.md`,
  `press_kit.md`, `press_release.md`, `faq.md`, `faq.zh-CN.md`, `launch_kit_en.md`,
  `launch_kit_zh.md`, `share_links.md`, `outreach_playbook.md`, `7_day_launch_plan.md`,
  `awesome_lists_and_pr_targets.md`, both blog posts and `docs/launch/README.md`;
  README.md / README.zh-CN.md embed the r10 demo and new screenshots.
- **Tests:** documentation and assets only — no code changes; the r10 test results
  above stand.

## v0.1.0-r9 — 2026-12-28 · 2.6.0 (build 26)

> Tag: `v0.1.0-r9` · 定位：always-on / standby 静默陪教系统（本地优先、纯离线）。

### Added

- **Always-on / standby silent companion.** The application keeps a silent standby
  state: it listens and watches the workbook locally, observes the page and prepares
  ideas ahead of time, and answers the moment the pupil addresses it by wake word or
  hotkey. In standby, no data leaves the machine: the idle path runs only a local
  energy gate, VAD and wake-word check.
- **Dual-line state machine UI.** A combined foreground interaction line and silent
  background line, **10 nodes in total** (within the 10-node ceiling): standby,
  listening, recognising, solving, whiteboard, done; watching silently, idea prepared;
  paused, error. Each node has one local vector SVG icon (no bitmap, no pixel-generated
  art). Transitions are driven by real engine events (`stage`, `state`, `hotkey`,
  `prethink_hit`, `study_progress`).
- **Real per-edge latency.** Every transition edge shows real ms computed from engine
  event timestamps: latest reading plus a mean (5-minute window with ≥3 samples;
  falls back to the last five readings when the window is too thin). A transition
  highlights for about 1.5 s, then settles into an afterglow. Readings persist to
  `stateflow_stats.json`.
- **Configurable hotkey.** Eight selectable keys (left/right Ctrl, Shift, Option,
  Command); default left Ctrl. Hold to listen, release to sleep. Real key events were
  verified through CGEvent taps. Two listen modes: standby wake-word mode and hotkey
  mode (on release, standby VAD/ASR and the energy gate sleep completely).
- **Early snapshot ASR.** A first transcription begins after a 350 ms pause once at
  least 700 ms of speech has been heard; a completed intent shortens the endpoint
  hangover (1400 → 600 ms). If the pupil speaks again, the early result is dropped
  and the utterance is re-transcribed from scratch — no word is lost.
- **23 new offline interactive widgets**, 32 kinds in total:
  - Mathematics (8): unit circle, sequence board, distribution histogram, scatter
    regression, vector board, complex plane, feasible region, Venn diagram.
  - Physics & Chemistry (9): mechanics slope, projectile, optics ray, wave, collision,
    atom structure, equilibrium, electrochemistry, titration curve.
  - Chinese & English (6): poetry timeline, classical word, literary tags, tense
    switch, word root, role-play dialogue.
  Each widget is a genuine Canvas 2D / DOM interaction, zero CDN, offline, with an
  offline test and a proof screenshot.
- **Interaction-knowledge ledger.** `knowledge/interaction_skills/`: mathematics 112
  (106 new_learned), physics 57 (55), chemistry 56 (54), Chinese 36 (34), English 36
  (35); **284 newly learned** entries in total.
- **One-screen whiteboard layout.** When an answer is long, the board steps down
  through compact → tight typography and, on wide screens, a two-column body with the
  question block spanning both columns; short answers keep the normal size. Limited
  scrolling remains only when even the tightest level cannot fit.
- **Standby pre-thought extended to interaction.** When a background pre-thought hit
  matches the question, the subject's prepared interaction plan (preferred widget,
  alternatives and parameter hints) is injected together with the cached ideas, so a
  pupil's "I don't get this part" can be answered with an interactive widget at once.

### Changed

- **Lighter vision upload.** Model vision input capped at **1440 px** long side, JPEG
  quality **82** (previous baseline 1800 px / q88). Measured against that baseline:
  bytes **−48 %**, vision tokens **−36 %** (3442 → 2192), SSIM **0.984**, ink recall
  **0.995**. The local display crop keeps the full-resolution frame.

### Performance

- Measured on the four-core Intel i7 Mac (macOS 15.7.9): ASR warm median about
  **1.2 s** (range 0.56–2.7 s); VAD endpoint wait about **1.38 s**; engine routing /
  pre-think lookup **< 1 ms** (median 0.3 ms); ASR cold start a one-off about **14 s**.
- The early snapshot moves "speech end → ASR start" from 1.4 s to 0.35 s, saving about
  **1.0 s** per utterance in expectation.
- The retained local first-response baseline remains **324.9 ms median** on the local
  chain (energy gate 60.2 ms + capture request 264.6 ms + stage update 0.1 ms). The
  cloud model's first token is additional: typically about 1–2 s with DeepSeek, up to
  roughly 2.5–6.4 s on a low-cost flash tier.

### Tests

- `tutor/test_early_stop.py` — early-stop snapshot endpointing.
- `tutor/test_one_screen_layout.py` — one-screen layout levels (normal → compact → tight → two columns).
- `tutor/test_interaction_skills.py` — ledger injection, subject routing, fallback widget and pre-thought interaction plan.
- `tutor/test_hotkey_real.py`, `tutor/test_hotkey_background.py` — real CGEvent hotkey
  events and background hotkey mode.
- `tutor/test_stateflow_dual.py` — **156 PASS**; dual-line state machine flow.
- `tutor/test_stageflow_visual.py` — **65 PASS**; stage-flow visuals and vector icons.
- `tutor/test_stateflow_wiring.py` — **14 PASS**; engine-event wiring to the flow UI.
- `tutor/test_widgets_math_ext.py`, `tutor/test_widgets_physchem_ext.py`,
  `tutor/test_widgets_lang_ext.py` — new widget suites.
- `tutor/test_asr_queue.py` — ASR queue and re-transcription order.

### Fixed

- Hotkey and standby wiring verified end-to-end with real CGEvent events; the background
  observer stops cleanly on pause or close, with no zombie thread or duplicate scan.

### Documentation

- README (English and Chinese) rewritten for r9: always-on standby positioning, dual-line
  state machine, early-stop ASR, configurable hotkeys, 32 offline widgets, ledger
  scale, compression figures, measurement boundary, acknowledgements with licences and
  links, and the Fudan University High School author note.
- Bilingual r9 release notes: `docs/release_notes/v0.1.0-r9.md`.
- r9 launch kit: `docs/launch/r9_launch_kit.md`; GitHub About and topics:
  `docs/launch/github_about.md`.

### Upgrade notes

- Reopen AITutorAir after updating so the new board and hotkey arguments take effect;
  existing `.env.local`, keys and session history remain untouched.
- Optional: merge new tuning keys from `tutor/board_config.example.json` into
  `tutor/board_config.json`.
- **Rollback switches:** set `vision_model_max_side` back to `1800` and
  `vision_model_jpeg_quality` back to `88` to restore the previous upload baseline;
  set `asr_early_stop_enabled = false` to return to the previous endpointing behaviour.

### Known limitations

- Sideways-lying (landscape) pages remain a known weak spot in orientation detection:
  a page lying on its side may be judged 0°. Carried over to r9; improvements are on
  the roadmap.

## v0.1.0-r8 — 2026-12-27

### Performance and local responsiveness

- **Local first-response benchmark:** voice energy-gate → 4K capture request → stage-status update measured **324.9 ms median** on a four-core Intel i7 Mac (macOS 15.7.9, UGREEN FineCam 4K CM973). The cloud model's first token is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier). Raw data: `docs/launch/local_500ms_benchmark.json`; reproduce with `tools/bench_local_500ms.py`.
- **Lighter 4K camera load:** CameraBridge default preview reduced to 800 px / 2 fps, full-resolution stream 0.5 fps when idle (4K frames remain 3840×2160); a `capture.request` still forces an immediate 4K frame.
- **Speech-onset capture prefetch:** the 4K capture request is written the moment speech is detected and the solver reuses that frame, so capture overlaps ASR instead of adding a second wait (typed questions still force a fresh frame).
- **Lighter ASR load:** partial ASR disabled by default (`asr_partial_enabled=false`), optional 1.8 s interval; the pending final-ASR queue holds up to two utterances and preserves their order, dropping only the oldest when a third arrives; wake-standby gate requires 300 ms of speech while an active session keeps the 60 ms gate.
- **Arbitrary-angle deskew in the model-plus-local pipeline:** large rotations (45°/90°/180°/270° and arbitrary angles) use the model angle as a coarse correction, then local projection refines the residual; multi-line question blocks are kept whole (a 180° page previously collapsed to a single row).
- **Faster local deskew:** skew estimation runs on a 480 px working copy (coarse step 2°), region expansion on a 1400 px working copy, then maps coordinates back to the 4K frame; OpenCV threads capped at 2. Synthetic 4K: block expansion ~141 ms median, deskew + crop ~531 ms median (cubic rotation on a pre-scaled working copy); skew estimate on a 15° page ~241 ms median.
- **Model vision input capped at 1800 px** on the long side (was 2200) to reduce upload time and token cost while keeping the local crop at full 4K resolution.

### Documentation and launch assets

- README (English and Chinese) rewritten in a British-English register; added the Fudan Affiliated High School / mathematics author note, the local `<500 ms` response table, the any-angle deskew explanation and a 22-second walkthrough GIF.
- Added `docs/launch/`: English and Chinese launch kits, awesome-list and PR targets, a seven-day launch plan, two technical write-ups, six good-first-issue drafts, a 1280×640 social preview, and the demo GIF/MP4.
- Added `.github/ISSUE_TEMPLATE/` and CI workflow.


### Feature checklist

- [x] **Local first response under 500 ms** — measured median **324.9 ms** for the local perception/feedback path: speech energy-gate activation 60.2 ms (60 ms audio window + processing), 4K capture request/prefetch 264.6 ms (issued at speech onset and overlapped with ASR), stage-status update 0.1 ms. Methodology and raw runs: `docs/launch/local_500ms_benchmark.json`; reproduce with `.venv/bin/python tools/bench_local_500ms.py`. This is a local first-response figure, **not** a cloud-model generation time: the first token from the chosen cloud/local LLM is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier).
- [x] **4K capture, automatically straightened** — camera selects its highest resolution (UGREEN FineCam 4K CM973: 3840×2160) and corrects any tilt via a model angle fused with local projection refinement; full question blocks are cropped upright at up to 4K for the right-hand card.
- [x] **Socratic guidance, not ready-made answers** — leading questions and next-step prompts take priority over handing over a solution; interactive whiteboard shows formulas, graphs and STEM widgets.
- [x] **Local-first by design** — on-device wake-word ASR, image processing and session history remain local; bring your own DeepSeek or OpenAI-compatible key, and choose which frame or text leaves the machine.
- [x] **Round-8 performance hardening** — camera preview 2 fps at 800 px, idle 4K stream 0.5 fps (forced capture on question), partial ASR off by default, wake gate 300 ms in standby / 60 ms in session, final-ASR queue keeps the newest pending utterance, OpenCV capped at 2 threads, skew estimation on a 480 px copy, model vision upload capped at 1800 px; before/after data in `docs/launch/perf_round8_before_after.json`.
- [x] **Documentation and launch pack** — British-English README (English) and matching Chinese README, bilingual launch kits, press kit, FAQ, blog drafts, good-first-issue drafts, issue/PR templates, 1280×640 social preview, 22-second demo GIF/MP4 and downloadable press-kit bundle through `docs/launch/`.

### Upgrade notes

- Close and reopen AITutorAir so the new `board.py` and CameraBridge arguments take effect; keep your existing `.env.local` and `tutor/board_config.json` or merge the new keys from `tutor/board_config.example.json` (`camera_full_fps=0.5`, `camera_preview_fps=2`, `camera_preview_width=800`, `vision_model_max_side=1800`, `asr_partial_enabled=false`, `audio_gate_wake_start_ms=300`).
- No data migration is required; existing session history and keys remain in place. If preview feels too low-frame-rate on your machine, raise `camera_preview_fps` to 3–4 in `tutor/board_config.json`.

## v0.1.0-r7 — 2026-12-27

第七轮返工：4K 摄像头、任意角度完整题块摆正、右侧原图清晰显示、宽屏满屏白板、CPU 优化、大图分块 OCR 兜底与品牌素材入库。

### Feature checklist

- [x] **① 摄像头自动最高分辨率 + 低清预览流 + 约 1 秒 4K 抓拍**
  - `CameraBridge.swift` 不再写死 1280×720：按设备 `formats` 像素面积自动选择最高格式（当前 UGREEN FineCam 4K CM973 → `3840x2160@30`）。
  - 双流输出：`latest.jpg` 全分辨率 q0.92 / 1fps；`latest_preview.jpg` 1024×576 q0.72 / ~4fps，左侧实时画面只读低清预览流。
  - `capture.request` 触发立即抓拍；`board.py` 提问瞬间调用 `_request_fresh_frame()`。实机测试：`touch capture.request` → 新 4K 帧落盘 **0.06 s**。
  - 实机 `meta.json` 关键字段：`width=3840, height=2160, bytes≈1,344,481, format=3840x2160@30.0, fps≈0.95, preview_width=1024, preview_height=576, preview_fps≈2.9–3.9, preview_quality=0.72, quality=0.92, max_supported=3840x2160, preset=AVCaptureSessionPreset3840x2160, mode=max_format`。
  - 注：该摄像头 `supportedMaxPhotoDimensions` 与视频格式尺寸相同（最高即 3840×2160），没有高于 4K 的静态拍照模式。
- [x] **② 任意角度连续摆正（5°/15°/20°/25°/-12° 等）**
  - 模型输出契约升级：`【角度】θ`（-180~180 连续浮点，顺时针为正，可带小数），保留 `【方向】0|90|180|270` 兜底；`socratic.parse_model_angle()` 解析并归一化。
  - 本地 `vision_region.estimate_skew_angle()`（±28° 投影粗搜 + 0.1° 精修）+ `fuse_skew_angles()` 融合模型角度 + `refine_skew_angle()` 局部精修 + `rotate_bound(expand=True)` 无损摆正。
  - 合成题纸验证：旋转 5°/15°/20°/25°/-12°，估计误差均 **0.0°**；实机倒置 4K 帧融合结果：本地 4.4° + 模型 -3.5° → 融合 1.51° → 精修 **4.31°**。
- [x] **③ 右侧显示摆正后的完整清晰题干原图**
  - 不再把纸面压到 1000px：`app.crop_page_jpeg(..., max_long_side=None)` 保留 4K 纸面；仅上传给模型时 `_fit_model_b64()` 缩到 ≤2200px / ≤1.8MB，本地区域裁剪始终用高清原图。
  - `expand_region_to_block()` 二次题块校正（文字掩码行块 + 模型框垂直边界约束 + 安全边距）；实机 4K 第 18 题输出 **1070×458、q93**，题号到最后小问完整清晰。
  - 修复 `rounded_pixmap` 的 cover 居中裁切 bug：新增 `rounded_pixmap_contain()`（contain 完整显示不切边 + `devicePixelRatioF()` HiDPI 渲染）；右侧角标显示“已校正 X.X° · 点击放大”。
- [x] **④ 交互白板宽屏满屏左右铺开**
  - `board.html` 去掉 `#answer` 的 `max-width: 860px; margin: 0 auto` 居中窄列，改为 `max-width:none; width:100%`。
  - 新增 `@media (min-width: 1500px)`：正文 18px、步骤卡弹性多列、互动画布加高、互动卡网格自适应。
  - 几何回归：2400×1080 白板占比 **0.576** 且满宽；1000×1068 = **0.571**、720×720 = **0.506**（与 r6 一致，无回退）。
- [x] **⑤ CPU 性能优化（含优化前后实测）**
  - 静音能量门：numpy RMS/峰值检测（自适应底噪 + 60ms 激活 + 120ms 预卷防丢首字），静音帧不再喂 Silero VAD；持续静音后退出活跃态并 `vad.reset()`。
  - 待命（未唤醒）阶段跳过 partial ASR，只等句尾 final 识别唤醒词；会话内 partial 间隔调至 900ms。
  - 回调热路径去掉 Python 逐样本 `any(abs(v) > 4 ...)`，改 C 级 `bytes.strip(b"\x00")`。
  - 4K 编码降负：CameraBridge 改用 `CIContext` JPEG 编码、全清流 1fps（原先 4fps）、低清预览流 q0.72；`board.py` 帧缓存 `deque(maxlen=4)` 避免 4K 下 ~1GB 内存堆积。
  - **实测（同一台 Intel Mac）：**

    | 项目 | 优化前 | 优化后 |
    | :--- | :--- | :--- |
    | 静默音频 VAD 开销（400×30ms=12s 音频微基准） | 0.345 s CPU → **2.9% 单核** | 0.0238 s CPU → **0.20% 单核**（约 15× 降低） |
    | CameraBridge 摄像头进程 | 旧版 ~25% CPU @1280×720（r6 实机记录） | **18.2% 平均 CPU @真 4K 3840×2160**（20 分钟累积 `ps %cpu`） |
    | 左侧预览解码 | 反复解码 4K `latest.jpg` | 只解码 1024×576 预览流 |
    | 唤醒待命 partial ASR | 有语音片段即触发 | 待命跳过，仅句尾 final |

- [x] **⑥ 大图不支持时 overlap 分块 OCR 拼接**
  - 新增 `tutor/vision_upload.py`：`plan_uploads`（整张/分块阈值 + overlap 0.15–0.25 钳制 + 边缘全覆盖）、`merge_tile_texts`（块边界保守去重）、`ocr_tiles_with`、`extract_whole_or_tiles`（413/400 尺寸超限自动回退分块）。
  - `board.py::_tile_ocr_fallback()` 已接入：接口若拒绝大图，按 1800×1200 / overlap 0.20 分块 OCR → 去重拼接 → 替换图片为文字重发同一问题。
  - 离线单测 41 项全过；真实 API 验收：DeepSeek 接受 4K 整张（HTTP 200，1.051s，关键词召回 1.0，整张 vs 分块文本相似度 1.0），超限回退路径由 413/400 单测覆盖。
- [x] **⑦ CHANGELOG + tag + GitHub Release**
  - 新增本 `CHANGELOG.md`；发布 tag `v0.1.0-r7`。
- [x] **⑧ 品牌矢量素材入库**
  - 新增 `assets/branding/terrashrine_avatar.svg`、`aitutorair_icon.svg` 及预览/512 PNG；`tools/build_brand_assets.py` 一并入库。
  - README / README.zh-CN 顶部展示项目图标（AI 助学图标）；作者个人头像（土地庙 / TerraShrine）放在 About the author / 关于作者 段落。
  - App 图标已替换为 AITutorAir 项目图标（`tutor/assets/app_icon.icns`，AITutorAir.app 2.5.0）。

### Tests

- `tutor/test_round7_4k.py`（新增）PASS
- `tutor/test_vision_region.py` 54/54 PASS
- `tutor/test_vision_upload.py` 41/41 PASS
- `tutor/test_stageflow_visual.py` 61/61 PASS
- `tutor/test_socratic.py`、`tutor/test_round3_ui.py`、`tutor/test_round2_board.py`、`tutor/test_round4_board.py` PASS
- 根 `pytest tests -q`：**195 passed, 2 skipped**

### Known limitations

- 当前摄像头最高只支持 3840×2160（静态拍照与视频格式同尺寸），不存在更高分辨率模式。
- 密集手写区紧贴下一题时，题块二次校正可能带入上一题末尾 1 行手写（已通过模型框垂直边界约束收紧；不影响本题完整性）。
- DeepSeek 视觉接口当前接受 4K 整张；overlap 分块回退仅在接口真正返回尺寸/413 类错误时触发，其正确性由离线单测与验收脚本保证。
- 应用名称与 bundle id 当前保持 AITutorAir，后续如调整可另开版本说明。

---

## 更早版本

- `v0.1.0-r6-audited` — 五阶段状态机连线、双上行指示、本机→云端→模型→白板拓扑、移除语音回复、顶栏极简、窄屏零滚动与白板占比修复。
- `v0.1.0-r4-audited` — 首个公开基础版本（离线伴学板、Socratic 流程、互动组件、License / 密钥安全整理）。
