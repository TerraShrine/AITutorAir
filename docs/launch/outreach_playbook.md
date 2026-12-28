# Outreach playbook — ready-to-send pitches and submissions

All copy below is written for AITutorAir `v0.1.0-r11`. Keep one rule everywhere: describe it as a **local first response** (324.9 ms median) and state clearly that the cloud model’s first token is additional (2.5–6.4 s observed). Do not mass-post identical text; adapt the opening line to each community and follow its self-promotion rules.

## 1. Awesome-list submissions (open one PR per list)

Check the target’s CONTRIBUTING file and entry format before submitting. If the list requires an issue first, open an issue with the same wording. Keep the diff to one entry in the right alphabetical position.

### alexanderop/awesome-local-first

**PR title:** Add AITutorAir — local-first AI tutor for macOS

**Entry suggestion (match the list’s category naming):**

```markdown
- [AITutorAir](https://github.com/TerraShrine/AITutorAir) - Local-first AI tutor for macOS: 4K camera reads a worksheet at any angle, straightens and crops the question, then coaches with Socratic hints on an interactive whiteboard. On-device wake-word ASR, BYOK with DeepSeek or OpenAI-compatible models, Apache-2.0.
```

**PR description:**

```markdown
AITutorAir is an open-source, local-first AI tutor for macOS. Camera capture, projection-based deskew, wake-word ASR and session history stay on the machine; only the frame or text the user sends reaches the model endpoint they configure.

- Repo: https://github.com/TerraShrine/AITutorAir
- Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11
- Local first response: 324.9 ms median on a four-core Intel i7 Mac; cloud model first token is additional.
- Licence: Apache-2.0
```

### lusfern/awesome-education

**PR title:** Add AITutorAir — open-source Socratic tutor with 4K worksheet reading

**Entry suggestion:**

```markdown
- [AITutorAir](https://github.com/TerraShrine/AITutorAir) - Open-source AI tutor for macOS that reads printed worksheets through a 4K camera, straightens any tilt, crops the complete question, and coaches mathematics, physics and chemistry with Socratic hints on an interactive whiteboard. Apache-2.0.
```

**PR description:** use the short description above, plus the repo and release links and a note that screenshots/demo use a self-written synthetic worksheet.

### kba/awesome-ocr

Only submit if the list accepts end-user pipelines as well as libraries. Frame the entry around the deskew/capture pipeline rather than tutoring.

**PR title:** Add AITutorAir — model-angle + local projection deskew for 4K worksheets

**Entry suggestion:**

```markdown
- [AITutorAir](https://github.com/TerraShrine/AITutorAir) - 4K worksheet capture and any-angle deskew: a vision model returns a continuous rotation angle and question region, local projection refinement fuses the angle, and the full question block is cropped upright. Apache-2.0, Python/OpenCV.
```

**PR description:**

```markdown
AITutorAir’s capture pipeline asks a vision-language model for the question region and a continuous angle (`【角度】θ`), then fuses it with a local projection estimator. For large turns it rotates the page by the model angle first and estimates residual tilt locally, covering 0–360°. The block-expansion step keeps multi-line stems intact.

Technical write-up: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/blog_02_4k_any_angle_deskew.md

- Repo: https://github.com/TerraShrine/AITutorAir
- Licence: Apache-2.0
```

## 2. Teacher / tutor outreach email

**Subject:** Free open-source 4K worksheet reader with Socratic hints — classroom feedback welcome

Hi [Name],

I am a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai. I built an open-source Mac tool called AITutorAir and would value a teacher’s view on whether it is useful for real worksheets.

Put a printed page under a 4K webcam and AITutorAir straightens any tilt, crops the complete question into a side card, and opens an interactive whiteboard that gives staged hints instead of the finished answer. The local wake, 4K capture and stage display respond in a 324.9 ms median; the cloud model’s reply is additional (roughly 2.5–6.4 s with a low-cost model tier).

It is free and Apache-2.0, with a ~44-second demo here: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11

If it looks relevant, I would be grateful for one piece of blunt feedback: what would break on the worksheets your pupils actually use? No promotion needed — a short reply or a GitHub issue is enough.

Kind regards,
[Name]
Fudan University High School (Fudan Affiliated High School), Shanghai
https://github.com/TerraShrine/AITutorAir

## 3. Blogger / newsletter pitch

**Subject:** Story idea: an open-source AI tutor that reacts locally in 324.9 ms

Hi [Name],

I noticed you cover [local-first software / AI in education / computer vision]. AITutorAir may fit your readers: it is an open-source macOS AI tutor that reads a worksheet through a 4K camera, asks a vision model for a continuous rotation angle, then fuses it with local projection deskew and crops the whole question. The local wake-gate, capture request and status update measured a 324.9 ms median on a four-core Intel i7; the cloud model runs separately.

Two technical write-ups with data you can quote:
- Local first response under 500 ms: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/blog_01_local_first_tutor_under_500ms.md
- Any-angle deskew: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/blog_02_4k_any_angle_deskew.md

Repo and demo clip: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11

Happy to answer technical questions or provide a synthetic demo clip.

[Name]

## 4. Syndication plan (write once, publish with canonical links)

| Platform | Piece | Notes |
| :--- | :--- | :--- |
| Dev.to / Medium | `blog_01_local_first_tutor_under_500ms.md` | Add canonical link to the GitHub blog file; keep the 500 ms caveat in the subtitle. |
| 知乎 | `blog_01_local_first_tutor_under_500ms.zh-CN.md` | Add the 4K wide screenshot and 15° deskew crop. |
| 掘金 / 少数派 | `blog_02_4k_any_angle_deskew.zh-CN.md` | Lead with the model-angle + projection diagram explanation. |
| B 站 | `demo_aitutorair_r11.mp4` | Title from `launch_kit_zh.md`; pin a comment with repo and release links. |
| 小红书 | `social_cards_r11/card_vertical_1242x1660_zh.png` + demo GIF | Use the parent-facing copy in `launch_kit_zh.md`. |
| LinkedIn / X | `social_cards_r11/card_wide_1600x900.png` and `card_square_1080.png` | Use the five-post thread in `launch_kit_en.md`. |
| Hacker News | Show HN draft in `launch_kit_en.md` | Post Tuesday–Wednesday morning US Eastern; reply to benchmark questions with the JSON. |

## 5. Feedback loop

- Reply to every substantive comment within 24 hours; link the benchmark JSON when someone questions latency.
- Turn recurring questions into README/FAQ updates and label them `question` or `enhancement`.
- Before each new share, run `curl -s https://raw.githubusercontent.com/TerraShrine/AITutorAir/main/README.md | grep -E "324\.9|60\.2|264\.6"` to confirm the public numbers are current.

## 6. Assets

- Social preview (1280×640): [`social_preview_r11_1280x640.png`](social_preview_r11_1280x640.png)
- Wide card (1600×900): [`social_cards_r11/card_wide_1600x900.png`](social_cards_r11/card_wide_1600x900.png)
- Square card (1080×1080): [`social_cards_r11/card_square_1080.png`](social_cards_r11/card_square_1080.png)
- Vertical Chinese card (1242×1660): [`social_cards_r11/card_vertical_1242x1660_zh.png`](social_cards_r11/card_vertical_1242x1660_zh.png)
- Demo clip: [`demo_aitutorair_r11.mp4`](demo_aitutorair_r11.mp4) / [`demo_aitutorair_r11.gif`](demo_aitutorair_r11.gif)