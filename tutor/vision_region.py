"""vision_region.py — 纯离线视觉辅助：纸面方向矫正、单题区域兜底定位、区域裁剪放大。

本模块核心只依赖 numpy 与 opencv-python (cv2)，不联网、不访问云端模型；
方向判定在本地完成，证据不足时返回低置信度，交由 ``fuse_orientation`` 与
调用方（智能体模型）给出的方向信息融合。供 ``tutor/board.py`` 在展示题干
区域原图前调用。

角度约定（全模块统一）
----------------------
``detect_angle(im)`` 返回“还需**顺时针**旋转多少度可使图像文字正向”，取值为
``0 / 90 / 180 / 270``：

- ``0``  原图已正向；
- ``90`` 原图逆时针横躺（文字头朝左），需顺时针转 90° 转正；
- ``180`` 原图倒置（上下颠倒）；
- ``270`` 原图顺时针横躺（文字头朝右），需顺时针转 270°（=逆时针 90°）转正。

cv2 旋转标志位对应关系（与 OpenCV 定义一致）：

- 顺时针 90°  -> ``cv2.ROTATE_90_CLOCKWISE``
- 顺时针 180° -> ``cv2.ROTATE_180``
- 顺时针 270° -> ``cv2.ROTATE_90_COUNTERCLOCKWISE``

公开函数契约
------------
- ``detect_angle(im) -> int``：本地最佳猜测角度；无法判断/空白/低对比返回 ``0``。
- ``detect_angle_info(im) -> dict``：在 ``detect_angle`` 基础上额外返回
  ``confidence``（0~1）、``basis``（命中的本地依据列表）、``scores``（候选打分）。
- ``fuse_orientation(...) -> dict``：融合本地与模型方向；模型高置信时优先模型。
- ``fix_orientation(im) -> (ndarray, int)``：按本地检测结果摆正。
- ``auto_region(im) -> tuple|None``：兜底定位单题归一化 bbox；拒绝近 1:1 正方形、
  过小框与整页缩略；失败返回 ``None``，结果保证不是 ``(0,0,1,1)``。
- ``crop_and_zoom(im, region, ...) -> bytes|None``：裁剪、外扩、放大、锐化后 JPEG；
  过小/非法/编码失败返回 ``None``。

失败返回：方向无法判断返回 ``0``（置信度 0）；区域定位失败返回 ``None``；
裁剪放大失败返回 ``None``。
"""

from __future__ import annotations

import cv2
import numpy as np

# 角度 -> cv2 旋转标志位（顺时针角度）
_ROT_FLAGS: dict[int, int | None] = {
    0: None,
    90: cv2.ROTATE_90_CLOCKWISE,
    180: cv2.ROTATE_180,
    270: cv2.ROTATE_90_COUNTERCLOCKWISE,
}

_VALID_ANGLES = (0, 90, 180, 270)

# 空白/极低对比判定：墨迹像素占比低于该值视为无有效文字
_MIN_INK_RATIO = 0.003

# 对齐度低于该阈值视为证据不足，组内不据此翻转（回退到不旋转 0°）。
_ALIGN_MIN = 0.25


def _to_gray(im: np.ndarray) -> np.ndarray:
    """把输入统一成单通道灰度图。"""
    if im.ndim == 2:
        return im
    if im.shape[2] == 3:
        return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    return cv2.cvtColor(im, cv2.COLOR_BGRA2GRAY)


def _paper_roi(g: np.ndarray) -> np.ndarray:
    """粗略提取纸面（最大亮块）区域，排除桌面/线缆等外围背景。

    拍照帧里纸面通常是画面中最大的近白连通块；提取其外接矩形作为文字分析 ROI。
    找不到可靠亮块时退回整幅灰度图。
    """
    h, w = g.shape
    light = (g > 160).astype(np.uint8) * 255
    light = cv2.morphologyEx(light, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    contours, _ = cv2.findContours(light, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return g
    c = max(contours, key=cv2.contourArea)
    x, y, cw, ch = cv2.boundingRect(c)
    if cw * ch < 0.05 * w * h:
        return g
    return g[y:y + ch, x:x + cw]


def _text_mask(roi: np.ndarray) -> np.ndarray:
    """在纸面 ROI 内提取笔画级文字掩膜，并剔除线缆/桌沿等大连通域。

    自适应二值化适应纸面不均匀光照；再按连通域面积/宽高保留字符笔画尺度的分量，
    避免粗黑线缆、瓶身边缘这类大块墨迹污染行列投影与对齐度统计。
    """
    bw = cv2.adaptiveThreshold(
        roi, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 31, 12,
    )
    bw = (bw > 0).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(bw, 8)
    if n <= 1:
        return bw
    area = stats[1:, cv2.CC_STAT_AREA].astype(np.int64)
    cw = stats[1:, cv2.CC_STAT_WIDTH].astype(np.float64)
    ch = stats[1:, cv2.CC_STAT_HEIGHT].astype(np.float64)
    aspect = cw / np.maximum(ch, 1.0)
    good = (area >= 8) & (area <= 500) & (cw <= 60) & (ch <= 60) & \
        (aspect >= 0.25) & (aspect <= 4.0)
    good_ids = np.where(good)[0] + 1  # 连通域编号从 1 起
    keep = np.isin(lab, good_ids).astype(np.uint8)
    return keep


def _is_blank(g: np.ndarray, bw: np.ndarray) -> bool:
    """空白/极低对比/全黑帧判定：返回 True 时方向检测应直接给 0。"""
    mean = float(g.mean())
    if mean < 18.0:
        return True
    if float(bw.mean()) < _MIN_INK_RATIO:
        return True
    return False


def _rotate_mask(bw: np.ndarray, angle: int) -> np.ndarray:
    """按顺时针 angle 旋转二值掩膜（0/180 直接返回原图）。"""
    if angle == 0:
        return bw
    flag = _ROT_FLAGS[angle]
    return cv2.rotate(bw, flag)


def _profile_pref(bw: np.ndarray) -> float:
    """横排偏好（归一化）：行投影标准差 - 列投影标准差，∈ [-1, 1]。"""
    rows = bw.sum(axis=1).astype(float)
    cols = bw.sum(axis=0).astype(float)
    rs, cs = rows.std(), cols.std()
    return float((rs - cs) / (rs + cs + 1e-6))


def _mean_run(bw: np.ndarray, axis: int) -> float:
    """沿 axis 方向的平均墨迹游程长度（总墨迹像素 / 墨迹段数，池化近似）。"""
    m = bw if axis == 1 else bw.T
    d = m[:, 1:].astype(np.int16) - m[:, :-1].astype(np.int16)
    rises = int((d == 1).sum())
    starts = int(m[:, 0].sum())
    segments = rises + starts
    if segments <= 0:
        return 0.0
    return float(m.sum() / segments)


def _alignment_score(bw: np.ndarray) -> float:
    """左对齐度评分（按宽度归一化）。

    正常横排左对齐：各行左边缘整齐（lefts 标准差小）、右边缘参差（rights 标准差大），
    因此 ``std(rights) - std(lefts) > 0``；倒置/右对齐时该值为负。
    把相邻有效行合并成“文本行带”，并剔除贴住 ROI 左右边框的杂散带。
    """
    h, w = bw.shape
    rows = bw.sum(axis=1).astype(float)
    rmax = rows.max()
    if rmax <= 3:
        return 0.0
    active = rows > max(3.0, 0.12 * rmax)

    lefts: list[int] = []
    rights: list[int] = []
    y = 0
    while y < h:
        if not active[y]:
            y += 1
            continue
        band = np.zeros(w, dtype=bool)
        while y < h and active[y]:
            band |= bw[y].astype(bool)
            y += 1
        xs = np.where(band)[0]
        if len(xs) <= 6:
            continue
        l, r = int(xs[0]), int(xs[-1])
        if l <= 3 or r >= w - 4:
            continue
        lefts.append(l)
        rights.append(r)

    if len(lefts) < 3:
        return 0.0
    return float(np.std(rights) - np.std(lefts)) / (w * 0.1 + 1.0)


def _heading_score(bw: np.ndarray) -> float:
    """大号字（标题/题号）在画面上半部还是下半部，∈ [-1, 1]。

    正向排版标题/题号通常在上方；倒置后落到下方。取面积、高度明显大于普通笔画
    的连通分量，比较其上/下半部分的墨迹质量。信号弱（缺大字分量）时返回 0。
    """
    h, w = bw.shape
    n, _, stats, _ = cv2.connectedComponentsWithStats(bw, 8)
    if n <= 1:
        return 0.0
    areas = stats[1:, cv2.CC_STAT_AREA]
    med = float(np.median(areas[areas > 0])) if np.any(areas > 0) else 1.0
    top = 0
    bot = 0
    for i in range(1, n):
        area = stats[i, cv2.CC_STAT_AREA]
        ch = stats[i, cv2.CC_STAT_HEIGHT]
        y = stats[i, cv2.CC_STAT_TOP]
        if area > med * 1.8 and ch > 18:
            if y < h / 2:
                top += area
            else:
                bot += area
    if top + bot < 20:
        return 0.0
    return float((top - bot) / (top + bot))


def _line_direction_score(bw: np.ndarray) -> float:
    """水平文本行清晰度（开运算保留墨迹差），∈ 大致 [-1, 1]。

    先横向闭运算把一行笔画接上，再分别用水平长核 / 垂直长核做开运算提取行骨架；
    正向横排时水平开运算保留的行骨架远多于垂直方向。本特征只负责区分
    “横排 0/180”与“横躺 90/270”，正负号由对齐度/标题位置负责。
    """
    kh_close = cv2.getStructuringElement(cv2.MORPH_RECT, (15, 3))
    closed = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, kh_close)
    kh = cv2.getStructuringElement(cv2.MORPH_RECT, (30, 5))
    kv = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 30))
    h_open = cv2.morphologyEx(closed, cv2.MORPH_OPEN, kh)
    v_open = cv2.morphologyEx(closed, cv2.MORPH_OPEN, kv)
    return float(h_open.mean() - v_open.mean())


def _candidate_score(bw: np.ndarray) -> dict:
    """返回某候选方向的综合分及各分量（用于打分与置信度/依据说明）。"""
    line = _line_direction_score(bw)
    pref = _profile_pref(bw)
    align_raw = _alignment_score(bw)
    align = align_raw if abs(align_raw) >= _ALIGN_MIN else 0.0
    heading = _heading_score(bw)
    hrun = _mean_run(bw, 1)
    vrun = _mean_run(bw, 0)
    run = float(np.log(hrun / (vrun + 1e-6) + 1.0))
    score = 2.0 * line + 0.4 * pref + 0.6 * align + 0.35 * heading + 0.15 * run
    return {
        "score": score,
        "line": line,
        "pref": pref,
        "align": align,
        "align_raw": align_raw,
        "heading": heading,
        "run": run,
    }


def _detect_detail(im: np.ndarray) -> dict:
    """本地方向检测内部实现：返回角度、置信度、依据与候选打分。"""
    if im is None or getattr(im, "size", 0) == 0:
        return {"angle": 0, "confidence": 0.0, "basis": ["empty"], "scores": {}}

    g = _to_gray(im)
    roi = _paper_roi(g)
    bw = _text_mask(roi)
    if _is_blank(g, bw):
        return {"angle": 0, "confidence": 0.0, "basis": ["blank"], "scores": {}}

    # 比较水平候选(0)与横躺候选(90)的行骨架清晰度，区分横排（0/180）与横躺（90/270）。
    s0 = _line_direction_score(bw)
    s90 = _line_direction_score(_rotate_mask(bw, 90))
    horiz = s0 >= s90
    candidates = (0, 180) if horiz else (90, 270)

    detail: dict[int, dict] = {}
    for angle in candidates:
        mask = _rotate_mask(bw, angle)
        detail[angle] = _candidate_score(mask)

    ordered = sorted(detail.items(), key=lambda kv: kv[1]["score"], reverse=True)
    best_angle, best = ordered[0]
    second_score = ordered[1][1]["score"] if len(ordered) > 1 else best["score"]

    # 置信度：前两名分差归一化到 0~1；对齐/标题被门控（弱信号）时整体降置信。
    gap = max(0.0, best["score"] - second_score)
    confidence = float(np.clip(gap / (1.0 + abs(second_score)), 0.0, 1.0))
    if abs(best["align_raw"]) < _ALIGN_MIN and abs(best["heading"]) < 0.15:
        confidence *= 0.5

    basis: list[str] = ["line_direction"]
    if abs(best["align"]) >= 1e-6:
        basis.append("alignment")
    if abs(best["heading"]) >= 0.15:
        basis.append("heading_position")
    if abs(best["pref"]) >= 0.1:
        basis.append("profile")

    return {
        "angle": int(best_angle),
        "confidence": round(confidence, 3),
        "basis": basis,
        "scores": {int(k): round(v["score"], 4) for k, v in detail.items()},
    }


def detect_angle_info(im: np.ndarray) -> dict:
    """判断图像还需顺时针旋转多少度可使文字正向，并附带置信度与依据。

    Args:
        im: BGR 或灰度 ``np.ndarray``。

    Returns:
        ``{"angle": 0/90/180/270, "confidence": 0~1, "basis": [str...],
        "scores": {角度: 打分}}``。无明显文字/空白/低对比/非法输入时角度为 0、
        置信度 0。
    """
    return _detect_detail(im)


def detect_angle(im: np.ndarray) -> int:
    """判断图像还需顺时针旋转多少度可使文字正向。

    Returns:
        0 / 90 / 180 / 270。无明显文字、空白、低对比或非法输入时返回 ``0``。
        这是本地最佳猜测；证据不足时置信度低，请配合 :func:`fuse_orientation`。
    """
    return int(_detect_detail(im)["angle"])


def fuse_orientation(
    local_angle: int,
    local_conf: float = 0.5,
    model_angle: int | None = None,
    model_conf: float = 0.0,
) -> dict:
    """融合本地启发式方向与模型给出的方向。

    规则：模型角度合法（0/90/180/270）且 ``model_conf`` 不低于 0.55、且明显高于
    本地置信度时，优先采用模型方向；否则采用本地方向。非法输入回退 0。

    Args:
        local_angle: :func:`detect_angle` 的本地结果。
        local_conf: 本地置信度（来自 ``detect_angle_info``），0~1。
        model_angle: 模型【区域】/方向信息给出的需顺时针旋转角度；``None`` 忽略。
        model_conf: 模型方向置信度，0~1。

    Returns:
        ``{"angle": 融合后角度, "source": "model"|"local", "local_angle": int,
        "model_angle": int|None, "confidence": 0~1}``。
    """
    local_angle = int(local_angle) if local_angle in _VALID_ANGLES else 0
    model_angle = int(model_angle) if model_angle in _VALID_ANGLES else None
    local_conf = float(np.clip(local_conf, 0.0, 1.0))
    model_conf = float(np.clip(model_conf, 0.0, 1.0))

    use_model = (
        model_angle is not None
        and model_conf >= 0.55
        and model_conf >= local_conf + 0.10
    )
    if use_model:
        angle, source = model_angle, "model"  # type: ignore[assignment]
        confidence = model_conf
    else:
        angle, source = local_angle, "local"
        confidence = max(local_conf, model_conf if model_angle is not None else 0.0)

    return {
        "angle": int(angle),
        "source": source,
        "local_angle": local_angle,
        "model_angle": model_angle,
        "confidence": round(confidence, 3),
    }


def fix_orientation(im: np.ndarray) -> tuple[np.ndarray, int]:
    """把图像按本地 ``detect_angle`` 的结果摆正。

    Returns:
        ``(摆正后的图像, 旋转角度)``；角度为 0 时返回原图的拷贝。
    """
    if im is None or getattr(im, "size", 0) == 0:
        return im, 0
    angle = detect_angle(im)
    if angle == 0:
        return im.copy(), 0
    return cv2.rotate(im, _ROT_FLAGS[angle]), angle


def _is_squareish(cw: int, ch: int) -> bool:
    """判断题块是否接近 1:1 正方形（疑似误裁的奇怪方块）。"""
    if ch <= 0 or cw <= 0:
        return True
    aspect = cw / float(ch)
    return 0.85 <= aspect <= 1.18


def auto_region(im: np.ndarray) -> tuple[float, float, float, float] | None:
    """本地兜底定位“一道题”的归一化 bbox。

    思路：灰度 -> 自适应二值化（暗字）-> 水平方向闭运算把同一题的多行文字合并成
    文本块 -> 轮廓筛选（尺寸/宽高比/墨迹密度/排除近正方形与整页）-> 选面积与
    密度综合得分最高的合法块；结果外扩 2%。

    Returns:
        ``(x1, y1, x2, y2)``，归一化坐标 0~1；定位失败（无有效文本块、命中块近
        正方形/过小/几乎整页等）返回 ``None``。结果保证不是 ``(0, 0, 1, 1)``。
    """
    if im is None or getattr(im, "size", 0) == 0:
        return None
    g = _to_gray(im)
    h, w = g.shape
    if h < 24 or w < 24:
        return None

    bw = cv2.adaptiveThreshold(
        g, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
        cv2.THRESH_BINARY_INV, 31, 12,
    )

    # 水平核宽到一行字以上，纵向核覆盖题内行距，把一道题的若干行并成一块；
    # 核高明显小于题间距，避免相邻题目被并成整页。
    kh = max(20, w // 15)
    kv = max(20, h // 6)
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (kh, kv))
    merged = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, kernel)

    contours, _ = cv2.findContours(merged, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    best: tuple[int, int, int, int] | None = None
    best_score = -1.0

    for c in contours:
        x, y, cw, ch = cv2.boundingRect(c)
        if cw < 20 or ch < 16:
            continue
        # 几乎占满整页的块视为整页纸面，不作为“单题”
        if cw / w > 0.92 or ch / h > 0.92:
            continue
        if cw / w < 0.08 or ch / h < 0.05:
            continue
        # 近 1:1 正方形多为误裁的奇怪方块，拒绝
        if _is_squareish(cw, ch):
            continue
        roi = bw[y:y + ch, x:x + cw]
        density = float(roi.mean() / 255.0)
        if density < 0.02 or density > 0.90:
            continue
        score = float(cw * ch) * density
        if score > best_score:
            best_score, best = score, (x, y, cw, ch)

    if best is None:
        return None

    x, y, cw, ch = best
    padx, pady = 0.02, 0.02
    x1 = max(0.0, (x - padx * cw) / w)
    y1 = max(0.0, (y - pady * ch) / h)
    x2 = min(1.0, (x + cw + padx * cw) / w)
    y2 = min(1.0, (y + ch + pady * ch) / h)
    # 外扩 2% 后仍几乎占满整页的块视为定位失败
    if (x2 - x1) > 0.97 or (y2 - y1) > 0.97:
        return None
    # 外扩后接近正方形也兜底拒绝
    if _is_squareish(int((x2 - x1) * w), int((y2 - y1) * h)):
        return None
    return (float(x1), float(y1), float(x2), float(y2))


def crop_and_zoom(
    im: np.ndarray,
    region: tuple[float, float, float, float] | None,
    *,
    min_width: int = 560,
    max_height: int = 900,
    quality: int = 82,
) -> bytes | None:
    """按归一化 bbox 裁剪、外扩、放大、轻度锐化，返回 JPEG bytes。

    Args:
        im: BGR/灰度图像。
        region: ``auto_region`` 或模型【区域】给出的归一化 bbox；``None`` 时返回 None。
        min_width: 裁剪后宽度不足该值时放大到该宽度。
        max_height: 放大后高度上限，超出则按高度回压缩放。
        quality: JPEG 质量 1~100。

    Returns:
        JPEG 编码字节；裁剪区域过小（宽或高 < 24px）、输入非法或编码失败时返回 None。
    """
    if im is None or region is None:
        return None
    h, w = im.shape[:2]
    x1, y1, x2, y2 = region
    if x2 <= x1 or y2 <= y1:
        return None

    padx, pady = 0.025, 0.02
    # 先按归一化坐标取整像素，外扩量按裁剪块自身尺寸计算
    cx1 = int(np.clip(x1 * w, 0, w - 1))
    cy1 = int(np.clip(y1 * h, 0, h - 1))
    cx2 = int(np.clip(x2 * w, 1, w))
    cy2 = int(np.clip(y2 * h, 1, h))
    crop = im[cy1:cy2, cx1:cx2]
    ch, cw = crop.shape[:2]
    if cw < 24 or ch < 24:
        return None

    # 外扩 2.5% 宽 / 2% 高，钳回图像边界
    px = int(round(cw * padx))
    py = int(round(ch * pady))
    ex1 = max(0, cx1 - px)
    ey1 = max(0, cy1 - py)
    ex2 = min(w, cx2 + px)
    ey2 = min(h, cy2 + py)
    crop = im[ey1:ey2, ex1:ex2]
    ch, cw = crop.shape[:2]
    if cw < 24 or ch < 24:
        return None

    scale = 1.0
    if cw < min_width:
        scale = min_width / cw
    if ch * scale > max_height:
        scale = max_height / ch
    if scale > 1.0:
        crop = cv2.resize(
            crop, (int(cw * scale), int(ch * scale)),
            interpolation=cv2.INTER_CUBIC,
        )

    # 轻度锐化：原图 + 反掩膜
    blur = cv2.GaussianBlur(crop, (0, 0), 1.2)
    sharp = cv2.addWeighted(crop, 1.5, blur, -0.5, 0)

    ok, buf = cv2.imencode(
        ".jpg", sharp, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
    )
    if not ok:
        return None
    return buf.tobytes()


# ============================================================================
# 第七轮：连续角度估计（任意角度摆正）+ 完整题块二次校正 + 摆正后裁图
# 约定：所有“角度”均为“还需顺时针旋转多少度才能把文字行摆正”（-180~180，顺时针为正），
# 与旧版【方向】x 的语义一致（旧四档 0/90/180/270 继续可用）。
# ============================================================================

def _norm_deg(a: float) -> float:
    """把任意角度规范到 [-180, 180)。"""
    a = float(a)
    return ((a + 180.0) % 360.0) - 180.0


def _text_mask(im_bgr: np.ndarray) -> np.ndarray:
    """自适应阈值 + 连通域过滤，得到只保留文字笔画的二值掩码（去大块纸张/桌面/电脑）。"""
    if im_bgr is None or getattr(im_bgr, "size", 0) == 0:
        return np.zeros((1, 1), dtype=np.uint8)
    gray = _to_gray(im_bgr)
    h, w = gray.shape[:2]
    # 为速度限制在 ~1100px 宽内做阈值/形态分析；坐标最后按比例还原
    scale = min(1.0, 1100.0 / max(w, 1))
    if scale < 1.0:
        small = cv2.resize(gray, (max(1, int(w * scale)), max(1, int(h * scale))), interpolation=cv2.INTER_AREA)
    else:
        small = gray
    sh, sw = small.shape[:2]
    # 块大小随分辨率自适应（字符高度约为图像高度的 2%~4%）
    block = max(15, min(41, int(sh * 0.025) | 1))
    bw = cv2.adaptiveThreshold(small, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY_INV, block, 12)
    bw = (bw > 0).astype(np.uint8)
    n, lab, stats, _ = cv2.connectedComponentsWithStats(bw, 8)
    if n <= 1:
        return np.zeros((h, w), dtype=np.uint8)
    areas = stats[1:, cv2.CC_STAT_AREA]
    cw = stats[1:, cv2.CC_STAT_WIDTH]
    ch = stats[1:, cv2.CC_STAT_HEIGHT]
    max_area = max(80, int(sh * sw * 0.004))
    max_ch = max(12, int(sh * 0.12))
    max_cw = max(12, int(sw * 0.18))
    good = np.zeros(n, dtype=bool)
    good[1:] = (areas >= 4) & (areas <= max_area) & (ch <= max_ch) & (cw <= max_cw)
    keep = np.where(good)[0]
    m = np.isin(lab, keep).astype(np.uint8)
    if scale < 1.0:
        m = cv2.resize(m, (w, h), interpolation=cv2.INTER_NEAREST)
    return m


def rotate_bound(im_bgr: np.ndarray, angle_clockwise: float, border_value=None,
                 flags: int | None = None) -> np.ndarray:
    """按任意角度顺时针旋转并自动扩展画布（expand=True），四角用纸面色/白色填充，不切边。"""
    if im_bgr is None:
        return im_bgr
    ang = _norm_deg(angle_clockwise)
    if abs(ang) < 0.01:
        return im_bgr.copy()
    h, w = im_bgr.shape[:2]
    if border_value is None:
        # 用纸面色填充透明/黑边：取图像中高亮像素的中位色；没有则用白纸色
        try:
            g = cv2.cvtColor(im_bgr, cv2.COLOR_BGR2GRAY) if im_bgr.ndim == 3 else im_bgr
            ys, xs = np.where(g > 170)
            if len(ys) > 50:
                samp = im_bgr[ys[::max(1, len(ys) // 500)], xs[::max(1, len(xs) // 500)]]
                border_value = tuple(int(v) for v in np.median(samp, axis=0))
            else:
                border_value = (245, 245, 245) if im_bgr.ndim == 3 else 245
        except Exception:
            border_value = (245, 245, 245) if getattr(im_bgr, "ndim", 2) == 3 else 245
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), -ang, 1.0)  # OpenCV 正角=逆时针
    cos = abs(M[0, 0]); sin = abs(M[0, 1])
    nw = int(round(h * sin + w * cos))
    nh = int(round(h * cos + w * sin))
    M[0, 2] += nw / 2.0 - w / 2.0
    M[1, 2] += nh / 2.0 - h / 2.0
    if flags is None:
        flags = cv2.INTER_LANCZOS4 if hasattr(cv2, "INTER_LANCZOS4") else cv2.INTER_CUBIC
    return cv2.warpAffine(im_bgr, M, (max(1, nw), max(1, nh)), flags=flags,
                          borderMode=cv2.BORDER_CONSTANT, borderValue=border_value)


def _mask_skew_score(mask: np.ndarray, angle_clockwise: float) -> float:
    """给定文字掩码与“顺时针校正角”，返回水平投影集中度（越大越水平）。"""
    h, w = mask.shape[:2]
    M = cv2.getRotationMatrix2D((w / 2.0, h / 2.0), -angle_clockwise, 1.0)
    cos = abs(M[0, 0]); sin = abs(M[0, 1])
    nw = int(round(h * sin + w * cos)); nh = int(round(h * cos + w * sin))
    M[0, 2] += nw / 2.0 - w / 2.0; M[1, 2] += nh / 2.0 - h / 2.0
    rot = cv2.warpAffine(mask, M, (max(1, nw), max(1, nh)), flags=cv2.INTER_NEAREST, borderValue=0)
    rows = rot.sum(axis=1).astype(np.float64)
    tot = float(rows.sum())
    if tot < 10:
        return 0.0
    return float(np.sum(rows * rows) / (tot * tot))


def estimate_skew_angle(im_bgr: np.ndarray, max_angle: float = 28.0,
                        coarse_step: float = 2.0, fine_step: float = 0.1) -> dict:
    """本地投影法估计精细倾斜角：先在 [-max_angle, max_angle] 粗搜，再 0.1° 精修。
    返回 {"angle": 需顺时针校正的角度, "confidence": 0~1, "method": "projection"}。
    """
    if im_bgr is None or getattr(im_bgr, "size", 0) == 0:
        return {"angle": 0.0, "confidence": 0.0, "method": "none"}
    # 性能：先按比例缩到长边 <= 480 再取文字掩码与做投影搜索（角度与分辨率无关；4K 下 ~5× 提速）
    ih, iw = im_bgr.shape[:2]
    if max(ih, iw) > 480:
        sc0 = 480.0 / max(ih, iw)
        _im_small = cv2.resize(im_bgr, (max(1, int(iw * sc0)), max(1, int(ih * sc0))), interpolation=cv2.INTER_AREA)
    else:
        _im_small = im_bgr
    mask_s = _text_mask(_im_small)
    if int(mask_s.sum()) < 120:
        return {"angle": 0.0, "confidence": 0.0, "method": "projection"}
    angles = np.arange(-abs(max_angle), abs(max_angle) + 1e-6, coarse_step)
    scores = np.array([_mask_skew_score(mask_s, float(a)) for a in angles], dtype=np.float64)
    best_i = int(np.argmax(scores))
    best_coarse = float(angles[best_i])
    # 精修：在粗结果 ±1.2° 内 0.1° 搜索
    fine = np.arange(max(-abs(max_angle), best_coarse - 1.2), min(abs(max_angle), best_coarse + 1.2) + 1e-6, fine_step)
    fscores = np.array([_mask_skew_score(mask_s, float(a)) for a in fine], dtype=np.float64)
    fi = int(np.argmax(fscores))
    best = float(fine[fi])
    best_score = float(fscores[fi])
    med = float(np.median(scores)) if len(scores) else 0.0
    lo = float(np.min(scores)) if len(scores) else 0.0
    conf = max(0.0, min(1.0, (best_score - med) / (best_score - lo + 1e-9) * 0.75 if best_score > 0 else 0.0))
    # 倾斜非常小时（<0.35°）保持 0，避免把本身水平的图轻微抖动
    if abs(best) < 0.35:
        best = 0.0
    return {"angle": round(best, 2), "confidence": round(conf, 3), "method": "projection"}


def refine_skew_angle(im_bgr: np.ndarray, initial_angle: float, search: float = 3.0,
                      step: float = 0.1) -> dict:
    """在融合角度附近用同一投影法小幅精修（±search°）。"""
    if im_bgr is None or getattr(im_bgr, "size", 0) == 0:
        return {"angle": float(initial_angle or 0.0), "confidence": 0.0, "method": "refine"}
    ih, iw = im_bgr.shape[:2]
    if max(ih, iw) > 480:
        sc0 = 480.0 / max(ih, iw)
        _im_small = cv2.resize(im_bgr, (max(1, int(iw * sc0)), max(1, int(ih * sc0))), interpolation=cv2.INTER_AREA)
    else:
        _im_small = im_bgr
    mask = _text_mask(_im_small)
    if int(mask.sum()) < 120:
        return {"angle": _norm_deg(initial_angle or 0.0), "confidence": 0.0, "method": "refine"}
    init = _norm_deg(initial_angle or 0.0)
    cand = np.arange(init - search, init + search + 1e-6, step)
    scores = np.array([_mask_skew_score(mask, float(a)) for a in cand], dtype=np.float64)
    i = int(np.argmax(scores))
    best = float(cand[i])
    base = float(_mask_skew_score(mask, init))
    conf = max(0.0, min(1.0, (float(scores[i]) - base) / (float(scores[i]) + 1e-9) * 2.5 if scores[i] > 0 else 0.0))
    return {"angle": round(best, 2), "confidence": round(conf, 3), "method": "refine"}


def fuse_skew_angles(local_angle: float | None, local_conf: float,
                     model_angle: float | None, model_conf: float = 0.65) -> dict:
    """融合视觉模型连续角度与本地投影角；返回最终角度与依据。"""
    la = None if local_angle is None else _norm_deg(local_angle)
    ma = None if model_angle is None else _norm_deg(model_angle)
    lc = max(0.0, min(1.0, float(local_conf or 0.0)))
    mc = max(0.0, min(1.0, float(model_conf or 0.0)))
    if ma is None and la is None:
        return {"angle": 0.0, "source": "none", "local": la, "model": ma}
    if ma is None:
        return {"angle": la, "source": "local", "local": la, "model": ma}
    if la is None or lc < 0.08:
        return {"angle": ma, "source": "model", "local": la, "model": ma}
    diff = _norm_deg(ma - la)
    if abs(diff) <= 12.0:
        wl = 0.55 + 0.25 * lc
        wm = 0.25 + 0.25 * mc
        ang = _norm_deg((wl * la + wm * ma) / (wl + wm))
        src = "fused"
    elif abs(diff) >= 25.0:
        if lc >= 0.35:
            ang, src = la, "local(disagree)"
        else:
            ang, src = ma, "model(disagree)"
    else:
        ang, src = _norm_deg(la + 0.25 * diff), "fused(soft)"
    return {"angle": round(ang, 2), "source": src, "local": la, "model": ma}


def estimate_skew_with_model(im_bgr: np.ndarray, model_angle: float | None,
                             model_conf: float = 0.65) -> dict:
    """结合模型语义粗角度与本地投影精修，覆盖 0–360° 任意角度。

    本地投影只在 ±28° 内搜索，无法判断 90°/180°/270° 这类朝向，也不能正确
    覆盖 45° 以上的倾斜。这里以模型给出的顺时针校正角作为粗朝向，先把缩小图
    按模型角度转正，再在转正图上估计残余倾斜；最终角度 = 模型角 + 残余角。
    对 ≤28° 的常规小角度仍保留“本地+模型”融合，兼顾稳定性与精度。
    """
    if im_bgr is None or getattr(im_bgr, "size", 0) == 0:
        return {"angle": 0.0, "confidence": 0.0, "source": "none", "local": None,
                "model": model_angle, "final": 0.0}
    loc = estimate_skew_angle(im_bgr)
    if model_angle is None:
        la = float(loc.get("angle") or 0.0)
        return {"angle": la, "confidence": float(loc.get("confidence") or 0.0),
                "source": "local", "local": la, "model": None, "final": la,
                "rot": 0, "refined": la}
    ma = _norm_deg(float(model_angle))
    la = float(loc.get("angle") or 0.0)
    lc = float(loc.get("confidence") or 0.0)
    diff = _norm_deg(ma - la)
    # 常规小角度：沿用加权融合 + ±3° 精修
    if abs(ma) < 32.0 and abs(diff) < 25.0:
        fu = fuse_skew_angles(la, lc, ma, model_conf)
        base_angle = float(fu.get("angle") or 0.0)
        ra = float(refine_skew_angle(im_bgr, base_angle, search=3.0, step=0.1).get("angle", base_angle))
        final = ra if abs(((ra - base_angle + 180) % 360) - 180) <= 3.0 else base_angle
        return {"angle": final, "confidence": max(lc, 0.65), "source": fu.get("source"),
                "local": la, "local_conf": lc, "model": ma, "fused": base_angle,
                "refined": ra, "final": final, "rot": 0}
    # 大角度/换向：按模型角粗转缩小图 → 估计残余 → 相加
    h, w = im_bgr.shape[:2]
    sc = min(1.0, 480.0 / max(h, w))
    small = im_bgr if sc >= 0.999 else cv2.resize(
        im_bgr, (max(1, int(w * sc)), max(1, int(h * sc))), interpolation=cv2.INTER_AREA)
    corr = rotate_bound(small, ma)
    res = estimate_skew_angle(corr)
    total = _norm_deg(ma + float(res.get("angle") or 0.0))
    final = float(total)
    return {"angle": final, "confidence": max(float(res.get("confidence") or 0.0), 0.5),
            "source": "model_coarse+local_refine", "local": la, "local_conf": lc,
            "model": ma, "residual": float(res.get("angle") or 0.0),
            "residual_conf": float(res.get("confidence") or 0.0),
            "fused": final, "refined": final, "final": final, "rot": 0}


def _row_blocks(mask: np.ndarray, min_gap: int, min_h: int = 3):
    """按水平投影把文字掩码切成连续行块（行间空白 >= min_gap 才切块）。"""
    h, w = mask.shape[:2]
    rows = mask.sum(axis=1)
    if int(rows.sum()) < 30:
        return []
    nz = rows[rows > 0]
    thr = max(3, int(0.06 * float(np.percentile(nz, 95))))
    active = rows >= thr
    blocks = []
    y = 0
    while y < h:
        if not active[y]:
            y += 1
            continue
        y0 = y
        last = y
        while y < h:
            if active[y]:
                y += 1
                last = y
                continue
            # 看空白段长度
            g0 = y
            while y < h and not active[y]:
                y += 1
            if y - g0 >= min_gap or y >= h:
                break
        if last - y0 >= min_h:
            blocks.append([y0, last])
    return blocks



def _paper_bounds_near(im_bgr: np.ndarray, seed_px: tuple) -> tuple[int, int, int, int]:
    """从模型框所在区域向四周扫描纸面边界（亮且低纹理），把电脑/桌面排除在题块检测之外。"""
    h, w = im_bgr.shape[:2]
    g = cv2.cvtColor(im_bgr, cv2.COLOR_BGR2GRAY)
    sx1, sy1, sx2, sy2 = seed_px
    sx1, sy1 = max(0, min(w - 1, sx1)), max(0, min(h - 1, sy1))
    sx2, sy2 = max(sx1 + 1, min(w, sx2)), max(sy1 + 1, min(h, sy2))
    seed = g[sy1:sy2, sx1:sx2]
    med = float(np.median(seed)) if seed.size else 0.0
    # 暗图/夜间场景不做纸面分割，退回整图
    if med < 95.0:
        return 0, 0, w, h
    thr = max(115.0, 0.68 * med)
    band = g[sy1:sy2, :]
    col = np.median(band, axis=0)
    bright = col >= thr

    def scan_col(pos: int, step: int) -> int:
        run = 0
        x = max(0, min(w - 1, pos))
        while 0 <= x < w:
            if bright[x]:
                run = 0
            else:
                run += 1
                if run >= max(8, int(w * 0.01)):
                    return x - step * (run - 1)
            x += step
        return 0 if step < 0 else w - 1

    l = scan_col(sx1, -1)
    r = scan_col(min(w - 1, sx2), 1)
    if r - l < max(32, int(w * 0.12)):
        return 0, 0, w, h
    rows = np.median(g[:, l:r], axis=1)
    rb = rows >= thr

    def scan_row(pos: int, step: int) -> int:
        run = 0
        y = max(0, min(h - 1, pos))
        while 0 <= y < h:
            if rb[y]:
                run = 0
            else:
                run += 1
                if run >= max(8, int(h * 0.012)):
                    return y - step * (run - 1)
            y += step
        return 0 if step < 0 else h - 1

    t = scan_row(sy1, -1)
    b = scan_row(min(h - 1, sy2), 1)
    if b - t < max(24, int(h * 0.08)):
        return 0, 0, w, h
    return l, t, r + 1, b + 1


def expand_region_to_block(im_bgr: np.ndarray, region, pad_frac: float = 0.03) -> tuple[tuple, dict]:
    """把模型给的【区域】二次校正成‘完整题块’归一化 bbox。

    步骤：文字掩码 → 行块分割 → 选与模型框重叠且文字量最大的题块（含题号到最后小问）
    → 左右取该题块全部行的文字外沿 → 四周加安全边距 → 边缘切字检测/二次外扩。
    若图中没有可识别文字（如纯色/纯几何测试图），退回模型框 + 合理外扩，不切边。
    """
    if im_bgr is None or region is None:
        return tuple(region) if region is not None else (0.0, 0.0, 1.0, 1.0), {"method": "none"}
    h, w = im_bgr.shape[:2]
    # 性能：4K 原图在长边 1400px 工作副本上做文字掩码/行块检测（归一化 bbox 不变），像素框按比例还原
    if max(h, w) > 1400:
        sc = 1400.0 / max(h, w)
        small = cv2.resize(im_bgr, (max(1, int(round(w * sc))), max(1, int(round(h * sc)))), interpolation=cv2.INTER_AREA)
        box_s, info_s = expand_region_to_block(small, region, pad_frac=pad_frac)
        if "pixel_box" in info_s:
            info_s["pixel_box"] = [int(round(v / sc)) for v in info_s["pixel_box"]]
        for k in ("block_x", "block_y"):
            if k in info_s:
                info_s[k] = [int(round(v / sc)) for v in info_s[k]]
        info_s["working_scale"] = round(float(sc), 4)
        return box_s, info_s
    rx1, ry1, rx2, ry2 = [float(v) for v in region]
    rx1, rx2 = sorted([max(0.0, min(1.0, rx1)), max(0.0, min(1.0, rx2))])
    ry1, ry2 = sorted([max(0.0, min(1.0, ry1)), max(0.0, min(1.0, ry2))])
    sx1, sy1, sx2, sy2 = int(rx1 * w), int(ry1 * h), max(int(rx1 * w) + 1, int(rx2 * w)), max(int(ry1 * h) + 1, int(ry2 * h))
    mask = _text_mask(im_bgr)
    pl, pt, pr, pb = _paper_bounds_near(im_bgr, (sx1, sy1, sx2, sy2))
    # 限制在模型框附近纸面内（排除左侧电脑、桌面等无关纹理）
    padpx = max(6, int(round(min(w, h) * 0.008)))
    win = np.zeros_like(mask)
    wx1, wy1 = min(w, pl + padpx), min(h, pt + padpx)
    wx2, wy2 = max(wx1, pr - padpx), max(wy1, pb - padpx)
    win[wy1:wy2, wx1:wx2] = 1
    mask = mask & win
    min_gap = max(5, int(round(h * 0.006)))
    blocks = _row_blocks(mask, min_gap)
    seed_cy1, seed_cy2 = sy1, sy2
    candidates = []
    for b in blocks:
        y0, y1 = b
        ov = max(0, min(y1, seed_cy2) - max(y0, seed_cy1))
        if ov > 0 or (y0 >= seed_cy1 and y1 <= seed_cy2):
            sub = mask[y0:y1]
            ink = int(sub.sum())
            csum = sub.sum(axis=0)
            xs = np.where(csum >= max(2, int(0.03 * float(csum.max() or 1))))[0]
            if len(xs) == 0:
                xs = np.where(csum > 0)[0]
            if len(xs) == 0:
                continue
            x_span = int(xs.max() - xs.min())
            ov_frac = ov / max(1.0, float(y1 - y0))
            candidates.append({"y0": y0, "y1": y1, "x0": int(xs.min()), "x1": int(xs.max()),
                               "ink": ink, "ov_frac": round(ov_frac, 3),
                               "score": ink * (0.25 + 1.6 * ov_frac) * (0.5 + min(1.0, x_span / max(1.0, w * 0.25)))})
    info = {"method": "fallback_pad", "blocks": len(blocks), "angle_trimmed": False}
    if candidates:
        # 选与模型框重叠、文字量/宽度综合最大的题块
        best = max(candidates, key=lambda c: c["score"])
        # 若相邻题块与 best 的行间隙很小（<=2*min_gap）且也大量覆盖模型框，则并入（多行题被切成多块的情况）
        bx1, by1, bx2, by2 = best["x0"], best["y0"], best["x1"], best["y1"]
        # 先把所有与模型框显著重叠的行块并入（一道题通常由多行构成，行间距可能远大于
        # 2*min_gap；旧逻辑只合并极小间隙，导致一次只裁到一行）。
        top_limit = max(0, sy1 - int(round(h * 0.03)))
        bottom_limit = min(h, sy2 + int(round(h * 0.08)))
        gap_ok = max(2 * min_gap, int(round(h * 0.012)))
        neighbor_gap = max(gap_ok, int(round(h * 0.03)))
        selected_ys = {(by1, by2)}
        for b in blocks:
            y0, y1 = b
            ov = max(0, min(y1, seed_cy2) - max(y0, seed_cy1))
            ov_frac = ov / max(1.0, float(y1 - y0))
            if ov_frac >= 0.25:
                selected_ys.add((y0, y1))
        # 再向上下吸收与已选题块相邻的续行（限制在模型框上下安全范围内，避免黏到上一题）
        changed = True
        while changed:
            changed = False
            cur_y1 = min(v[0] for v in selected_ys)
            cur_y2 = max(v[1] for v in selected_ys)
            for y0, y1 in blocks:
                if (y0, y1) in selected_ys:
                    continue
                gap = max(cur_y1 - y1, y0 - cur_y2, 0)
                if gap <= neighbor_gap and y0 >= top_limit and y1 <= bottom_limit:
                    selected_ys.add((y0, y1))
                    changed = True
        by1 = min(v[0] for v in selected_ys)
        by2 = max(v[1] for v in selected_ys)
        by1 = max(by1, top_limit)
        by2 = max(by1 + 1, min(by2, bottom_limit))
        # 在合并后的 y 范围内，重新取文字列外沿（忽略 3% 以下零星污点/纸边）
        sub = mask[by1:by2]
        csum = sub.sum(axis=0)
        xs = np.where(csum >= max(2, int(0.03 * float(csum.max() or 1))))[0]
        if len(xs):
            bx1, bx2 = int(xs.min()), int(xs.max())
        bw, bh = max(1, bx2 - bx1), max(1, by2 - by1)
        px = max(int(round(w * 0.015)), int(round(bw * pad_frac)))
        py = max(int(round(h * 0.010)), int(round(bh * pad_frac)))
        ex1, ey1, ex2, ey2 = bx1 - px, by1 - py, bx2 + px, by2 + py
        info.update({"method": "text_block", "block_x": [bx1, bx2], "block_y": [by1, by2],
                     "n_candidates": len(candidates)})
    else:
        # 兜底：模型框外扩 + 至少保留较大的区域（宁可稍大勿切题）
        bw, bh = max(1, sx2 - sx1), max(1, sy2 - sy1)
        ex1 = sx1 - max(int(w * 0.06), int(bw * 0.25))
        ey1 = sy1 - max(int(h * 0.03), int(bh * 0.15))
        ex2 = sx2 + max(int(w * 0.06), int(bw * 0.25))
        ey2 = sy2 + max(int(h * 0.03), int(bh * 0.15))
        info.update({"method": "fallback_pad"})
    # 兜底模式下保留模型框；文字题块模式下以完整题块为准（避免把题块外的旧手写捎进来）
    if info["method"] != "text_block":
        ex1, ey1 = min(ex1, sx1), min(ey1, sy1)
        ex2, ey2 = max(ex2, sx2), max(ey2, sy2)
    # 边缘切字检测：若边界内 4px 仍有文字墨迹且边界外还有空间，再外扩 2.5% 一次
    def _border_ink(xa, ya, xb, yb):
        xa, ya, xb, yb = max(0, xa), max(0, ya), min(w, xb), min(h, yb)
        sub = mask[ya:yb, xa:xb]
        if sub.size == 0:
            return False
        st = max(2, int(round(min(w, h) * 0.004)))
        hits = 0
        if sub[:, :st].sum() > 0: hits += 1
        if sub[:, -st:].sum() > 0: hits += 1
        if sub[:st, :].sum() > 0: hits += 1
        if sub[-st:, :].sum() > 0: hits += 1
        return hits > 0
    cut_before = _border_ink(ex1, ey1, ex2, ey2)
    if cut_before and info["method"] == "text_block":
        mx, my = int(w * 0.02), int(h * 0.008)
        ex1, ey1, ex2, ey2 = ex1 - mx, ey1 - my, ex2 + mx, ey2 + my
    ex1, ey1 = max(pl, ex1), max(pt, ey1)
    ex2, ey2 = min(pr, ex2), min(pb, ey2)
    if ex2 - ex1 < 32 or ey2 - ey1 < 24:
        return (rx1, ry1, rx2, ry2), info
    box = (round(ex1 / w, 5), round(ey1 / h, 5), round(ex2 / w, 5), round(ey2 / h, 5))
    info["pixel_box"] = [int(ex1), int(ey1), int(ex2), int(ey2)]
    info["cut_ink_before"] = bool(cut_before)
    info["cut_ink_after"] = bool(_border_ink(ex1, ey1, ex2, ey2))
    return box, info


def deskew_question_image(im_bgr: np.ndarray, region, angle_clockwise: float = 0.0, *,
                          min_width: int = 900, max_height: int = 1600,
                          quality: int = 93, pad_frac: float = 0.03) -> tuple[bytes | None, dict]:
    """先二次校正完整题块，再按任意角度摆正（expand=True 白/纸色填充），再轻裁到题块+安全边距。
    返回 (JPEG bytes, meta)。meta 含 angle_deg/final_box/method/width/height。
    """
    if im_bgr is None or region is None:
        return None, {"error": "no_image_or_region"}
    h, w = im_bgr.shape[:2]
    box, bmeta = expand_region_to_block(im_bgr, region, pad_frac=pad_frac)
    x1, y1, x2, y2 = [int(round(box[0] * w)), int(round(box[1] * h)), int(round(box[2] * w)), int(round(box[3] * h))]
    x1, y1 = max(0, x1), max(0, y1)
    x2, y2 = min(w, x2), min(h, y2)
    if x2 - x1 < 24 or y2 - y1 < 24:
        return None, {"error": "region_too_small", **bmeta}
    crop = im_bgr[y1:y2, x1:x2].copy()
    # 性能：旋转前先把工作副本限制在目标输出高度以内（4K 大块用 LANCZOS 旋转 0.9s→约 0.3s），
    # 输出本来最多 max_height，提前缩放不损失交付清晰度。
    _ch0, _cw0 = crop.shape[:2]
    _pre = min(1.0, float(max_height) / float(max(1, max(_ch0, _cw0))))
    if _pre < 0.98:
        crop = cv2.resize(crop, (max(1, int(round(_cw0 * _pre))), max(1, int(round(_ch0 * _pre)))),
                          interpolation=cv2.INTER_AREA)
    ang = _norm_deg(angle_clockwise or 0.0)
    # 无文字/纯色测试图：保持旧版“按框裁剪 + 旋转”的行为（不 trim，避免把几何题图形裁坏）
    no_text = bmeta.get("method") == "fallback_pad"
    if abs(ang) >= 0.05:
        # 旋转用 INTER_CUBIC：文字边缘足够锐利，较 LANCZOS4 在 Intel 4 核上约快 2 倍
        rot = rotate_bound(crop, ang, flags=cv2.INTER_CUBIC)
    else:
        rot = crop
    if not no_text:
        # 旋转后再次用文字投影裁掉四角空白（保留 3% 安全边距）；若检测异常则保留整个旋转画布
        rm = _text_mask(rot)
        blocks = _row_blocks(rm, max(5, int(round(rot.shape[0] * 0.006))))
        if blocks:
            ty1 = min(b[0] for b in blocks); ty2 = max(b[1] for b in blocks)
            sub = rm[ty1:ty2]
            xs = np.where(sub.sum(axis=0) > 0)[0]
            if len(xs):
                tx1, tx2 = int(xs.min()), int(xs.max())
                padx = max(8, int(round(rot.shape[1] * 0.025)), int(round((tx2 - tx1) * 0.03)))
                pady = max(8, int(round(rot.shape[0] * 0.015)), int(round((ty2 - ty1) * 0.03)))
                nx1, ny1 = max(0, tx1 - padx), max(0, ty1 - pady)
                nx2, ny2 = min(rot.shape[1], tx2 + padx), min(rot.shape[0], ty2 + pady)
                if nx2 - nx1 >= 32 and ny2 - ny1 >= 24:
                    # 检查裁后边缘仍无字：若边缘仍有墨迹则保留整个旋转画布，宁大勿切
                    edge_strip = max(2, int(round(min(rot.shape[:2]) * 0.003)))
                    sub2 = rm[ny1:ny2, nx1:nx2]
                    edge_ink = (sub2[:, :edge_strip].sum() > 0 or sub2[:, -edge_strip:].sum() > 0 or
                                sub2[:edge_strip, :].sum() > 0 or sub2[-edge_strip:, :].sum() > 0)
                    if not edge_ink:
                        rot = rot[ny1:ny2, nx1:nx2]
    # 适度放大/限制高度：Lanczos/Cubic；轻微锐化仅在小幅放大时做，避免光晕
    ch, cw = rot.shape[:2]
    scale = 1.0
    if cw < min_width:
        scale = min_width / max(1, cw)
    if ch * scale > max_height:
        scale = max_height / max(1, ch)
    if abs(scale - 1.0) > 0.01:
        interp = cv2.INTER_LANCZOS4 if hasattr(cv2, "INTER_LANCZOS4") else cv2.INTER_CUBIC
        rot = cv2.resize(rot, (max(1, int(round(cw * scale))), max(1, int(round(ch * scale)))), interpolation=interp)
        if scale > 1.05:
            blur = cv2.GaussianBlur(rot, (0, 0), 0.9)
            rot = cv2.addWeighted(rot, 1.18, blur, -0.18, 0)
    ok, buf = cv2.imencode(".jpg", rot, [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)])
    if not ok:
        return None, {"error": "encode_failed", **bmeta}
    meta = {"angle_deg": round(ang, 2), "final_box": [round(v, 5) for v in box],
            "method": bmeta.get("method"), "width": int(rot.shape[1]), "height": int(rot.shape[0]),
            "cut_ink_before": bmeta.get("cut_ink_before"), "cut_ink_after": bmeta.get("cut_ink_after"),
            "block_y": bmeta.get("block_y"), "block_x": bmeta.get("block_x")}
    return buf.tobytes(), meta
