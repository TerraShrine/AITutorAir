"""自适应整张上传 / 超限时 overlap 分块 OCR + 去重拼接。

纯离线标准库 + numpy / opencv / Pillow；纯函数可测。``client_fn`` 是可注入回调，
便于离线测试与真实 API 测试分开：

    client_fn(jpeg: bytes, prompt: str) -> str

模块职责：
- ``plan_uploads``：按像素 / 字节阈值决定整张还是分块；分块时按 overlap 铺 tile，
  覆盖整图、边缘不遗漏；
- ``merge_tile_texts``：按 tile 顺序拼接 OCR 文本，仅对相邻块边界的连续重复行做保守去重；
- ``ocr_tiles_with``：逐块调用可注入回调；
- ``extract_whole_or_tiles``：先尝试整张；整张疑似尺寸 / 字节 / 413 / 400 超限时自动
  回退到 ``force_tiles`` 分块，逐块 OCR 后去重拼接。

注意：本模块不读取任何密钥、不联网；真实 API 调用由验收脚本注入 ``client_fn``。
"""

from __future__ import annotations

import re
from typing import Any, Callable, Optional, Sequence

import cv2
import numpy as np

# ---------------------------------------------------------------------------
# 常量与默认值
# ---------------------------------------------------------------------------

DEFAULT_MAX_SINGLE_PIXELS = 10_000_000
DEFAULT_TILE_W = 1800
DEFAULT_TILE_H = 1200
DEFAULT_OVERLAP = 0.20
DEFAULT_JPEG_QUALITY = 92

MIN_OVERLAP = 0.15
MAX_OVERLAP = 0.25

# 疑似“图片尺寸 / 字节超限”错误的判定标记（保守匹配，避免把普通业务 400 误判为超限）
_SIZE_MESSAGE_MARKERS = (
    "413",
    "too large",
    "image too large",
    "image size",
    "size limit",
    "payload too large",
    "request entity too large",
    "dimension",
    "dimensions",
    "resolution",
    "bytes",
    "尺寸",
    "大小超限",
    "图片过大",
    "分辨率",
    "像素",
)

_PROMPT_DEFAULT = "请完整抄录图片中所有文字（题号、题干、小问），逐行输出，不要解释，不要给答案。"


# ---------------------------------------------------------------------------
# 图像基础工具
# ---------------------------------------------------------------------------


def _as_bgr(im_bgr: np.ndarray) -> np.ndarray:
    """统一成 H×W×3 BGR；灰度图 / 带 alpha 图做最小转换。"""
    if not isinstance(im_bgr, np.ndarray):
        raise TypeError(f"im_bgr 必须是 numpy.ndarray，实际 {type(im_bgr)!r}")
    if im_bgr.ndim == 2:
        return cv2.cvtColor(im_bgr, cv2.COLOR_GRAY2BGR)
    if im_bgr.ndim == 3:
        if im_bgr.shape[2] == 4:
            return cv2.cvtColor(im_bgr, cv2.COLOR_BGRA2BGR)
        if im_bgr.shape[2] == 3:
            return im_bgr
    raise ValueError(f"无法识别的图像 shape: {im_bgr.shape}")


def encode_jpeg(im_bgr: np.ndarray, quality: int = DEFAULT_JPEG_QUALITY) -> bytes:
    """把 BGR 图像编码为 JPEG bytes。"""
    im = _as_bgr(im_bgr)
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, int(quality)])
    if not ok:
        raise RuntimeError("JPEG 编码失败")
    return buf.tobytes()


def _clamp_overlap(overlap: float) -> float:
    return min(max(float(overlap), MIN_OVERLAP), MAX_OVERLAP)


# ---------------------------------------------------------------------------
# 上传规划
# ---------------------------------------------------------------------------


def plan_uploads(
    im_bgr: np.ndarray,
    *,
    max_single_pixels: int = DEFAULT_MAX_SINGLE_PIXELS,
    max_single_bytes: Optional[int] = None,
    tile_w: int = DEFAULT_TILE_W,
    tile_h: int = DEFAULT_TILE_H,
    overlap: float = DEFAULT_OVERLAP,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
    force_tiles: bool = False,
) -> dict[str, Any]:
    """规划一次上传：整张或带重叠的 tile 列表。

    返回::

        {
          "mode": "whole" | "tiles",
          "reason": "...",
          "tiles": [{"bbox": [x1, y1, x2, y2], "jpeg": bytes, "index": i}],
          "overlap": 0.2,
        }

    判断顺序：``force_tiles`` → 像素阈值 → 字节阈值；都不超阈值则整张。
    overlap 被 clamp 到 [0.15, 0.25]。分块铺盖整图：首块从 (0,0) 起，末块贴齐
    右 / 下边缘，相邻块保留重叠带，边缘不遗漏。
    """
    im = _as_bgr(im_bgr)
    h, w = im.shape[:2]
    pixels = w * h
    whole_jpeg = encode_jpeg(im, jpeg_quality)
    overlap = _clamp_overlap(overlap)

    reasons: list[str] = []
    if force_tiles:
        mode = "tiles"
        reasons.append("force_tiles=True")
    elif pixels > max_single_pixels:
        mode = "tiles"
        reasons.append(f"pixels {pixels} > max_single_pixels {max_single_pixels}")
    elif max_single_bytes is not None and len(whole_jpeg) > max_single_bytes:
        mode = "tiles"
        reasons.append(f"whole jpeg {len(whole_jpeg)}B > max_single_bytes {max_single_bytes}B")
    else:
        mode = "whole"
        byte_note = (
            f"jpeg {len(whole_jpeg)}B <= max_single_bytes {max_single_bytes}B"
            if max_single_bytes is not None
            else f"jpeg {len(whole_jpeg)}B"
        )
        reasons.append(f"pixels {pixels} <= max_single_pixels {max_single_pixels}, {byte_note}")

    if mode == "whole":
        return {
            "mode": "whole",
            "reason": "; ".join(reasons),
            "tiles": [{"bbox": [0, 0, w, h], "jpeg": whole_jpeg, "index": 0}],
            "overlap": overlap,
        }

    step_x = max(1, round(tile_w * (1 - overlap)))
    step_y = max(1, round(tile_h * (1 - overlap)))

    def _starts(length: int, tile: int, step: int) -> list[int]:
        if length <= tile:
            return [0]
        last = max(0, length - tile)
        starts = list(range(0, last, step))
        if not starts or starts[-1] < last:
            starts.append(last)
        return sorted(set(starts))

    xs = _starts(w, tile_w, step_x)
    ys = _starts(h, tile_h, step_y)

    tiles: list[dict[str, Any]] = []
    index = 0
    for y1 in ys:
        y2 = min(y1 + tile_h, h)
        for x1 in xs:
            x2 = min(x1 + tile_w, w)
            crop = im[y1:y2, x1:x2]
            tiles.append(
                {
                    "bbox": [x1, y1, x2, y2],
                    "jpeg": encode_jpeg(crop, jpeg_quality),
                    "index": index,
                }
            )
            index += 1

    reasons.append(
        f"tile_w={tile_w}, tile_h={tile_h}, overlap={overlap:.2f}, "
        f"step_x={step_x}, step_y={step_y}, tile_count={len(tiles)}"
    )
    return {
        "mode": "tiles",
        "reason": "; ".join(reasons),
        "tiles": tiles,
        "overlap": overlap,
    }


# ---------------------------------------------------------------------------
# 文本拼接（保守去重）
# ---------------------------------------------------------------------------

_PUNCT_CHARS = "，。、：；（）()[]【】「」『』《》〈〉,.!?!?;:'\"’“”‘’—…·~～-—_"


def _normalize_line(line: str) -> str:
    """规范化一行：去空白、标点、转小写，仅用于比较，不用于输出。"""
    s = line.strip().lower()
    s = re.sub(r"\s+", "", s)
    return "".join(ch for ch in s if ch not in _PUNCT_CHARS)


def _line_overlap_match(a: str, b: str) -> bool:
    """边界两行是否视为同一行：规范化后相等，或一方是另一方的前缀 / 后缀。

    对应 OCR 被左右边缘裁切、一侧只识别出半行的保守场景；匹配后仍保留更长版本。
    """
    na, nb = _normalize_line(a), _normalize_line(b)
    if not na or not nb:
        return False
    return (na == nb or na.startswith(nb) or nb.startswith(na)
            or na.endswith(nb) or nb.endswith(na))


def _split_lines(text: str) -> list[str]:
    return [ln.strip() for ln in (text or "").splitlines() if ln.strip()]


def merge_tile_texts(texts: Sequence[str]) -> str:
    """按 tile 顺序拼接 OCR 文本。

    去重规则（保守，避免误删题内正常重复行）：
    - 只比较相邻两块的边界：B 块头部连续若干行与 A 块尾部连续若干行规范化后
      完全一致，才视为重叠区重复行并删除；
    - 块内部的重复行（含题内相同小问、相邻重复行）一律保留；
    - 匹配上的同一行若两侧版本长度不同，保留更长 / 更完整的版本；
    - 不丢行、不错序。
    """
    merged: list[str] = []
    for text in texts:
        cur = _split_lines(text)
        if not cur:
            continue
        if not merged:
            merged.extend(cur)
            continue

        # 找边界最长连续匹配 k。两种相邻方向都覆盖：
        # - 上下块：B 头部 vs A 尾部；
        # - 左右块：B 头部 vs A 头部（重叠带在两块顶部重复出现）。
        k_tail = 0
        k_head = 0
        max_k = min(len(merged), len(cur))
        for cand in range(max_k, 0, -1):
            if k_tail == 0 and all(
                _line_overlap_match(x, y)
                for x, y in zip(merged[-cand:], cur[:cand])
            ):
                k_tail = cand
            if k_head == 0 and all(
                _line_overlap_match(x, y)
                for x, y in zip(merged[:cand], cur[:cand])
            ):
                k_head = cand
        k = max(k_tail, k_head)
        matched_a = merged[:k] if k_head >= k_tail else merged[-k:]
        matched_b = cur[:k]

        for i in range(k):
            kept, incoming = matched_a[i], matched_b[i]
            # 保留更完整（更长）的版本；等长时保留先出现的 A 侧
            if len(incoming.strip()) > len(kept.strip()):
                if k_head >= k_tail:
                    merged[i] = incoming
                else:
                    merged[-k + i] = incoming

        merged.extend(cur[k:])

    return "\n".join(merged)


# ---------------------------------------------------------------------------
# OCR 回调与降级主流程
# ---------------------------------------------------------------------------


class _SizeLimitError(Exception):
    """内部占位：无需对外抛出。"""


def _is_size_limit_error(exc: BaseException) -> bool:
    """保守判断异常是否疑似“图片尺寸 / 字节 / 负载超限”。"""
    code = getattr(exc, "status_code", None) or getattr(exc, "status", None)
    if code == 413:
        return True
    msg = str(exc)
    low = msg.lower()
    if any(m in low for m in ("413", "payload too large", "request entity too large")):
        return True
    # 400 / 422 只有在消息同时提到尺寸 / 分辨率 / 字节等关键词时才算超限
    size_words = ("size", "dimension", "resolution", "bytes", "图像", "尺寸", "大小", "分辨率", "像素")
    if code in (400, 422) and any(w in low for w in size_words):
        return True
    return any(m in low for m in ("image too large", "image size", "size limit", "图片过大", "尺寸超限"))


def ocr_tiles_with(
    client_fn: Callable[[bytes, str], str],
    tiles: Sequence[dict[str, Any]],
    prompt: Optional[str] = None,
) -> list[dict[str, Any]]:
    """逐块调用 ``client_fn(jpeg, prompt)``；单块失败记录 error 但不中断其余块。

    返回 ``[{"index", "text", "error": None | str}, ...]``。
    """
    result: list[dict[str, Any]] = []
    for tile in tiles:
        try:
            text = client_fn(tile["jpeg"], prompt or _PROMPT_DEFAULT)
            result.append({"index": tile["index"], "text": text or "", "error": None})
        except Exception as exc:  # 单块失败隔离
            result.append(
                {"index": tile["index"], "text": "", "error": f"{type(exc).__name__}: {exc}"}
            )
    return result


def _run_tiles(
    plan: dict[str, Any],
    ask: str,
    client_fn: Callable[[bytes, str], str],
    whole_attempt: dict[str, Any],
    fallback_reason: Optional[str],
) -> dict[str, Any]:
    tile_texts = ocr_tiles_with(client_fn, plan["tiles"], ask)
    merged = merge_tile_texts([t["text"] for t in tile_texts])
    return {
        "mode": "tiles",
        "reason": plan["reason"] + (f"; fallback: {fallback_reason}" if fallback_reason else ""),
        "text": merged,
        "tiles": plan["tiles"],
        "tile_texts": tile_texts,
        "whole_attempt": whole_attempt,
        "meta": {
            "tile_count": len(plan["tiles"]),
            "overlap": plan["overlap"],
        },
    }


def extract_whole_or_tiles(
    im_bgr: np.ndarray,
    ask: str,
    client_fn: Callable[[bytes, str], str],
    *,
    max_single_pixels: int = DEFAULT_MAX_SINGLE_PIXELS,
    max_single_bytes: Optional[int] = None,
    tile_w: int = DEFAULT_TILE_W,
    tile_h: int = DEFAULT_TILE_H,
    overlap: float = DEFAULT_OVERLAP,
    jpeg_quality: int = DEFAULT_JPEG_QUALITY,
    force_tiles: bool = False,
) -> dict[str, Any]:
    """先尝试整张；疑似超限时自动回退分块 OCR + 去重拼接。

    - 阈值判断整张可接受时：先调一次 ``client_fn(whole_jpeg, ask)``；成功则
      ``mode="whole"``；抛错且疑似尺寸 / 字节 / 413 / 400 超限时，自动
      ``plan_uploads(force_tiles=True)`` 逐块 OCR 并拼接，``mode="tiles"``。
    - 阈值判断本就超限时：直接分块。
    - 非超限异常（鉴权、网络、业务 400 等）原样向上抛出，不伪装成功。

    返回::

        {
          "mode": "whole" | "tiles",
          "reason": str,
          "text": str,
          "tiles": [...],
          "tile_texts": [...],
          "whole_attempt": {"attempted", "ok", "error", "mode"},
          "meta": {...},
        }
    """
    im = _as_bgr(im_bgr)
    h, w = im.shape[:2]
    plan = plan_uploads(
        im,
        max_single_pixels=max_single_pixels,
        max_single_bytes=max_single_bytes,
        tile_w=tile_w,
        tile_h=tile_h,
        overlap=overlap,
        jpeg_quality=jpeg_quality,
        force_tiles=force_tiles,
    )

    whole_attempt: dict[str, Any] = {
        "attempted": False,
        "ok": False,
        "error": None,
        "mode": None,
    }

    whole_eligible = plan["mode"] == "whole" and not force_tiles

    if whole_eligible:
        whole = plan["tiles"][0]
        whole_attempt["attempted"] = True
        try:
            text = client_fn(whole["jpeg"], ask)
            whole_attempt["ok"] = True
            whole_attempt["mode"] = "whole"
            return {
                "mode": "whole",
                "reason": plan["reason"],
                "text": text or "",
                "tiles": plan["tiles"],
                "tile_texts": [{"index": 0, "text": text or "", "error": None}],
                "whole_attempt": whole_attempt,
                "meta": {"tile_count": 1, "whole_jpeg_bytes": len(whole["jpeg"])},
            }
        except Exception as exc:
            whole_attempt["error"] = f"{type(exc).__name__}: {exc}"
            if not _is_size_limit_error(exc):
                raise
            whole_attempt["mode"] = "fallback"
            fallback_plan = plan_uploads(
                im,
                max_single_pixels=max_single_pixels,
                max_single_bytes=max_single_bytes,
                tile_w=tile_w,
                tile_h=tile_h,
                overlap=overlap,
                jpeg_quality=jpeg_quality,
                force_tiles=True,
            )
            return _run_tiles(fallback_plan, ask, client_fn, whole_attempt, whole_attempt["error"])

    if plan["mode"] == "whole":
        # force_tiles=True 但阈值本可整张：直接按强制分块规划
        plan = plan_uploads(
            im,
            max_single_pixels=max_single_pixels,
            max_single_bytes=max_single_bytes,
            tile_w=tile_w,
            tile_h=tile_h,
            overlap=overlap,
            jpeg_quality=jpeg_quality,
            force_tiles=True,
        )

    return _run_tiles(plan, ask, client_fn, whole_attempt, None)
