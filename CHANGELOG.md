# Changelog

本项目的正式版本记录。版本号与 Git tag / GitHub Release 一一对应。

## v0.1.0-r7 — 2026-12-27

第七轮返工：4K 摄像头、任意角度完整题块摆正、右侧原图清晰显示、宽屏满屏白板、CPU 优化、大图分块 OCR 兜底与品牌素材入库。

### Feature checklist

- [x] **① 摄像头自动最高分辨率 + 低清预览流 + 约 1 秒 4K 抓拍**
  - `CameraBridge.swift` 不再写死 1280×720：按设备 `formats` 像素面积自动选择最高格式（当前 UGREEN FineCam 4K CM973 → `3840x2160@30`）。
  - 双流输出：`latest.jpg` 全分辨率 q0.92 / 1fps；`latest_preview.jpg` 1024×576 q0.72 / ~4fps，左侧实时画面只读低清预览流。
  - `capture.request` 触发立即抓拍；`board.py` 提问瞬间调用 `_request_fresh_frame()`。实机测试：`touch capture.request` → 新 4K 帧落盘 **0.06 s**。
  - 实机 `meta.json` 关键字段：`width=3840, height=2160, bytes≈1,344,481, format=3840x2160@30.0, fps≈0.95, preview_width=1024, preview_height=576, preview_fps≈2.9–3.9, preview_quality=0.72, quality=0.92, max_supported=3840x2160, preset=AVCaptureSessionPreset3840x2160, mode=max_format`。
  - 注：该摄像头 `supportedMaxPhotoDimensions` 与视频格式尺寸相同（最高即 3840×2160），没有高于 4K 的静态拍照模式。
- [x] **② 任意角度连续摆正（5°/15°/20°/25°/-12° 等）**
  - 模型输出契约升级：`【角度】θ`（-180~180 连续浮点，顺时针为正，可带小数），保留 `【方向】0|90|180|270` 兜底；`socratic.parse_model_angle()` 解析并归一化。
  - 本地 `vision_region.estimate_skew_angle()`（±28° 投影粗搜 + 0.1° 精修）+ `fuse_skew_angles()` 融合模型角度 + `refine_skew_angle()` 局部精修 + `rotate_bound(expand=True)` 无损摆正。
  - 合成题纸验证：旋转 5°/15°/20°/25°/-12°，估计误差均 **0.0°**；实机倒置 4K 帧融合结果：本地 4.4° + 模型 -3.5° → 融合 1.51° → 精修 **4.31°**。
- [x] **③ 右侧显示摆正后的完整清晰题干原图**
  - 不再把纸面压到 1000px：`app.crop_page_jpeg(..., max_long_side=None)` 保留 4K 纸面；仅上传给模型时 `_fit_model_b64()` 缩到 ≤2200px / ≤1.8MB，本地区域裁剪始终用高清原图。
  - `expand_region_to_block()` 二次题块校正（文字掩码行块 + 模型框垂直边界约束 + 安全边距）；实机 4K 第 18 题输出 **1070×458、q93**，题号到最后小问完整清晰。
  - 修复 `rounded_pixmap` 的 cover 居中裁切 bug：新增 `rounded_pixmap_contain()`（contain 完整显示不切边 + `devicePixelRatioF()` HiDPI 渲染）；右侧角标显示“已校正 X.X° · 点击放大”。
- [x] **④ 交互白板宽屏满屏左右铺开**
  - `board.html` 去掉 `#answer` 的 `max-width: 860px; margin: 0 auto` 居中窄列，改为 `max-width:none; width:100%`。
  - 新增 `@media (min-width: 1500px)`：正文 18px、步骤卡弹性多列、互动画布加高、互动卡网格自适应。
  - 几何回归：2400×1080 白板占比 **0.576** 且满宽；1000×1068 = **0.571**、720×720 = **0.506**（与 r6 一致，无回退）。
- [x] **⑤ CPU 性能优化（含优化前后实测）**
  - 静音能量门：numpy RMS/峰值检测（自适应底噪 + 60ms 激活 + 120ms 预卷防丢首字），静音帧不再喂 Silero VAD；持续静音后退出活跃态并 `vad.reset()`。
  - 待命（未唤醒）阶段跳过 partial ASR，只等句尾 final 识别唤醒词；会话内 partial 间隔调至 900ms。
  - 回调热路径去掉 Python 逐样本 `any(abs(v) > 4 ...)`，改 C 级 `bytes.strip(b"\x00")`。
  - 4K 编码降负：CameraBridge 改用 `CIContext` JPEG 编码、全清流 1fps（原先 4fps）、低清预览流 q0.72；`board.py` 帧缓存 `deque(maxlen=4)` 避免 4K 下 ~1GB 内存堆积。
  - **实测（同一台 Intel Mac）：**

    | 项目 | 优化前 | 优化后 |
    | :--- | :--- | :--- |
    | 静默音频 VAD 开销（400×30ms=12s 音频微基准） | 0.345 s CPU → **2.9% 单核** | 0.0238 s CPU → **0.20% 单核**（约 15× 降低） |
    | CameraBridge 摄像头进程 | 旧版 ~25% CPU @1280×720（r6 实机记录） | **18.2% 平均 CPU @真 4K 3840×2160**（20 分钟累积 `ps %cpu`） |
    | 左侧预览解码 | 反复解码 4K `latest.jpg` | 只解码 1024×576 预览流 |
    | 唤醒待命 partial ASR | 有语音片段即触发 | 待命跳过，仅句尾 final |

- [x] **⑥ 大图不支持时 overlap 分块 OCR 拼接**
  - 新增 `tutor/vision_upload.py`：`plan_uploads`（整张/分块阈值 + overlap 0.15–0.25 钳制 + 边缘全覆盖）、`merge_tile_texts`（块边界保守去重）、`ocr_tiles_with`、`extract_whole_or_tiles`（413/400 尺寸超限自动回退分块）。
  - `board.py::_tile_ocr_fallback()` 已接入：接口若拒绝大图，按 1800×1200 / overlap 0.20 分块 OCR → 去重拼接 → 替换图片为文字重发同一问题。
  - 离线单测 41 项全过；真实 API 验收：DeepSeek 接受 4K 整张（HTTP 200，1.051s，关键词召回 1.0，整张 vs 分块文本相似度 1.0），超限回退路径由 413/400 单测覆盖。
- [x] **⑦ CHANGELOG + tag + GitHub Release + 发布流程**
  - 新增本 `CHANGELOG.md`；`docs/发布流程与敏感信息扫描清单.md` 增补 tag / Release 步骤；发布 tag `v0.1.0-r7`。
- [x] **⑧ 品牌矢量素材入库（不改应用名/图标/头像）**
  - 新增 `assets/branding/avatar_tudiwen.svg`、`icon_ar_turtle.svg` 及预览/512 PNG；`tools/build_brand_assets.py` 一并入库。
  - README / README.zh-CN 新增“品牌素材候选（待确认）”，明确 AITutorAir 应用名、图标、头像保持不变，等待用户确认 AR Turtle 与 AITutorAir 的关系。

### Tests

- `tutor/test_round7_4k.py`（新增）PASS
- `tutor/test_vision_region.py` 54/54 PASS
- `tutor/test_vision_upload.py` 41/41 PASS
- `tutor/test_stageflow_visual.py` 61/61 PASS
- `tutor/test_socratic.py`、`tutor/test_round3_ui.py`、`tutor/test_round2_board.py`、`tutor/test_round4_board.py` PASS
- 根 `pytest tests -q`：**195 passed, 2 skipped**

### Known limitations

- 当前摄像头最高只支持 3840×2160（静态拍照与视频格式同尺寸），不存在更高分辨率模式。
- 密集手写区紧贴下一题时，题块二次校正可能带入上一题末尾 1 行手写（已通过模型框垂直边界约束收紧；不影响本题完整性）。
- DeepSeek 视觉接口当前接受 4K 整张；overlap 分块回退仅在接口真正返回尺寸/413 类错误时触发，其正确性由离线单测与验收脚本保证。
- 品牌候选素材尚未替换 AITutorAir 现有应用名、图标与头像。

---

## 更早版本

- `v0.1.0-r6-audited` — 五阶段状态机连线、双上行指示、本机→云端→模型→白板拓扑、移除语音回复、顶栏极简、窄屏零滚动与白板占比修复。
- `v0.1.0-r4-audited` — 首个公开基础版本（离线伴学板、Socratic 流程、互动组件、License / 密钥安全整理）。
