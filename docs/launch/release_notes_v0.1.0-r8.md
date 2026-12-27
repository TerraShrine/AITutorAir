# AITutorAir v0.1.0-r8 — release notes

**27 December 2026 · English below / 中文见后半**

## English

**AITutorAir (ATA)** is an open-source, local-first AI tutor for macOS. Point a camera at your workbook: AITutorAir captures the page at up to 4K, straightens it, isolates the question and offers considered Socratic prompts — rather than handing over the solution. The project was founded by a mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai.

### Highlights

- **<500 ms local first response** — measured median **324.9 ms** on a four-core Intel i7 Mac (macOS 15.7.9) with a UGREEN FineCam 4K CM973. The measurement covers the local chain only: speech energy-gate activation 60.2 ms (60 ms audio window + processing) + 4K capture request/prefetch 264.6 ms + stage-status update 0.1 ms. The cloud or local LLM's first token is additional (2.5–6.4 s observed with a low-cost DeepSeek flash tier). Reproduce with `python tools/bench_local_500ms.py`; raw runs in `docs/launch/local_500ms_benchmark.json`.
- **4K capture, automatically straightened** — the camera selects its highest resolution and corrects any tilt, then crops the complete question upright for the right-hand card while keeping the full-resolution image.
- **Socratic guidance, not ready-made answers** — prompts meet the student at the edge of what they already know.
- **Local-first by design** — your key, your machine, your choice of model; on-device wake-word ASR and image processing stay local.
- **Performance hardening** — preview 2 fps / 800 px, idle 4K stream 0.5 fps, partial ASR disabled by default, 300 ms standby wake gate, newest-only final-ASR queue, OpenCV capped at 2 threads, 480 px skew working copy and 1800 px model upload cap. Before/after data: `docs/launch/perf_round8_before_after.json`.

### Feature checklist

- [x] Local first response benchmark documented and reproducible
- [x] 4K highest-resolution capture with automatic any-angle deskew
- [x] Complete question-block crop at full 4K for the display card
- [x] Socratic hints without revealing the answer by default
- [x] Local-first architecture with bring-your-own-key (DeepSeek / OpenAI-compatible)
- [x] Round-8 camera, ASR and local-vision performance improvements
- [x] British-English README, Chinese README, launch kit, press kit, FAQ and blog drafts
- [x] 1280×640 social preview and 22-second synthetic demo GIF/MP4
- [x] Issue and pull-request templates for contributors

### Upgrade notes

- Reopen AITutorAir after updating so the new `board.py` and CameraBridge arguments apply. Existing `.env.local`, keys and session history remain untouched.
- Optional: merge new tuning keys from `tutor/board_config.example.json` into `tutor/board_config.json`. Preview frame rate can be raised to 3–4 fps if preferred.
- macOS (Intel x86_64) is the tested platform; Windows and Linux packaging remain experimental.

### Downloadable media pack

- Press kit bundle: [`docs/launch/AITutorAir_press_kit.zip`](AITutorAir_press_kit.zip)
- 22-second demo: [`demo_aitutorair_r7.gif`](demo_aitutorair_r7.gif) · [`demo_aitutorair_r7.mp4`](demo_aitutorair_r7.mp4)
- Social preview: [`social_preview_1280x640.png`](social_preview_1280x640.png)
- Benchmark: [`local_500ms_benchmark.json`](local_500ms_benchmark.json)

---

## 中文

**AITutorAir（简称 ATA，中文名 AI 巡光伴学）** 是一款开源、本地优先的 macOS AI 家教：把摄像头对准作业本，它会在最高 4K 分辨率下抓拍、自动摆正并裁出完整题目，再用苏格拉底式提示引导学生自己想出下一步，而不是直接给出答案。项目由来自上海复旦大学附属中学（复旦附中）、热爱数学与计算机的高中生发起。

### 本版亮点

- **<500ms 本地首响** — 在四核 Intel i7 Mac（macOS 15.7.9）搭配 UGREEN FineCam 4K CM973 上实测中位 **324.9 ms**。测量口径仅覆盖本地链路：语音能量门激活 60.2 ms（60 ms 音频窗 + 处理）+ 4K 抓拍请求/预取 264.6 ms（语音起音即发出，与 ASR 并行）+ 阶段状态更新 0.1 ms。云端或本地 LLM 的首字时间另计（低成本 DeepSeek flash 档实测约 2.5–6.4 s）。可用 `python tools/bench_local_500ms.py` 复现，原始数据见 `docs/launch/local_500ms_benchmark.json`。
- **4K 抓拍，自动任意角度摆正** — 摄像头自动选择最高分辨率，自动校正倾斜，并在右侧题目卡保留完整、端正的 4K 题块。
- **苏格拉底式引导，不直接给答案** — 提示停留在学生“跳一跳够得着”的下一步。
- **本地优先/自带 Key** — 唤醒词与语音识别、图像处理留在本机；模型密钥由你保管，用 DeepSeek 或任意 OpenAI 兼容接口。
- **第 8 轮性能加固** — 预览 2fps / 800px、空闲 4K 抓拍 0.5fps、默认关闭 partial ASR、待命唤醒门 300ms、final ASR 只保留最新待识别段、OpenCV 限 2 线程、480px 角度估计、视觉上传长边 1800px；改前改后数据见 `docs/launch/perf_round8_before_after.json`。

### 功能清单

- [x] 可复现的 <500ms 本地首响基准与实测口径
- [x] 4K 自动最高分辨率抓拍 + 任意角度摆正
- [x] 右侧 4K 完整题块裁剪
- [x] 苏格拉底式提示，不默认直接给答案
- [x] 本地优先 + 自带模型密钥（DeepSeek / OpenAI 兼容）
- [x] 第 8 轮摄像头、ASR 与本地视觉性能优化
- [x] 英式英文 README、中文 README、launch kit、press kit、FAQ 与博客初稿
- [x] 1280×640 社交预览图、22 秒合成演示 GIF/MP4
- [x] 贡献者 issue / PR 模板

### 升级说明

- 更新后请关闭并重新打开 AITutorAir，让新的 `board.py` 与 CameraBridge 参数生效；原有 `.env.local`、模型密钥和会话记录不受影响。
- 可选：把 `tutor/board_config.example.json` 的新配置项合并到 `tutor/board_config.json`；如想更流畅的预览，可将 `camera_preview_fps` 调到 3–4。

### 可下载媒体包

- 媒体资料包：[`docs/launch/AITutorAir_press_kit.zip`](AITutorAir_press_kit.zip)
- 22 秒演示：[`demo_aitutorair_r7.gif`](demo_aitutorair_r7.gif) · [`demo_aitutorair_r7.mp4`](demo_aitutorair_r7.mp4)
- 社交预览图：[`social_preview_1280x640.png`](social_preview_1280x640.png)
- 基准数据：[`local_500ms_benchmark.json`](local_500ms_benchmark.json)
