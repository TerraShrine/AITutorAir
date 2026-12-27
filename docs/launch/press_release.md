# Press release — AITutorAir v0.1.0-r8

**For immediate release · Shanghai · 27 December 2026**

## Student-founded open-source project launches AITutorAir, a local-first AI tutor that reads worksheets at 4K and responds in under half a second

**SHANGHAI —** AITutorAir (ATA, 中文名 **AI 巡光伴学**), an open-source, local-first AI tutor for macOS, is now publicly available with release `v0.1.0-r8`. Founded by an independent student mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai, the project turns a Mac and a 4K webcam into a notebook-reading tutor that straightens any tilted worksheet, crops the complete question, and coaches pupils through Socratic hints on an interactive whiteboard.

### A local first response in 324.9 milliseconds

Most AI study tools wait for a remote server before anything appears on screen. AITutorAir changes the order: its local pipeline wakes on speech, issues a 4K capture request and advances the on-screen stage display **before** any network call is made. On a four-core Intel i7 Mac (macOS 15.7.9) with a UGREEN FineCam 4K CM973, the measured median local first response is **324.9 ms** — comfortably under half a second. Cloud model generation is additional (roughly 2.5–6.4 s for the first token in live tests with a low-cost DeepSeek flash tier).

### Any-angle deskew and complete question capture

The vision model is asked for two outputs: the question region and a continuous rotation angle (`【角度】θ`). A local projection estimator refines and fuses the angle; for large turns the page is rotated by the model angle first and the residual tilt is estimated locally, covering 0–360° including sideways and upside-down pages. The full question block is then cropped upright into the right-hand card. In simulation, pages from 0° to 270° kept all seven lines of a multi-line question intact, with angle error within 0.2° on clean 4K pages and within 0.8° under ±3° model-angle noise.

### Socratic coaching, not answer-giving

The left side of the window is a full-width interactive whiteboard. Instead of printing a finished answer, the tutor offers staged hints and prompts the pupil to consider the next step. Offline widgets draw function graphs, plane and solid geometry, circuits, chemistry apparatus and the periodic table. Wake-word speech recognition runs on device (SenseVoiceSmall + Silero VAD), and users bring their own DeepSeek or OpenAI-compatible model key.

### Open source and availability

AITutorAir is released under the Apache-2.0 licence. Source code, release notes, screenshots, a 22-second demo clip and a reproducible local-latency benchmark are available on GitHub:

- Repository: https://github.com/TerraShrine/AITutorAir
- Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r8
- Benchmark: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/local_500ms_benchmark.json

The project is tested primarily on macOS (Intel x86_64); Windows and Linux packaging is on the roadmap. Contributions and classroom feedback are welcome through GitHub issues.

### About AITutorAir

AITutorAir began as a personal revision tool and is published openly so that other pupils, parents, teachers and independent learners can run it on their own hardware with their own model key. It takes inspiration from the idea of fast, companion-style AI tutoring but contains no code from any Skydive or Skydive-style project.

**Media contact:** open an issue at https://github.com/TerraShrine/AITutorAir/issues

---

## 中文新闻稿

**即时发布 · 上海 · 2026 年 12 月 27 日**

### 复旦附中学生发起开源项目 AITutorAir：本地优先 AI 家教，4K 读题、半秒内响应

**上海讯** —— 开源、本地优先的 macOS AI 家教 **AITutorAir（简称 ATA，中文名 AI 巡光伴学）** 正式公开发布 `v0.1.0-r8`。项目由就读于上海复旦大学附属中学（复旦附中）的一位热爱数学的学生独立发起，把 Mac 与 4K 摄像头变成一本会读题的作业本：任意倾斜的题纸自动摆正，完整题干裁进右侧题目卡，互动白板再用苏格拉底式提示陪学生自己把题想明白。

**本地首响 324.9 毫秒。** 多数 AI 学习工具要等远端服务器返回，界面才开始变化。AITutorAir 换了顺序：本地管线先被语音唤醒、发出 4K 抓拍请求并更新阶段状态，**然后**才调用云端模型。在一台四核 Intel i7 Mac（macOS 15.7.9）配 UGREEN FineCam 4K CM973 上，实测本地首响中位数 **324.9 毫秒**，稳定低于半秒。云端模型生成另计：使用低价 DeepSeek flash 档位实测首 token 约 2.5–6.4 秒。

**任意角度摆正，完整题干不切字。** 视觉模型同时返回题目区域与连续旋转角度 `【角度】θ`；本地投影估计做精修融合，大角度时先按模型角度转正再估残余倾斜，覆盖 0–360°，横躺、倒置都能处理。仿真中 0° 到 270° 的页面都完整保留七行题干；干净 4K 页角度误差不超过 0.2°，叠加 ±3° 模型角度噪声时误差不超过 0.8°。

**只给分步提示，不直接塞答案。** 窗口左侧是一整块全宽互动白板。老师端不直接打印答案，而是分阶段给提示、引导学生想下一步。离线组件可画函数图像、平面与立体几何、电路、化学实验装置和元素周期表。唤醒词语音识别在设备端完成（SenseVoiceSmall + Silero VAD），模型密钥由用户自带 DeepSeek 或其他 OpenAI 兼容服务。

**Apache-2.0 开源。** 源码、发布说明、截图、22 秒演示视频与可复现的本地延迟基准都在 GitHub：

- 仓库：https://github.com/TerraShrine/AITutorAir
- 发布页：https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r8
- 基准数据：https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/local_500ms_benchmark.json

项目主要在 macOS（Intel x86_64）验证，Windows / Linux 打包已列入路线图，欢迎通过 GitHub Issues 提交建议与课堂反馈。

**媒体联系：** https://github.com/TerraShrine/AITutorAir/issues