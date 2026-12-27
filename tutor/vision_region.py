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
