# Press release — AITutorAir v0.1.0-r12

**For immediate release · Shanghai · 29 December 2026**

## Student-founded open-source project updates AITutorAir r12: a stable single-question crop, a whiteboard that survives every turn, a pre-think warm path, and a release-blocking UI gate

**SHANGHAI —** AITutorAir (ATA, 中文名 **AI 巡光伴学**), an open-source, local-first AI tutor for macOS, is now publicly available with release `v0.1.0-r12` (App bundle 2.8.1, build 29). Founded by an independent student mathematics enthusiast at Fudan University High School (Fudan Affiliated High School) in Shanghai, the project turns a Mac and a 4K webcam into an always-on companion tutor: it keeps a silent standby over the workbook, learns ahead of time, and the moment the pupil calls it — by wake word or by hotkey — straightens any tilted worksheet, crops the complete question, coaches with Socratic hints on an interactive whiteboard, and then walks the pupil round a complete lesson loop.

### Always-on standby, with a local reflex of 324.9 milliseconds

Most AI study tools wait for a message, and then wait again for a remote server. AITutorAir changes the order. Between questions it keeps a **silent standby**: a local energy gate, VAD and wake-word check run on the machine, and nothing leaves it until the pupil speaks. The local pipeline wakes on speech, issues a 4K capture request and advances the on-screen stage display **before** any network call is made. On a four-core Intel i7 Mac (macOS 15.7.9) with a UGREEN FineCam 4K CM973, the measured median local first response is **324.9 ms** — comfortably under half a second. Cloud model generation is additional (roughly 1–2 s to first token with DeepSeek in the checks; up to about 2.5–6.4 s observed on a low-cost flash tier).

### Stable single-question crop with an honest fallback

The r10 crop sometimes grabbed a whole page or a multi-question block, and did not degrade under occlusion or skew. r12 clusters line blocks into a single question and rejects poor regions with explicit quality gates: a blank page (ink ratio below 0.0025), occlusion (dark ratio above 0.25 or a largest dark block above 0.12), a whole-page block, a merged multi-question block and a near-square block. The region moves through explicit states — `ok / fallback_last / retry / occluded / skewed / blank / no_block`, held for a 20 s TTL — and the rail badge reports that real state instead of claiming a complete block was located when it was not. The region preview refreshes every 0.6 s, and a successful observe records the focused question number. The offline crop test crops 4/4 single questions (100 %), with zero whole-page misjudgments; occlusion or skew falls back to the last good crop with a truthful badge, and failures retry and recover.

### The whiteboard is preserved across turns

In earlier builds every render replaced the whole DOM, and loading or error states wiped the existing board. r12 renders support three modes — `clear / append / replace` (default `replace`, backwards compatible): answer blocks append with a divider, and interactive widgets mount only onto new blocks. Loading adds a lightweight trailing placeholder; errors and empty text leave the old board intact; the board clears only at session end or when the pupil clears it manually. The session test passes 11/11: previous answers survive, placeholders do not take over, two answer blocks accumulate, the board is empty after clear, and earlier stems and follow-ups stay in context.

### Pre-think warm path: standby frames and prepared ideas reused ahead of the call

The standby observer now keeps standby frames and pre-generates 2–4 ideas, hints and drafts by question number. When a question matches, the worker reuses the cached frame and skips the cold capture; the frame source (`standby_cache` / `fresh_select`) and per-request timing are logged. In a deterministic offline harness (fake solver 120 ms, cold capture 350 ms, three warm and three cold runs, median): ask to first hint is **2.2 ms** on the warm path; capture wait is 0 selections / 0.0 ms warm versus 1 selection / ≈362.9 ms cold (763.0 ms total); first token is **968.0 ms** warm versus **1425.0 ms** cold — a **457.0 ms** lead. These first-token absolute figures include a fixed worker-thread startup constant; real-model and audio end-to-end first response still awaits real-device measurement.

### Classroom loop: teach → ask → practise → grade

A quiet one-to-one companion still runs a full lesson. The local, deterministic classroom loop reads the pupil's sentence and sets the role of the turn:

- **Teach + ask** — one small hint, closed by a short answerable question.
- **Grade on the spot** — the pupil says they have finished; the board returns 【批改】 (right, wrong, partly right or one step short), 【错因】 (concept, method, calculation, misread or expression) and 【下一步】 (one concrete next move). The key step is re-computed first, and the final answer is never revealed.
- **Practise** — one same-topic variant inside a `quiz_card` widget, marked locally the moment an option is tapped: red/green colouring, explanation, next question.
- **Review** — the pupil restates the key idea and answers one transfer question.
- **AI classmate** — in teach and review turns the board may add one optional line, 【同学·小π】, a plausible peer misconception for the pupil to judge.
- **Learner memory** — an inspectable local record: L1 episode log, L2 per-topic mastery facts with evidence ids, and an L3 profile, with a simplified spaced-review table (1 / 2 / 4 / 7 / 15 / 30 days; 12 hours after a slip). Everything is plain local files.

In the earlier ten-scenario synthetic A/B check against the r9 prompt, the classroom loop turned on-the-spot grading from 0/6 to 6/6, cut unrelated widgets on grading turns from 4/6 to 0/6, never leaked the answer (0/6), reduced median latency from 2.35 s to 1.53 s and output tokens from 211 to 132.

### Immersive classroom layout

The state-flow card is rewritten as a 284×296 dual-line card: 10 nodes (6 foreground, 2 background, 2 global) over 15 visible edges, with measured ms on each edge and a “预思考汇入” label when no measurement exists. The rail is 300 px wide; camera, pause and history share one row; the pin checkbox is single-row; the three cards are 400 px high; the footer reads “说「加特林」唤醒 · 「结束」收尾”. No horizontal scroll or clipping remains.

### Release-blocking UI self-check gate

r12 builds on the r11 self-check gate and drives the real packaged app offscreen across nine window sizes — 1000×820, 1000×902, 1000×920, 1000×1000, 1000×1068, 1440×900, 1512×982, 1600×1000, 2400×1080. Six key sizes run the full classroom / grade / standby / solving scenarios; the rest run the classroom flow only. Geometry assertions and pixel probes (state-machine right-column ink, bottom pause/error ink, 2 px dark column at the right edge) run for every size; any failure blocks the release. The final gate result is **GATE RESULT: PASS (27 groups, 0 fails)**; the three external full-window screenshots also scan **PASS (3)**.

### Open source and availability

AITutorAir is released under the Apache-2.0 licence. Source code, release notes, screenshots, a ~44-second demo clip and a reproducible local-latency benchmark are available on GitHub:

- Repository: https://github.com/TerraShrine/AITutorAir
- Release: https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r12
- Demo: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/demo_aitutorair_r12.mp4
- UI gate report: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/evidence/r12_ui_gate_report.json
- Benchmark: https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/local_500ms_benchmark.json

The project is tested primarily on macOS (Intel x86_64); Windows and Linux packaging is on the roadmap. Contributions and classroom feedback are welcome through GitHub issues.

### About AITutorAir

AITutorAir began as a personal revision tool and is published openly so that other pupils, parents, teachers and independent learners can run it on their own hardware with their own model key. The classroom-loop and learner-memory ideas were compared against the public designs of OpenMAIC (THU-MAIC) and DeepTutor (HKUDS); AITutorAir is an independent implementation, contains no code from either project, and is not affiliated with or endorsed by them. It likewise contains no code from any Skydive or Skydive-style project.

**Media contact:** open an issue at https://github.com/TerraShrine/AITutorAir/issues

---

## 中文新闻稿

**即时发布 · 上海 · 2026 年 12 月 29 日**

### 复旦附中学生开源项目更新 AITutorAir r12：单题裁图更稳、白板跨轮次保留、预思考暖路径、发布前 UI 门禁必过

**上海讯** —— 开源、本地优先的 macOS AI 家教 **AITutorAir（简称 ATA，中文名 AI 巡光伴学）** 正式公开发布 `v0.1.0-r12`（App 包 2.8.1，build 29）。项目由就读于上海复旦大学附属中学（复旦附中）的一位热爱数学的学生独立发起：把 Mac 与 4K 摄像头变成一位 always-on 的陪教——平时静默待命看着作业本、在后台提前备好思路，孩子用唤醒词或热键一叫，立刻读题摆正、裁出完整题干，在白板上用苏格拉底式提示陪他想明白，再带他走完一整堂课的环路。

**always-on standby，本地首响 324.9 毫秒。** 多数 AI 学习工具先等输入、再等远端服务器。AITutorAir 换了顺序：两次提问之间保持**静默 standby**，本地只跑能量门限、VAD 与唤醒词判断，不发出任何数据；开口瞬间本地管线先被唤醒、发出 4K 抓拍请求并更新阶段状态，**然后**才调用云端模型。在四核 Intel i7 Mac（macOS 15.7.9）配 UGREEN FineCam 4K CM973 上，实测本地首响中位 **324.9 毫秒**。云端模型生成另计：DeepSeek 通常约 1–2 秒到首 token，低价 flash 档位最高约 2.5–6.4 秒。

**稳定的单题裁图，如实降级。** r10 的裁图偶尔会抓住整页或多题块，遮挡、倾斜时也不降级。r12 把行块聚成单道题，并用显式质量门槛拒绝差区域：空白页（墨迹占比 < 0.0025）、遮挡（暗部占比 > 0.25 或最大暗块 > 0.12）、整页块、合并多题块与近正方形块。区域状态为 `ok / fallback_last / retry / occluded / skewed / blank / no_block`，保留 20 秒 TTL；徽标如实显示当前状态，不再在没找到完整题块时谎称已定位。预览每 0.6 秒刷新，observe 成功时记录当前题号。离线裁图测试单题裁图 4/4（100%），整页误判 0；遮挡 / 倾斜回退上一帧好裁图且徽标如实，失败重试后恢复。

**白板跨轮次保留。** 此前每次渲染整体替换 DOM，加载与错误状态也会清空白板。r12 渲染支持 `clear / append / replace` 三种模式（默认 `replace`，向后兼容）：答案块带分隔线追加，互动组件只挂到新块；加载只在末尾挂轻量占位，错误 / 空文本不清旧板；只有会话结束或手动清场才清空。会话测试 11/11 PASS：旧题保留、占位不顶替、两个问答块累积、清场后白板为空、跨题题干与追问仍在上下文。

**预思考暖路径：待命帧与已备思路先行复用。** 待命观察器现在缓存待命帧，并按题号预生成 2–4 条思路、提示与草稿。题号命中时，worker 直接复用缓存帧、跳过冷抓图；帧来源（`standby_cache` / `fresh_select`）与逐请求耗时都记录在日志里。确定性离线基准（fake solver 120 ms、冷抓图 350 ms、冷暖各 3 次取中位）：问到首提示暖路径 **2.2 ms**；抓图等待暖态 0 次选择 / 0.0 ms，冷态 1 次选择 / ≈362.9 ms（合计 763.0 ms）；首 token 暖 **968.0 ms** vs 冷 **1425.0 ms**，领先 **457.0 ms**。首 token 绝对值含 worker 线程启动固定常数，真实模型与音频端到端首响仍待真机量化。

**课堂环路：教 → 问 → 练 → 批。** 本地确定性课堂环路先读孩子这句话，再决定这一轮做什么：

- **教 + 问**：一句小提示，用一个可回答的小问收尾。
- **当场批改**：孩子说写完了，白板给出【批改】（对 / 错 / 部分对 / 差一步）、【错因】（概念 / 方法 / 计算 / 误读 / 表达）与【下一步】一步具体动作；先独立重算关键步骤，始终不直接给最终答案。
- **练**：同考点变式放进 `quiz_card` 组件，点选项当即在本地判分——红 / 绿、解析、下一题。
- **复习**：孩子用自己的话说出关键思路，再答一道迁移题。
- **AI 同学**：教与复习轮里可加一句可选的【同学·小π】，说出一个似是而非的同伴误解，请孩子判断。
- **学习者记忆**：可检查的本地记录——L1 片段日志、L2 带证据编号的考点掌握事实、L3 画像；配简化间隔复习表（1 / 2 / 4 / 7 / 15 / 30 天，错了 12 小时后重来），全部是本地纯文本文件。

此前 10 个合成场景的 A/B 对照中，课堂环路把当场批改判定从 0/6 提升到 6/6，批改轮无关组件从 4/6 降到 0/6，答案泄漏 0/6，中位延迟从 2.35 秒降到 1.53 秒，输出 token 从 211 降到 132。

**沉浸式课堂布局。** 状态流卡片重写为 284×296 双线卡片：10 个节点（前台 6、后台 2、全局 2）、15 条可见边，各边带实测 ms，无数据时显示「预思考汇入」。右侧栏宽 300 px，摄像头 / 暂停 / 历史同一行，置顶复选框单行，三卡高 400 px，底部提示「说「加特林」唤醒 · 「结束」收尾」。不再出现水平滚动或裁切。

**发布阻塞式 UI 自检门禁。** r12 沿用并加固 r11 引入的自检门禁：用真实打包应用离屏跑 9 个窗口尺寸——1000×820、1000×902、1000×920、1000×1000、1000×1068、1440×900、1512×982、1600×1000、2400×1080；6 个关键尺寸跑课堂 / 批改 / 待命 / 解答全场景，其余只跑课堂。每个尺寸做几何断言与像素探针（状态机右列墨迹、底部暂停 / 错误墨迹、右边界 2 px 列暗像素），任一失败阻塞发布。最终门禁结果 **GATE RESULT: PASS（27 组，失败 0 项）**；三张对外整窗截图复扫 **PASS（3 张）**。

**Apache-2.0 开源。** 源码、发布说明、截图、约 44 秒演示视频与可复现的本地延迟基准都在 GitHub：

- 仓库：https://github.com/TerraShrine/AITutorAir
- 发布页：https://github.com/TerraShrine/AITutorAir/releases/tag/v0.1.0-r12
- 演示：https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/demo_aitutorair_r12.mp4
- 门禁报告：https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/evidence/r12_ui_gate_report.json
- 基准数据：https://github.com/TerraShrine/AITutorAir/blob/main/docs/launch/local_500ms_benchmark.json

项目主要在 macOS（Intel x86_64）验证，Windows / Linux 打包已列入路线图，欢迎通过 GitHub Issues 提交建议与课堂反馈。

**关于独立实现：** 课堂环路与学习者记忆的思路对照过 OpenMAIC（THU-MAIC）与 DeepTutor（HKUDS）的公开设计；AITutorAir 为独立实现，不含两者代码，与其无隶属或背书关系；同样不含任何 Skydive 系项目代码。

**媒体联系：** https://github.com/TerraShrine/AITutorAir/issues
