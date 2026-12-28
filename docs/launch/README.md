# AITutorAir launch assets

Everything here is derived from the real AITutorAir r10 app and self-written synthetic demo paper. The 324.9 ms figure is the **local first response** (wake-gate + 4K capture request + stage-status update); cloud model generation is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier; 1–2 s typically with DeepSeek in the r10 checks).

| File | What it is |
| :--- | :--- |
| `r10_launch_kit.md` | r10 launch kit: positioning, one-liners, social posts, GitHub About & 20 topics, demo assets, release checklist |
| `r9_launch_kit.md` | r9 launch kit (kept for history) |
| `release_notes_v0.1.0-r8.md` | Bilingual release notes for v0.1.0-r8 (kept for history); r10 notes live in [`../release_notes/v0.1.0-r10.md`](../release_notes/v0.1.0-r10.md) |
| `github_about.md` | About description, homepage, 20 topics and the 3-step manual setup |
| `press_kit.md` | Press kit hub: quick facts, soundbites, assets, story angles |
| `press_release.md` | Bilingual press release (EN + ZH) for v0.1.0-r10 |
| `faq.md` / `faq.zh-CN.md` | Frequently asked questions for readers and search snippets |
| `share_links.md` | One-click pre-filled share links for X, LinkedIn, HN, Reddit, Telegram, 微博 and email |
| `outreach_playbook.md` | Teacher emails, blogger pitch, awesome-list PR drafts and syndication plan |
| `AITutorAir_press_kit.zip` | Downloadable bundle of press kit, bilingual blogs, cards, demo clip and logos |
| `launch_kit_en.md` | English launch copy: one-liner, pitches, Show HN, Product Hunt, X, Reddit, bios, fact-check |
| `launch_kit_zh.md` | Chinese launch copy: 小红书 / 知乎 / B 站 / 微博 and fact-check |
| `awesome_lists_and_pr_targets.md` | Curated targets, PR template, awesome-list entry, outreach order |
| `7_day_launch_plan.md` | Day-by-day plan with metrics and guardrails |
| `blog_01_local_first_tutor_under_500ms.md` / `.zh-CN.md` | Technical write-up (EN / 中文): how local first response is measured and kept under 500 ms |
| `blog_02_4k_any_angle_deskew.md` / `.zh-CN.md` | Technical write-up (EN / 中文): VLM rotation angle + local projection deskew |
| `good_first_issues.md` | Six ready-to-create contributor issues |
| `social_preview_1280x640.png` | GitHub social preview / Open Graph image, r10 (Pillow-built, no generative models) |
| `social_cards/card_wide_1600x900.png` | Wide share card for X / LinkedIn, r10 |
| `social_cards/card_square_1080.png` | Square share card, r10 |
| `social_cards/card_vertical_1242x1660_zh.png` | Vertical Chinese share card for 小红书 / 朋友圈, r10 |
| `demo_aitutorair_r10.gif` / `.mp4` | 43-second r10 walkthrough: standby + dual-line state flow, classroom loop, AI classmate, on-the-spot grading, `quiz_card`, 33 widgets, 324.9 ms reflex and compression |
| `demo_aitutorair_r7.gif` / `.mp4` | 22-second r7 walkthrough (kept for history) |
| `local_500ms_benchmark.json` | Raw local latency measurements + reproduce command |
| `camera_cpu_benchmark.json` | Camera preview/idle-load comparison |
| `perf_round8_before_after.json` | Round-8 performance before/after summary |
| `evidence/launch_assets_r10_build.json` | Provenance of the r10 generated visual assets (also `launch_assets_build.json` for r7) |

Regenerate the r10 visuals (screenshots via offscreen QWebEngine, then Pillow + OpenCV):

```bash
QT_QPA_PLATFORM=offscreen QTWEBENGINE_CHROMIUM_FLAGS=--disable-gpu .venv/bin/python tools/make_r10_screens.py
.venv/bin/python tools/build_launch_assets_r10.py
```

Reproduce the local latency benchmark:

```bash
.venv/bin/python tools/bench_local_500ms.py
```