# Press release — AITutorAir v0.1.0-r10

**For immediate release · Shanghai · 28 December 2026**

## Student-founded open-source project launches AITutorAir r10, a local-first AI tutor that stays on silent standby, teaches, asks, sets practice and grades on the spot

**SHANGHAI —** AITutorAir (ATA, 中文名 **AI 巡光伴学**), an open-source, local-first AI tutor for macOS, is now publicly available with release `v0.1.0-r10`. Founded by an independent student mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai, the project turns a Mac and a 4K webcam into an always-on companion tutor: it keeps a silent standby over the workbook, learns ahead of time, and the moment the pupil calls it — by wake word or by hotkey — straightens any tilted worksheet, crops the complete question, coaches with Socratic hints on an interactive whiteboard, and then walks the pupil round a complete lesson loop.

### Always-on standby, with a local reflex of 324.9 milliseconds

Most AI study tools wait for a message, and then wait again for a remote server. AITutorAir changes the order. Between questions it keeps a **silent standby**: a local energy gate, VAD and wake-word check run on the machine, and nothing leaves it until the pupil speaks. The local pipeline wakes on speech, issues a 4K capture request and advances the on-screen stage display **before** any network call is made. On a four-core Intel i7 Mac (macOS 15.7.9) with a UGREEN FineCam 4K CM973, the measured median local first response is **324.9 ms** — comfortably under half a second. Cloud model generation is additional (roughly 1–2 s to first token with DeepSeek in the r10 checks; up to about 2.5–6.4 s observed on a low-cost flash tier).

The on-board **dual-line state machine** draws both lines as ten vector-icon nodes — foreground (standby, listening, recognising, solving, whiteboard, done) and background (watching silently, idea prepared), plus paused and error. Each transition carries a real latency in milliseconds computed from engine event timestamps, shown as latest and mean with a brief highlight and an afterglow.

### Classroom loop: teach → ask → practise → grade

A quiet one-to-one companion still runs a full lesson. r10 adds a local, deterministic classroom loop that reads the pupil's sentence and sets the role of the turn:

- **Teach + ask** — one small hint, closed by a short answerable question.
- **Grade on the spot** — the pupil says they have finished; the board returns 【批改】 (right, wrong, partly right or one step short), 【错因】 (concept, method, calculation, misread or expression) and 【下一步】 (one concrete next move). The key step is re-computed first, and the final answer is never revealed.
- **Practise** — one same-topic variant inside a `quiz_card` widget, marked locally the moment an option is tapped: red/green colouring, explanation, next question.
- **Review** — the pupil restates the key idea and answers one transfer question.
- **AI classmate** — in teach and review turns the board may add one optional line, 【同学·小π】, a plausible peer misconception for the pupil to judge.
- **Learner memory** — an inspectable local record: L1 episode log, L2 per-topic mastery facts with evidence ids, and an L3 profile, with a simplified spaced-review table (1 / 2 / 4 / 7 / 15 / 30 days; 12 hours after a slip). Everything is plain local files.

In a ten-scenario synthetic A/B check against the r9 prompt, the r10 classroom loop turned on-the-spot grading from 0/6 to 6/6, cut unrelated widgets on grading turns from 4/6 to 0/6, never leaked the answer (0/6), reduced median latency from 2.35 s to 1.53 s and output tokens from 211 to 132.

### Any-angle deskew and lighter 4K upload

The vision model is asked for two outputs: the question region and a continuous rotation angle (`【角度】θ`). A local projection estimator refines and fuses the angle; for large turns the page is rotated by the model angle first and the residual tilt is estimated locally, covering 0–360° including sideways and upside-down pages. The full question block is then cropped upright into the right-hand card.

The model vision input is now capped at 1440 px on the long side at JPEG quality 82 (previously 1800 px / q88): bytes −48 %, vision tokens −36 %, SSIM 0.984, ink recall 0.995, while the local display crop keeps the full-resolution frame. Both values can be rolled back in the config.

### 33 offline interactive widgets and early-stop speech recognition

The board carries **33** offline interactive widgets across mathematics, physics, chemistry, Chinese and English — functions, unit circle, 3D geometry, projectile motion, optics, waves, collision, atomic structure, equilibrium, electrochemistry, titration, poetry timeline, English tense and role-play dialogue, and the new 33rd, `quiz_card`. All are pure Canvas 2D or DOM, with no CDN. Wake-word speech recognition runs on device (SenseVoiceSmall + Silero VAD) with early snapshot transcription (a first transcription after a 350 ms pause; endpoint hangover shortened from 1400 to 600 ms when the intent is complete), and eight hotkeys are selectable — hold to listen, release to sleep.

### Open source and availability

AITutorAir is released under the Apache-2.0 licence. Source code, release notes, screenshots, a 43-second demo clip and a reproducible local-latency benchmark are available on GitHub:

- Repository: https://github.com/TerraShrine/AITutorAir
- Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r10
- Demo: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/demo_aitutorair_r10.mp4
- Benchmark: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/local_500ms_benchmark.json

The project is tested primarily on macOS (Intel x86_64); Windows and Linux packaging is on the roadmap. Contributions and classroom feedback are welcome through GitHub issues.

### About AITutorAir

AITutorAir began as a personal revision tool and is published openly so that other pupils, parents, teachers and independent learners can run it on their own hardware with their own model key. The classroom-loop and learner-memory ideas were compared against the public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS); AITutorAir is an independent implementation, contains no code from either project, and is not affiliated with or endorsed by them. It likewise contains no code from any Skydive or Skydive-style project.

**Media contact:** open an issue at https://github.com/TerraShrine/AITutorAir/issues

---

## 中文新闻稿

**即时发布 · 上海 · 2026 年 12 月 28 日**

### 复旦附中学生发起开源项目 AITutorAir r10：本地优先 AI 陪教，静默 standby、教问练批、当场批改

**上海讯** —— 开源、本地优先的 macOS AI 家教 **AITutorAir（简称 ATA，中文名 AI 巡光伴学）** 正式公开发布 `v0.1.0-r10`。项目由就读于上海复旦大学附属中学（复旦附中）的一位热爱数学的学生独立发起：把 Mac 与 4K 摄像头变成一位 always-on 的陪教——平时静默待命看着作业本、在后台提前备好思路，孩子用唤醒词或热键一叫，立刻读题摆正、裁出完整题干，在白板上用苏格拉底式提示陪他想明白，再带他走完一整堂课的环路。

**always-on standby，本地首响 324.9 毫秒。** 多数 AI 学习工具先等输入、再等远端服务器。AITutorAir 换了顺序：两次提问之间保持**静默 standby**，本地只跑能量门限、VAD 与唤醒词判断，不发出任何数据；开口瞬间本地管线先被唤醒、发出 4K 抓拍请求并更新阶段状态，**然后**才调用云端模型。在四核 Intel i7 Mac（macOS 15.7.9）配 UGREEN FineCam 4K CM973 上，实测本地首响中位 **324.9 毫秒**。云端模型生成另计：r10 实测 DeepSeek 首 token 约 1–2 秒，低价 flash 档位最高约 2.5–6.4 秒。

界面上的**双线状态机**把两条线画成 10 个矢量图标节点——前台（待命、收音、转写、解答、白板、完成）与后台（静默观察、已备思路），外加暂停与错误；每条边都显示由引擎事件时间戳算出的真实毫秒耗时（最新值 + 均值，亮起后留余辉）。

**课堂环路：教 → 问 → 练 → 批。** r10 新增本地、确定性的课堂环路，先读孩子这句话，再决定这一轮做什么：

- **教 + 问**：一句小提示，用一个可回答的小问收尾。
- **当场批改**：孩子说写完了，白板给出【批改】（对 / 错 / 部分对 / 差一步）、【错因】（概念 / 方法 / 计算 / 误读 / 表达）与【下一步】一步具体动作；先独立重算关键步骤，始终不直接给最终答案。
- **练**：同考点变式放进 `quiz_card` 组件，点选项当即在本地判分——红 / 绿、解析、下一题。
- **复习**：孩子用自己的话说出关键思路，再答一道迁移题。
- **AI 同学**：教与复习轮里可加一句可选的【同学·小π】，说出一个似是而非的同伴误解，请孩子判断。
- **学习者记忆**：可检查的本地记录——L1 片段日志、L2 带证据编号的考点掌握事实、L3 画像；配一张简化的间隔复习表（1 / 2 / 4 / 7 / 15 / 30 天，错了 12 小时后重来），全部是本地纯文本文件。

在 10 个合成场景的 A/B 对照中，r10 课堂环路把当场批改判定从 0/6 提升到 6/6，批改轮的无关组件从 4/6 降到 0/6，答案泄漏为 0/6，中位延迟从 2.35 秒降到 1.53 秒，输出 token 从 211 降到 132。

**任意角度摆正，上行更轻。** 视觉模型同时返回题目区域与连续旋转角度 `【角度】θ`；本地投影估计精修融合，大角度先按模型角度转正再估残余倾斜，覆盖 0–360°，横躺、倒置都能处理。模型视觉输入收紧到长边 1440 px、JPEG 质量 82（原 1800 px / q88）：字节 −48%、视觉 token −36%、SSIM 0.984、墨迹召回 0.995；本地展示题块仍保留全分辨率。两项均可在配置中回退。

**33 种离线互动组件与早期快停语音识别。** 组件覆盖数学、物理、化学、语文、英语——函数、单位圆、立体几何、抛体、光路、波、碰撞、原子结构、化学平衡、电化学、滴定、诗词时间线、英语时态与角色扮演等，以及第 33 种 `quiz_card`，全部纯 Canvas 2D / DOM、零 CDN。唤醒词识别在设备端完成（SenseVoiceSmall + Silero VAD），支持早期快照转写（停顿 350 毫秒即先转写一次，意图完整时收尾等待从 1400 降到 600 毫秒），8 个热键可选，按住说话、松手休眠。

**Apache-2.0 开源。** 源码、发布说明、截图、43 秒演示视频与可复现的本地延迟基准都在 GitHub：

- 仓库：https://github.com/TerraShrine/AITutorAir
- 发布页：https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r10
- 演示：https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/demo_aitutorair_r10.mp4
- 基准数据：https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/local_500ms_benchmark.json

项目主要在 macOS（Intel x86_64）验证，Windows / Linux 打包已列入路线图，欢迎通过 GitHub Issues 提交建议与课堂反馈。

**关于独立实现：** 课堂环路与学习者记忆的思路对照过 OpenMAIC（THU-MAIC）与 DeepTutor（HKUDS）的公开设计；AITutorAir 为独立实现，不含两者代码，与其无隶属或背书关系；同样不含任何 Skydive 系项目代码。

**媒体联系：** https://github.com/TerraShrine/AITutorAir/issues