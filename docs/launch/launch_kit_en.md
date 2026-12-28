# AITutorAir — launch kit (English)

> **r11 note (29 Dec 2026).** The current release is `v0.1.0-r11` (App bundle 2.8.0,
> build 28). On top of the always-on standby companion and classroom loop described
> below, r11 makes the single-question crop stable (line-block clustering, quality
> gates, truthful fallback badge), keeps the whiteboard across every turn, reuses a
> standby frame on the pre-think warm path, and adds a nine-size release-blocking UI
> gate. Latest one-liners, posts and GitHub About/topics:
> [`r11_launch_kit.md`](r11_launch_kit.md). Demo (~44 s):
> [`demo_aitutorair_r11.mp4`](demo_aitutorair_r11.mp4).

## One-liner

AITutorAir is an open-source, local-first AI tutor for the Mac: a 4K camera reads your workbook at any angle, straightens the question into the right-hand card, and guides you towards the answer on an interactive whiteboard — with a local first response under 500 ms.

## 50-word pitch

Point a 4K webcam at a worksheet. AITutorAir asks the vision model for the question region **and its rotation angle**, straightens it locally, and opens a Socratic whiteboard instead of a finished answer. Local wake-gate → capture → status updates take a measured 324.9 ms median; bring your own DeepSeek or OpenAI-compatible key.

## 150-word pitch

Most AI homework tools start with a chat box and a finished answer. AITutorAir starts with a camera. Put a worksheet under a 4K webcam and the app returns the question’s rotation angle from the vision model, fuses it with a local projection estimate, and crops the complete, upright question into the card at the top of the right-hand rail. The pupil then works through the problem on a full-width interactive whiteboard, with staged Socratic hints, function graphs, geometry, circuits and chemistry apparatus.

It is local-first: wake-word speech recognition, session memory and image processing stay on the Mac; only the frame or text you choose to send reaches the cloud model. On a four-core Intel i7 Mac the local first response — wake-gate, 4K capture request and stage display — measured **324.9 ms** median, comfortably under half a second. Full model generation is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier).

AITutorAir is an independent open-source project founded by a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai.

## Show HN draft

**Title:** Show HN: AITutorAir – a local-first AI tutor that reads your workbook at 4K

**Body:** I built AITutorAir because a chat window is a poor tutor: it waits for a remote server and tends to hand over the answer. AITutorAir watches a worksheet through a 4K webcam, asks the vision model for both the question region and its rotation angle, refines that angle locally, straightens the page and crops the whole question into a right-hand card. The pupil reasons through it on a whiteboard with Socratic hints.

Two things I cared about:
- **Local responsiveness.** The wake-gate, 4K capture request and stage display complete in a measured 324.9 ms median on a four-core Intel i7 Mac. That is the local first response; the cloud model’s first token adds 2.5–6.4 s in my tests with a cheap DeepSeek tier.
- **Any-angle deskew.** The model returns `【角度】θ`; a local projection estimator fuses it and crops the full block, rather than guessing 90° steps.

Everything runs from Python + PySide6. Wake word and speech recognition are on-device (SenseVoiceSmall + Silero VAD); you bring your own OpenAI-compatible key. Source and release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11

I would value feedback on the deskew pipeline, the local latency benchmark, and what would make it useful for a real classroom or revision session.

## Product Hunt draft

**Tagline:** A local-first AI tutor with a 4K eye and a sub-500 ms reflex

**Description:** AITutorAir turns a Mac and a 4K webcam into a notebook-reading tutor. It reads a worksheet, asks the vision model for the question’s angle, straightens and crops the full question, and coaches through a Socratic interactive whiteboard. Local wake, capture and status respond in a measured 324.9 ms median; bring your own DeepSeek or OpenAI-compatible key.

**First comment:** Hi PH — I’m a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai. I built AITutorAir as a revision tool for myself: something that reads the page properly, doesn’t lose half a question to a bad crop, keeps the history on the board, and does not simply print the answer. The local pipeline responds in about 324.9 ms median before the cloud is involved; the model itself is extra. The code is Apache-2.0 and the r11 release is live on GitHub. Feedback very welcome.

## X / Mastodon thread

1. Meet AITutorAir (ATA): an open-source, local-first AI tutor that reads your workbook through a 4K camera and guides you Socratically on an interactive whiteboard. Local first response: 324.9 ms median. https://github.com/TerraShrine/AITutorAir
2. The vision model is asked for two things: the question region **and its rotation angle** (`【角度】θ`). A local projection estimator fuses the angle, then the 4K frame is straightened and the complete question is cropped into the right-hand card — no clipped lines, no tilted text.
3. Why “under 500 ms” matters: a chat window makes you wait for the network before anything happens. AITutorAir’s wake-gate, 4K capture request and stage display react locally in 324.9 ms median. The cloud model’s first token is extra (2.5–6.4 s observed with a cheap DeepSeek tier).
4. Local-first by design: wake-word ASR, session memory and image processing stay on your Mac. You choose which frame or text reaches DeepSeek or any OpenAI-compatible model. Bring your own key, no subscription.
5. Founded by a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School), Shanghai. Apache-2.0. If you teach, parent or revise, try the r11 release and tell me what breaks: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r11

## Reddit draft (r/edtech, r/selfhosted, r/LocalLLaMA — adapt rules per community)

**Title:** I built a local-first AI tutor that reads a workbook with a 4K camera and deskews any tilt

I wanted a revision tool that starts from the page in front of me, not another chat box. AITutorAir uses a 4K webcam to capture a worksheet; the vision model returns the question region plus a rotation angle, local projection logic refines that angle, and the full question is cropped upright into the right-hand card. The pupil works on a full-width whiteboard with Socratic hints rather than a finished answer.

Measured on a four-core Intel i7 Mac: wake-gate + 4K capture request + stage display = **324.9 ms median** local first response. Cloud generation is additional (2.5–6.4 s with a DeepSeek flash tier). Wake-word ASR and session data stay local; you supply your own OpenAI-compatible key.

Apache-2.0, macOS first (Intel tested), source and r11 release here: https://github.com/TerraShrine/AITutorAir — I’d especially like feedback on the deskew pipeline and what a teacher would need next. (Mods: not a paid product, no sign-up.)

## Short social bios

- **English:** Open-source, local-first AI tutor. 4K camera reads your workbook at any angle, stable single-question crop, Socratic whiteboard kept across turns, pre-think warm path, 324.9 ms local first response. Founded at Fudan University High School (Fudan Affiliated High School), Shanghai. Apache-2.0.
- **中文：** 开源、本地优先的 AI 家教。4K 摄像头任意角度读题并摆正，苏格拉底式互动白板，本地首响中位 324.9 毫秒。由上海复旦附中一位热爱数学的学生发起。Apache-2.0。

## Fact-check before posting

- Local first response 324.9 ms median = speech energy-gate activation (60.2 ms: 60 ms audio window + processing) + 4K capture request (264.6 ms, issued at speech onset and overlapped with ASR) + stage-status update (0.1 ms), 4-core Intel i7 Mac, UGREEN FineCam 4K CM973. Source: `docs/launch/local_500ms_benchmark.json`.
- Cloud model first token is extra; measured 2.5–6.4 s in earlier live tests with a low-cost DeepSeek tier. Do not claim the full answer is generated in 500 ms.
- Any-angle deskew: model returns `【角度】θ`, fused with local projection refinement; simulated 4K pages at 0°/5°/15°/20°/25°/−12°/35°/45°/60°/90°/135°/180°/270° had at most 0.2° error, and multi-line blocks stay whole at every angle, and real tilted paper is handled by local refinement plus a complete block crop.
- r11 crop: line-block clustering; rejects blank (ink < 0.0025), occlusion (dark ratio > 0.25 or largest dark block > 0.12), whole-page (b/w or b/h > 0.92), merged multi-question (b/h > 0.72) and near-square (0.85–1.18) regions; states `ok / fallback_last / retry / occluded / skewed / blank / no_block`, 20 s TTL.
- r11 pre-think harness (offline, median of 3 warm / 3 cold): ask → first hint 2.2 ms warm; capture wait 0 selections / 0.0 ms warm vs 1 selection / ≈362.9 ms cold (763.0 ms total); first token 968.0 ms warm vs 1425.0 ms cold, lead 457.0 ms. First-token absolute figures include a fixed worker-thread startup constant; real-model end-to-end first response awaits real-device measurement.
- r11 UI gate: nine offscreen window sizes, geometry assertions and pixel probes; GATE RESULT PASS (21 groups, 0 fails); `--scan` PASS (3 screenshots). Report: `docs/launch/evidence/r11_ui_gate_report.json`.
- Author: a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School), Shanghai.