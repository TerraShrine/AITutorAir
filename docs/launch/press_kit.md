# AITutorAir press kit

Everything a writer, teacher or community moderator needs in one place. All figures are reproducible from the repository; all screenshots use a self-written synthetic worksheet.

## Quick facts

| Item | Detail |
| :--- | :--- |
| Name | AITutorAir (ATA) · 中文名 AI 巡光伴学 |
| What it is | Open-source, local-first, always-on AI companion tutor for macOS: silent standby and pre-think, stable single-question crop, 4K worksheet reading, any-angle deskew, a Socratic interactive whiteboard, a classroom loop (teach → ask → practise → grade), on-the-spot grading, an optional AI classmate and inspectable learner memory |
| Founder | A mathematics enthusiast at Fudan University High School (Fudan Affiliated High School), Shanghai |
| Licence | Apache-2.0 |
| Release | `v0.1.0-r11`, 29 December 2026 · App bundle 2.8.0 (build 28) |
| Local first response | 324.9 ms median (energy gate 60.2 ms + 4K capture prefetch 264.6 ms + stage update 0.1 ms) |
| Pre-think warm path (offline harness, median) | ask → first hint 2.2 ms warm; first token 968.0 ms warm vs 1425.0 ms cold, lead 457.0 ms |
| Cloud model latency | Additional: 2.5–6.4 s to first token observed with a low-cost DeepSeek flash tier |
| Hardware tested | Four-core Intel i7 Mac, macOS 15.7.9, UGREEN FineCam 4K CM973 |
| Models | DeepSeek or any OpenAI-compatible `/v1/chat/completions` endpoint, bring your own key |
| Links | Repo: https://github.com/TerraShrine/AITutorAir · Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11 |

## Soundbites

- “A chat window waits for the cloud before it can react. AITutorAir’s local pipeline wakes on speech, requests a 4K frame and updates the stage display in a measured 324.9 ms median — before any network call.”
- “The crop clusters line blocks into one question and degrades honestly: if the page is occluded, skewed, blank or a whole-page block, the badge says so instead of pretending a complete block was found.”
- “The whiteboard stops disappearing between turns: previous answers, follow-ups and widgets stay until the session ends or the pupil clears the board manually.”
- “In standby, prepared ideas are cached by question number; a hit reuses a standby frame and skips the cold capture, and the frame source and timing are logged.”
- “It asks leading questions instead of handing over the answer.”
- “The classroom loop teach → ask → practise → grade stays: the pupil says they have finished, and the board answers with 批改, 错因 and 下一步 — never the final answer.”
- “All 33 interactive widgets are offline, with no CDN; the classroom loop and learner memory are plain local files.”
- “Before release, a nine-size offscreen UI gate runs geometry and pixel probes; any failure blocks the release. r11 passed: 21 groups, 0 fails.”

## Copy and assets

| Asset | File |
| :--- | :--- |
| Press release (EN + ZH) | [`press_release.md`](press_release.md) |
| r11 launch kit (one-liners, social posts, GitHub About & topics) | [`r11_launch_kit.md`](r11_launch_kit.md) |
| r11 release notes (EN + 中文) | [`../release_notes/v0.1.0-r11.md`](../release_notes/v0.1.0-r11.md) |
| English launch copy (HN, Product Hunt, X, Reddit) | [`launch_kit_en.md`](launch_kit_en.md) |
| 中文发布文案（小红书、知乎、B 站、微博） | [`launch_kit_zh.md`](launch_kit_zh.md) |
| FAQ (EN / ZH) | [`faq.md`](faq.md) · [`faq.zh-CN.md`](faq.zh-CN.md) |
| Technical blog 1 (local first response) | [`blog_01_local_first_tutor_under_500ms.md`](blog_01_local_first_tutor_under_500ms.md) · [`中文`](blog_01_local_first_tutor_under_500ms.zh-CN.md) |
| Technical blog 2 (any-angle deskew) | [`blog_02_4k_any_angle_deskew.md`](blog_02_4k_any_angle_deskew.md) · [`中文`](blog_02_4k_any_angle_deskew.zh-CN.md) |
| Social preview 1280×640 | [`social_preview_r11_1280x640.png`](social_preview_r11_1280x640.png) |
| Wide card 1600×900 (X / LinkedIn) | [`social_cards_r11/card_wide_1600x900.png`](social_cards_r11/card_wide_1600x900.png) |
| Square card 1080×1080 | [`social_cards_r11/card_square_1080.png`](social_cards_r11/card_square_1080.png) |
| Vertical Chinese card 1242×1660 (小红书) | [`social_cards_r11/card_vertical_1242x1660_zh.png`](social_cards_r11/card_vertical_1242x1660_zh.png) |
| Demo clip, r11 (~44 s) | [`demo_aitutorair_r11.mp4`](demo_aitutorair_r11.mp4) · [`demo_aitutorair_r11.gif`](demo_aitutorair_r11.gif) (previous: [`demo_aitutorair_r10.mp4`](demo_aitutorair_r10.mp4), [`demo_aitutorair_r7.mp4`](demo_aitutorair_r7.mp4)) |
| Screens: teach + ask full window | [`../screenshots/aitutorair_r11_classroom_teach_ask.png`](../screenshots/aitutorair_r11_classroom_teach_ask.png) |
| Screens: grading + marked quiz card | [`../screenshots/aitutorair_r11_classroom_grade_quiz.png`](../screenshots/aitutorair_r11_classroom_grade_quiz.png) |
| Screens: standby silent | [`../screenshots/aitutorair_r11_standby_silent.png`](../screenshots/aitutorair_r11_standby_silent.png) |
| State flow 2× / rail card | [`../screenshots/aitutorair_r11_stateflow_big.png`](../screenshots/aitutorair_r11_stateflow_big.png) · [`../screenshots/aitutorair_r11_stateflow_rail.png`](../screenshots/aitutorair_r11_stateflow_rail.png) |
| One-click share links | [`share_links.md`](share_links.md) |
| Outreach emails and awesome-list PRs | [`outreach_playbook.md`](outreach_playbook.md) |
| Raw benchmark | [`local_500ms_benchmark.json`](local_500ms_benchmark.json) |
| UI gate report | [`evidence/r11_ui_gate_report.json`](evidence/r11_ui_gate_report.json) |
| Asset build provenance | [`evidence/launch_assets_r11_build.json`](evidence/launch_assets_r11_build.json) |
| Complete press kit bundle (zip) | [`AITutorAir_press_kit.zip`](AITutorAir_press_kit.zip) |

## Suggested story angles

1. **Why local first response matters for attention.** The interface reacts in 324.9 ms while the cloud model runs separately; how energy gating, preview/4K stream separation and capture prefetch overlap with speech recognition.
2. **A crop that knows when it does not know.** Line-block clustering and quality gates for blank, occluded, whole-page, merged or near-square regions; honest fallback states and a truthful badge instead of a false “located” claim.
3. **Keeping the history on the board.** Append-only answer blocks, lightweight loading placeholders and errors that never wipe previous work; clear only at session end or manually.
4. **Pre-think before the pupil asks.** Standby frames and prepared ideas cached by question number; warm-path reuse skips the cold capture, with frame source and timing logged.
5. **Socratic AI for printed schoolwork.** Hints and interactive widgets instead of finished answers, built by a secondary-school student in Shanghai.
6. **A release-blocking UI gate.** Nine offscreen window sizes, geometry assertions and pixel probes run against the real packaged app; any failure blocks the release.

## Usage notes

- Always distinguish the **local first response** (324.9 ms) from the **cloud model answer** (2.5–6.4 s to first token observed).
- The pre-think harness numbers (2.2 ms, 968.0 vs 1425.0 ms, 457.0 ms lead) come from a deterministic offline benchmark; first-token absolute figures include a fixed worker-thread startup constant, and real-model end-to-end first response still awaits real-device measurement.
- Screenshots and demo clips use a self-written synthetic worksheet, not a real pupil’s paper.
- The project is independent and contains no code from any Skydive or Skydive-style project. The classroom loop and learner memory were compared against the public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS); AITutorAir is not affiliated with or endorsed by either, and contains none of their code.
- All demo frames are real r11 screens driven by a self-written synthetic worksheet; no pupil data is used.
> Note on the pre-think numbers: they come from the deterministic offline harness (`tutor/test_r11_prethink.py`); on a busy machine the medians vary (warm hint ≈0.7–2.2 ms, first-token lead ≈280–460 ms, assertion ≥200 ms). Raw timings of the latest run are written to `docs/launch/evidence/r11_prethink_harness.json`. The 4/4 crop figure comes from four synthetic frames of one self-written layout.
