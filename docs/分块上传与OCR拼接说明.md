# 分块上传与 OCR 拼接说明（第 7 轮）

## 1. 目标与边界

为 AITutorAir 提供“自适应整张上传 / 超限时 overlap 分块 OCR + 去重拼接”的独立模块，
不改动 `tutor/board.py`、`tutor/vision_region.py`、`tutor/board.html`、
`tutor/camera/CameraBridge.swift` 等他人正在修改的文件。

- 纯离线：仅标准库 + numpy / opencv / Pillow；不联网、不读取密钥。
- `client_fn` 为可注入回调（`client_fn(jpeg: bytes, prompt: str) -> str`），
  离线测试与真实 API 测试分开；真实调用由验收脚本注入。

## 2. 新增文件

| 文件 | 作用 |
| --- | --- |
| `tutor/vision_upload.py` | 上传规划、JPEG 编码、文本去重拼接、分块 OCR 编排与超限降级 |
| `tutor/test_vision_upload.py` | 离线自测脚本（41 项断言，打印 PASS/FAIL，失败退出码非 0） |
| `tools/api_acceptance_round7_tiles.py` | 真实 API 验收：4K 合成图整张探测、超限回退分块、关键词召回/顺序检查 |
| `docs/验收记录_第7轮_分块OCR.json` | 真实验收结果落盘（不含密钥 / 真实作业信息） |

## 3. 上传策略

### 3.1 整张 / 分块判断（`plan_uploads`）

1. `force_tiles=True` → 直接分块；
2. 整张像素数 `width*height` 超过 `max_single_pixels` → 分块；
3. 整张 JPEG 字节数超过 `max_single_bytes`（可选）→ 分块；
4. 否则整张上传，tile 列表只含覆盖全图的一块。

### 3.2 分块铺盖规则

- `overlap` 钳制到 `[0.15, 0.25]`（默认 0.20）；
- 横向步长 `step_x = round(tile_w * (1 - overlap))`，纵向步长 `step_y = round(tile_h * (1 - overlap))`；
- 首块从 `(0, 0)` 起，末块贴齐右 / 下边缘；相邻块保留重叠带，边缘不遗漏、不留间隙；
- 图本身小于 tile 尺寸时，分块只产出一块覆盖全图。

### 3.3 配置项

| 参数 | 默认值 | 说明 |
| --- | --- | --- |
| `max_single_pixels` | 10,000,000 | 整张像素上限；超过即分块 |
| `max_single_bytes` | `None`（不限制） | 整张 JPEG 字节上限；超过即分块 |
| `tile_w` / `tile_h` | 1800 / 1200 | 单块宽 / 高（px） |
| `overlap` | 0.20 | 块间重叠比例，clamp 0.15–0.25 |
| `jpeg_quality` | 92 | JPEG 编码质量 |

### 3.4 超限降级（`extract_whole_or_tiles`）

1. 阈值判断可整张 → 先调一次 `client_fn(whole_jpeg, ask)`；
2. 成功：`mode="whole"`，文本透传；
3. 抛错且疑似尺寸 / 字节 / 413 / 400(dimension/size) 超限：自动
   `plan_uploads(force_tiles=True)` 逐块 OCR → `merge_tile_texts` 拼接，`mode="tiles"`；
4. 非超限异常（鉴权、网络、普通业务 400 等）原样向上抛出，不伪装成功；
5. 阈值本就超限：直接分块。

错误识别为保守匹配：HTTP 413，或消息含 `too large / size / dimension / resolution / bytes /
尺寸 / 分辨率 / 像素` 等关键词；400/422 需同时出现尺寸类关键词才判定为超限。

## 4. 文本拼接与去重（`merge_tile_texts`）

- 按 tile 顺序拼接，不丢行、不错序；
- 仅对相邻两块边界做保守去重：
  - 上下块：B 头部连续行 vs A 尾部连续行；
  - 左右块：B 头部连续行 vs A 头部连续行（重叠带在两块顶部重复出现）；
  - 行匹配：规范化（去空白 / 标点 / 转小写）后相等，或一方是另一方的前缀 / 后缀
    （对应边缘裁切只识别出半行）；
- 匹配上的同一行两侧版本长度不同时，保留更完整（更长）的版本；
- 块内部重复行（含题内相同小问、相邻重复行）一律保留；不相邻的相同行不误删。

## 5. 测试

### 5.1 离线自测

```bash
.venv/bin/python tutor/test_vision_upload.py
```

覆盖：整张模式、像素 / 字节阈值自动分块、overlap 钳制 0.15–0.25、分块覆盖整图且边界
无遗漏、每块宽高达标、相邻重复行删除、左右块头部重复行删除、半行后缀匹配、题内相同
不相邻行保留、小问顺序保持、不丢行、更长版本保留、标点 / 空白规范化匹配、整张成功不触发
分块、413 / 400+dimension 自动回退、非超限异常原样抛出、`force_tiles`、单块失败隔离。

本轮结果：**41 项断言全部 PASS**。

### 5.2 真实 API 验收

```bash
.venv/bin/python tools/api_acceptance_round7_tiles.py
```

- 自编 3840×2160 横排长题图（题号 + 3 行题干 + 2 个小问，STHeiti Medium，纯合成，
  不含真实作业 / 学校 / 人名信息）；
- 先整张探测并记录 HTTP 状态 / 延迟 / 错误类型；被拒或阈值触发时走
  `extract_whole_or_tiles` 真实分块 OCR 并拼接；
- 检查关键词依次命中（题号、函数式、(1)、最小值、(2)、取值范围）与顺序，
  并计算整张 / 分块文本相似度；结果写入 `docs/验收记录_第7轮_分块OCR.json`；
- 成本控制：最多 1 次整张 + 4 个分块（2400×1400，2×2），共 5 次请求。

本轮结果（详见 JSON）：

| 项目 | 结果 |
| --- | --- |
| 整张 HTTP 状态 | 200（4K 整张被接受） |
| 整张延迟 | 1.051 s |
| 整张关键词召回 / 顺序 | 1.0 / ordered=true |
| 分块关键词召回 / 顺序 | 1.0 / ordered=true |
| 整张 vs 分块相似度 | 1.0 |
| 请求次数 | 5 |
| 是否回退分块 | 否（整张被接受；分块仅作对照） |

## 6. 限制与备注

- 真实 API 是否接受 4K / 更大整张，以本次验收 JSON 的 `whole_attempt` 为准；
  本次 DeepSeek 接口接受了 3840×2160 整张，**未在真实链路上触发超限回退**，
  回退分块路径由离线单测（413 / 400+dimension 用例）覆盖。
- 分块 OCR 质量取决于视觉模型对单块的识别效果；重叠带去重为保守策略，
  极端情况下半行残差可能保留，可在后续按真实错题样本再调匹配阈值。
- 验收脚本不打印、不落盘任何 API Key；`.env.local` 仅在本机读取。
