# AITutorAir launch assets

Everything here is derived from the real AITutorAir r7 app and self-written synthetic demo paper. The 324.9 ms figure is the **local first response** (wake-gate + 4K capture request + stage-status update); cloud model generation is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier).

| File | What it is |
| :--- | :--- |
| `launch_kit_en.md` | English launch copy: one-liner, pitches, Show HN, Product Hunt, X, Reddit, bios, fact-check |
| `launch_kit_zh.md` | Chinese launch copy: 小红书 / 知乎 / B 站 / 微博 and fact-check |
| `awesome_lists_and_pr_targets.md` | Curated targets, PR template, awesome-list entry, outreach order |
| `7_day_launch_plan.md` | Day-by-day plan with metrics and guardrails |
| `blog_01_local_first_tutor_under_500ms.md` | Technical write-up: how local first response is measured and kept under 500 ms |
| `blog_02_4k_any_angle_deskew.md` | Technical write-up: VLM rotation angle + local projection deskew |
| `good_first_issues.md` | Six ready-to-create contributor issues |
| `social_preview_1280x640.png` | GitHub social preview / Open Graph image (Pillow-built, no generative models) |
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