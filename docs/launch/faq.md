# Frequently asked questions

## About AITutorAir

**What is AITutorAir?**  
AITutorAir (ATA, 中文名 **AI 巡光伴学**) is an open-source, local-first AI tutor for macOS. A camera reads a printed worksheet, the vision model returns the question region and its rotation angle, local computer vision straightens and crops the complete question, and an interactive whiteboard coaches the pupil with Socratic hints.

**Who is it for?**  
Secondary-school pupils, parents and teachers working from printed worksheets, and independent learners or developers interested in a local-first AI tutoring architecture. It currently covers mathematics, physics and chemistry.

**Is AITutorAir free?**  
Yes. The source code is released under Apache-2.0. You bring your own model key; if you use a cloud provider such as DeepSeek, that provider bills you directly for model calls. There is no subscription or account system.

**Is AITutorAir a finished product?**  
It is an early public release (`v0.1.0-r8`), tested primarily on macOS with an Intel Mac. Windows and Linux support is on the roadmap.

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

**Does it handle severe perspective?**  
Rotation and axis-aligned cropping handle ordinary tilts. Strong perspective from a steep side angle is not fully corrected yet; a four-point perspective warp is planned.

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