# AITutorAir press kit

Everything a writer, teacher or community moderator needs in one place. All figures are reproducible from the repository; all screenshots use a self-written synthetic worksheet.

## Quick facts

| Item | Detail |
| :--- | :--- |
| Name | AITutorAir (ATA) · 中文名 AI 巡光伴学 |
| What it is | Open-source, local-first, always-on AI companion tutor for macOS: silent standby and pre-think, 4K worksheet reading, any-angle deskew, a Socratic interactive whiteboard, a classroom loop (teach → ask → practise → grade), on-the-spot grading, an optional AI classmate and inspectable learner memory |
| Founder | A mathematics enthusiast at Fudan University High School (Fudan Affiliated High School), Shanghai |
| Licence | Apache-2.0 |
| Release | `v0.1.0-r10`, 28 December 2026 |
| Local first response | 324.9 ms median (energy gate 60.2 ms + 4K capture prefetch 264.6 ms + stage update 0.1 ms) |
| Cloud model latency | Additional: 2.5–6.4 s to first token observed with a low-cost DeepSeek flash tier |
| Hardware tested | Four-core Intel i7 Mac, macOS 15.7.9, UGREEN FineCam 4K CM973 |
| Models | DeepSeek or any OpenAI-compatible `/v1/chat/completions` endpoint, bring your own key |
| Links | Repo: https://github.com/TerraShrine/AITutorAir · Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r10 |

## Soundbites

- “A chat window waits for the cloud before it can react. AITutorAir’s local pipeline wakes on speech, requests a 4K frame and updates the stage display in a measured 324.9 ms median — before any network call.”
- “The vision model returns the question region and a continuous rotation angle; local projection refinement fuses it and crops the whole block upright, at any angle from 0° to 360°.”
- “It asks leading questions instead of handing over the answer.”
- “r10 closes the lesson loop: teach → ask → practise → grade. The pupil says they have finished, and the board answers with 批改, 错因 and 下一步 — never the final answer.”
- “A peer misconception from an AI classmate, voiced in one line, is often a better question than a hint.”
- “All 33 interactive widgets are offline, with no CDN; the classroom loop and learner memory are plain local files.”

## Copy and assets

| Asset | File |
| :--- | :--- |
| Press release (EN + ZH) | [`press_release.md`](press_release.md) |
| r10 launch kit (one-liners, social posts, GitHub About & topics) | [`r10_launch_kit.md`](r10_launch_kit.md) |
| r10 release notes (EN + 中文) | [`../release_notes/v0.1.0-r10.md`](../release_notes/v0.1.0-r10.md) |
| English launch copy (HN, Product Hunt, X, Reddit) | [`launch_kit_en.md`](launch_kit_en.md) |
| 中文发布文案（小红书、知乎、B 站、微博） | [`launch_kit_zh.md`](launch_kit_zh.md) |
| FAQ (EN / ZH) | [`faq.md`](faq.md) · [`faq.zh-CN.md`](faq.zh-CN.md) |
| Technical blog 1 (local first response) | [`blog_01_local_first_tutor_under_500ms.md`](blog_01_local_first_tutor_under_500ms.md) · [`中文`](blog_01_local_first_tutor_under_500ms.zh-CN.md) |
| Technical blog 2 (any-angle deskew) | [`blog_02_4k_any_angle_deskew.md`](blog_02_4k_any_angle_deskew.md) · [`中文`](blog_02_4k_any_angle_deskew.zh-CN.md) |
| Social preview 1280×640 | [`social_preview_1280x640.png`](social_preview_1280x640.png) |
| Wide card 1600×900 (X / LinkedIn) | [`social_cards/card_wide_1600x900.png`](social_cards/card_wide_1600x900.png) |
| Square card 1080×1080 | [`social_cards/card_square_1080.png`](social_cards/card_square_1080.png) |
| Vertical Chinese card 1242×1660 (小红书) | [`social_cards/card_vertical_1242x1660_zh.png`](social_cards/card_vertical_1242x1660_zh.png) |
| Demo clip, r10 (43 s) | [`demo_aitutorair_r10.mp4`](demo_aitutorair_r10.mp4) · [`demo_aitutorair_r10.gif`](demo_aitutorair_r10.gif) (previous: [`demo_aitutorair_r7.mp4`](demo_aitutorair_r7.mp4)) |
| One-click share links | [`share_links.md`](share_links.md) |
| Outreach emails and awesome-list PRs | [`outreach_playbook.md`](outreach_playbook.md) |
| Raw benchmark | [`local_500ms_benchmark.json`](local_500ms_benchmark.json) |
| Complete press kit bundle (zip) | [`AITutorAir_press_kit.zip`](AITutorAir_press_kit.zip) |

## Suggested story angles

1. **Why local first response matters for attention.** The interface reacts in 324.9 ms while the cloud model runs separately; how energy gating, preview/4K stream separation and capture prefetch overlap with speech recognition.
2. **Teaching a model to say how tilted a page is.** Asking a VLM for a continuous angle and fusing it with classical projection deskew, including sideways and upside-down pages.
3. **Socratic AI for printed schoolwork.** Hints and interactive widgets instead of finished answers, built by a secondary-school student in Shanghai.
4. **From hint to lesson loop.** How r10's local state machine reads the pupil's sentence to move between teach, ask, practise and grade — with an AI classmate line, an on-the-spot error cause, and learner memory kept in plain local files.

## Usage notes

- Always distinguish the **local first response** (324.9 ms) from the **cloud model answer** (2.5–6.4 s to first token observed).
- Screenshots and demo clips use a self-written synthetic worksheet, not a real pupil’s paper.
- The project is independent and contains no code from any Skydive or Skydive-style project. The classroom loop and learner memory were compared against the public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS); AITutorAir is not affiliated with or endorsed by either, and contains none of their code.
- All demo frames are real r9–r10 screens driven by a self-written synthetic worksheet; no pupil data is used.