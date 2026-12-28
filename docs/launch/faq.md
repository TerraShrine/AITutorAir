# Frequently asked questions

## About AITutorAir

**What is AITutorAir?**  
AITutorAir (ATA, 中文名 **AI 巡光伴学**) is an open-source, local-first, always-on AI companion tutor for macOS. Between questions it keeps a silent standby; the moment the pupil speaks (wake word or hotkey), a camera reads the printed worksheet, the vision model returns the question region and its rotation angle, local computer vision straightens and crops the complete question, and an interactive whiteboard coaches the pupil with Socratic hints. It runs a classroom loop — teach → ask → practise → grade — with on-the-spot grading and error cause, an optional AI classmate line, inspectable learner memory and 33 offline interactive widgets. Since r11 the single-question crop is clustered and quality-checked, the board is preserved across turns, a pre-think warm path reuses standby frames, and a nine-size UI gate blocks the release on any failure.

**Who is it for?**  
Secondary-school pupils, parents and teachers working from printed worksheets, and independent learners or developers interested in a local-first AI tutoring architecture. It covers mathematics, physics, chemistry, Chinese and English.

**Is AITutorAir free?**  
Yes. The source code is released under Apache-2.0. You bring your own model key; if you use a cloud provider such as DeepSeek, that provider bills you directly for model calls. There is no subscription or account system.

**Is AITutorAir a finished product?**  
It is an early public release (`v0.1.0-r11`, App bundle 2.8.0 / build 28), tested primarily on macOS with an Intel Mac. Windows and Linux support is on the roadmap.

## Speed and the sub-500 ms claim

**What exactly is measured in “local first response under 500 ms”?**  
The local path before any cloud call: speech energy-gate activation (60 ms audio window plus processing), the 4K capture request (issued at speech onset and overlapped with speech recognition), and the on-screen stage-status update. On a four-core Intel i7 Mac with a UGREEN FineCam 4K CM973, the median is **324.9 ms**.

**Does the model finish answering in 500 ms?**  
No. The cloud model’s first token is additional: roughly 2.5–6.4 s in live tests with a low-cost DeepSeek flash tier, depending on prompt length and network. AITutorAir makes the room react immediately while the reasoning request runs separately.

**How can I reproduce the benchmark?**  
Run `.venv/bin/python tools/bench_local_500ms.py`. Raw figures, machine details and the command are recorded in [`local_500ms_benchmark.json`](local_500ms_benchmark.json).

## Camera, deskew and worksheets

**How does the camera capture work?**  
A local camera bridge streams 4K frames. A motion gate decides when a frame is worth reading, and the app requests a fresh 4K frame at speech onset so capture overlaps recognition. Only the selected frame or text is sent to the model you configure.

**What does “any-angle deskew” mean?**  
The vision model returns a continuous rotation angle (`【角度】θ`, −180° to 180°) together with the question region. Local projection refinement fuses with the model angle for small tilts; for large turns it rotates the page by the model angle first and estimates the residual locally, covering 0–360° including sideways and upside-down pages. The full question block is then cropped upright.

**Does it cut off multi-line questions?**  
The block-expansion step merges all text lines overlapping the model box, then absorbs adjacent continuation lines. Simulated pages at 0°, 15°, 35°, 45°, 90°, 135°, 180° and 270° kept all seven lines of a multi-line stem intact.

**What if the question region looks uncertain?**
The r11 region tracker clusters line blocks into a single question and rejects blank, occluded, whole-page, merged multi-question and near-square regions. It then falls back to the last good crop, retries, or degrades to an honest blank state; the badge reports that real state instead of claiming a complete block was located.

**Does the whiteboard clear between questions?**
No. Since r11, answer blocks append with a divider; previous answers, follow-ups and widgets stay on the board until the session ends or the pupil clears it manually. Loading placeholders and error messages never wipe the existing board.

**Does it handle severe perspective?**  
Rotation and axis-aligned cropping handle ordinary tilts. Strong perspective from a steep side angle is not fully corrected yet; a four-point perspective warp is planned.

## Classroom loop, grading and learner memory

**What is the classroom loop?**  
A local, deterministic state machine (r10) that reads the pupil’s sentence and sets the role of the turn: teach + ask (one small hint closed by a short question), grade on the spot (say “I have finished”), practise (one same-topic variant in a `quiz_card`, marked locally on tap) or review (restate the key idea, then one transfer question).

**Does it give the final answer when marking my work?**  
No. The grade turn returns 【批改】 (right / wrong / partly right / one step short), 【错因】 (concept / method / calculation / misread / expression) and 【下一步】 (one concrete next move). The key step is re-computed first and the final answer stays hidden.

**What is the AI classmate?**  
An optional single line `【同学·小π】` (≤40 characters) on teach and review turns: a plausible peer misconception for the pupil to judge. It never appears on grading or practise turns and can be switched off in the config.

**Where is learner memory stored?**  
In plain local files: `learner_l1.jsonl` (episode log), `learner_l2.json` (per-topic mastery facts with evidence ids) and `learner_l3.json` (profile with weak topics, error-type counts and due reviews). The spaced-review table is 1 / 2 / 4 / 7 / 15 / 30 days, or 12 hours after a slip. No vector database, no account, no cloud.

**What is the pre-think warm path?**
In standby, standby frames are kept and 2–4 ideas, hints and drafts are pre-generated by question number. When a question matches, the worker reuses the cached frame and skips the cold capture; frame source and timing are logged per request. In the offline harness, the warm path reaches the first hint in 2.2 ms; first token is 968.0 ms warm versus 1425.0 ms cold (457.0 ms lead). Absolute first-token figures include a fixed worker-thread startup constant; real-model end-to-end first response awaits real-device measurement.

**What is the UI self-check gate?**
`tools/r11_ui_gate.py` drives the real packaged app offscreen across nine window sizes, running geometry assertions and pixel probes on control placement, clipping and visible ink. Any failure blocks the release. r11 passed: GATE RESULT PASS (21 groups, 0 fails); the three external screenshots also scan PASS (3).

**Is AITutorAir related to OpenMAIC or DeepTutor?**  
No. The classroom-loop and learner-memory ideas were compared against their public designs, but AITutorAir is an independent implementation, contains no code from OpenMAIC (THU-MAIC) or DeepTutor (HKUDS), and is not affiliated with or endorsed by either.

## Models, local data and platforms

**Which models can I use?**  
DeepSeek or any OpenAI-compatible `/v1/chat/completions` endpoint. Add your key to a gitignored `.env.local` or enter it in the app settings. On-device wake-word ASR uses SenseVoiceSmall + Silero VAD locally.

**What stays on my machine?**  
Application data, session history, wake-word speech recognition and image processing stay local. The app sends only the frame or text you choose to send to your configured model provider.

**Does it include textbooks?**  
No. The public repository does not redistribute third-party textbook excerpts. You can build a local knowledge base from material you are licensed to use; see [`knowledge/README.md`](../../knowledge/README.md).

**Which platforms are supported?**  
macOS is the tested platform (Intel x86_64, Python 3.11+, PySide6). The codebase is Python-based; Windows and Linux packaging is planned but not yet released.

**How can I contribute or report a problem?**  
Open an issue on [GitHub](https://github.com/TerraShrine/AITutorAir/issues) with your OS, camera model, steps to reproduce and a synthetic or non-personal sample if possible. See [`CONTRIBUTING.md`](../../CONTRIBUTING.md) and the good-first-issue list in [`good_first_issues.md`](good_first_issues.md).

---

*AITutorAir is Apache-2.0 open source: https://github.com/TerraShrine/AITutorAir*