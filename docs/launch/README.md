# AITutorAir launch assets

Everything here is derived from the real AITutorAir r8 app and self-written synthetic demo paper. The 324.9 ms figure is the **local first response** (wake-gate + 4K capture request + stage-status update); cloud model generation is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier).

| File | What it is |
| :--- | :--- |
| `release_notes_v0.1.0-r8.md` | Bilingual release notes for v0.1.0-r8 (highlights, feature checklist, upgrade notes, media pack) |
| `press_kit.md` | Press kit hub: quick facts, soundbites, assets, story angles |
| `press_release.md` | Bilingual press release (EN + ZH) |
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
| `social_preview_1280x640.png` | GitHub social preview / Open Graph image (Pillow-built, no generative models) |
| `social_cards/card_wide_1600x900.png` | Wide share card for X / LinkedIn |
| `social_cards/card_square_1080.png` | Square share card |
| `social_cards/card_vertical_1242x1660_zh.png` | Vertical Chinese share card for 小红书 / 朋友圈 |
| `demo_aitutorair_r7.gif` / `.mp4` | 22-second walkthrough built from real r7 screenshots |
| `local_500ms_benchmark.json` | Raw local latency measurements + reproduce command |
| `camera_cpu_benchmark.json` | Camera preview/idle-load comparison |
| `perf_round8_before_after.json` | Round-8 performance before/after summary |
| `evidence/launch_assets_build.json` | Provenance of the generated visual assets |

Regenerate the visuals:

```bash
.venv/bin/python tools/build_launch_assets.py
```

Reproduce the local latency benchmark:

```bash
.venv/bin/python tools/bench_local_500ms.py
```