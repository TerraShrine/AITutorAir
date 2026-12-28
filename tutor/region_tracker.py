"""region_tracker.py — 单题 ROI 跟踪/兜底状态机（纯离线，cv2 + vision_region）。

r11 问题 1：右侧“识别出的题干区域”要稳定显示紧贴当前题目的一整块清晰题区，
定位/OCR 偶发失败时可靠降级，绝不空白、绝不一直留旧图、绝不把整页说成完整题块。

状态机每帧 ``update(im, focus_qid)`` 返回::

    {
      "status": "ok" | "fallback_last" | "retry" | "occluded" | "skewed" | "blank" | "no_block",
      "badge": 徽标文案（如实标注：沿上一帧 / 重试中 / 检测到遮挡 / 检测到倾斜 …）,
      "region": (x1, y1, x2, y2) 归一化 bbox 或 None,
      "jpeg": 裁剪放大后的 JPEG bytes 或 None,
      "source": "local_block" | "last_good" | "none",
      "note": 说明文字,
      "quality": {...},
    }

降级链：本帧有效单题块 → 存为 last_good；本帧失败 → 优先沿用 last_good（标注“沿上一帧”），
无 last_good → 空白占位（status=retry/blank/no_block，source=none）。
"""
from __future__ import annotations

import time
from typing import Any, Optional

import cv2
import numpy as np

try:
    import vision_region as vr
except Exception:  # pragma: no cover
    vr = None

# 整页/过大框判定阈值（归一化）
_WHOLE_X = 0.92
_WHOLE_Y = 0.92
# 单题块纵向跨度上限：超过则视为多题被并成一块，拒绝当单题
_MAX_BLOCK_H = 0.72
_MIN_BLOCK_W = 0.10
_MIN_BLOCK_H = 0.05


def _to_gray(im: np.ndarray) -> np.ndarray:
    if im.ndim == 2:
        return im
    return cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)


def analyze_quality(im: np.ndarray) -> dict[str, Any]:
    """粗判帧质量：空白/遮挡/模糊/倾斜。"""
    out: dict[str, Any] = {"blank": False, "occluded": False, "sharp": 0.0,
                           "ink_ratio": 0.0, "dark_ratio": 0.0, "skew_deg": 0.0,
                           "skew_conf": 0.0}
    if im is None or getattr(im, "size", 0) == 0:
        out["blank"] = True
        return out
    g = _to_gray(im)
    h, w = g.shape[:2]
    ink = (g < 150).astype(np.uint8)
    out["ink_ratio"] = float(ink.mean())
    out["dark_ratio"] = float((g < 60).mean())
    out["sharp"] = float(cv2.Laplacian(g, cv2.CV_32F).var())
    if g.mean() < 18.0 or out["ink_ratio"] < 0.0025:
        out["blank"] = True
        return out
    # 遮挡：大块暗色连通域占比过高（手指/异物压住纸面）
    dark = (g < 70).astype(np.uint8) * 255
    n, _, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    max_ratio = 0.0
    if n > 1:
        max_ratio = float(stats[1:, cv2.CC_STAT_AREA].max()) / float(h * w)
    if out["dark_ratio"] > 0.25 or max_ratio > 0.12:
        out["occluded"] = True
    # 倾斜估计（本地投影法，vision_region 提供）
    if vr is not None and hasattr(vr, "estimate_skew_angle"):
        try:
            sk = vr.estimate_skew_angle(im)
            out["skew_deg"] = float(sk.get("angle") or 0.0)
            out["skew_conf"] = float(sk.get("confidence") or 0.0)
        except Exception:
            pass
    return out


def _split_row_blocks(im: np.ndarray) -> list[dict[str, Any]]:
    """按文字行块切分，并把同一道题的相邻行（小行距）聚成一个题块候选。"""
    if vr is None:
        return []
    g = _to_gray(im)
    h, w = g.shape[:2]
    mask = vr._text_mask(im)
    min_gap = max(5, int(round(h * 0.006)))
    rows = vr._row_blocks(mask, min_gap)
    if not rows:
        return []
    # 同一题内多行间距小；题与题之间的留白更大，按簇间隙聚类
    cluster_gap = max(24, int(round(h * 0.035)))
    clusters: list[list[list[int]]] = [[rows[0]]]
    for b in rows[1:]:
        if b[0] - clusters[-1][-1][1] <= cluster_gap:
            clusters[-1].append(b)
        else:
            clusters.append([b])
    out: list[dict[str, Any]] = []
    for cl in clusters:
        y0, y1 = cl[0][0], cl[-1][1]
        sub = mask[y0:y1]
        ink = int(sub.sum())
        if ink <= 0:
            continue
        csum = sub.sum(axis=0)
        xs = np.where(csum >= max(2, int(0.03 * float(csum.max() or 1))))[0]
        if len(xs) == 0:
            continue
        x0, x1 = int(xs.min()), int(xs.max())
        bw = (x1 - x0) / float(w)
        bh = (y1 - y0) / float(h)
        if bw < _MIN_BLOCK_W or bh < _MIN_BLOCK_H:
            continue
        out.append({
            "region": (x0 / w, y0 / h, x1 / w, y1 / h),
            "ink": ink, "bw": bw, "bh": bh,
            "score": ink * bw,
        })
    return out


def _is_reasonable(block: dict[str, Any]) -> bool:
    if block["bw"] > _WHOLE_X or block["bh"] > _WHOLE_Y:
        return False
    if block["bh"] > _MAX_BLOCK_H:
        return False  # 多题被并成一块，不能当单题
    ar = block["bw"] / max(1e-6, block["bh"])
    if 0.85 <= ar <= 1.18:
        return False  # 近正方形误裁
    return True


class RegionTracker:
    """逐帧跟踪单题题区；失败沿用 last_good 并如实标注状态。"""

    def __init__(self, ttl_s: float = 20.0) -> None:
        self.ttl_s = float(ttl_s)
        self.last_good: dict[str, Any] | None = None
        self.status = "init"
        self.retry_count = 0

    def _keep_last(self, now: float) -> dict[str, Any] | None:
        if self.last_good is None:
            return None
        if now - float(self.last_good.get("ts") or 0.0) > self.ttl_s:
            return None
        return self.last_good

    def update(self, im: np.ndarray, focus_qid: str = "", now: Optional[float] = None,
               *, min_width: int = 560, max_height: int = 900, quality: int = 82) -> dict[str, Any]:
        t = time.time() if now is None else float(now)
        q = analyze_quality(im)

        def _fallback(status: str, badge: str, note: str) -> dict[str, Any]:
            last = self._keep_last(t)
            if last is not None:
                self.retry_count += 1
                return {"status": "fallback_last", "badge": badge, "region": last["region"],
                        "jpeg": last["jpeg"], "source": "last_good", "qid": last.get("qid", ""),
                        "note": note + "（沿用上一帧有效题区）", "quality": q}
            self.retry_count += 1
            return {"status": status, "badge": badge, "region": None, "jpeg": None,
                    "source": "none", "qid": "", "note": note, "quality": q}

        if q["blank"]:
            self.status = "blank"
            return _fallback("blank", "等待纸面", "画面无有效文字（空白/过暗）")

        if q["occluded"]:
            self.status = "occluded"
            return _fallback("occluded", "检测到遮挡", "画面存在大块遮挡（手指/异物），题区不可靠")

        skew_bad = abs(q["skew_deg"]) > 12.0 and q["skew_conf"] >= 0.25

        blocks = _split_row_blocks(im)
        ok_blocks = [b for b in blocks if _is_reasonable(b)]
        # focus_qid 无法在纯视觉层与题号文本匹配时，按墨迹面积综合分挑最像单题的一块
        ok_blocks.sort(key=lambda b: b["score"], reverse=True)

        if not ok_blocks:
            self.status = "no_block"
            badge = "检测到倾斜" if skew_bad else "未定位到单题"
            note = "未切出独立单题块（可能多题相连或题区合并）"
            if skew_bad:
                note = f"倾斜约 {q['skew_deg']:.1f}°，题区暂不可靠"
            return _fallback("retry", badge, note)

        best = ok_blocks[0]
        region = best["region"]
        jpeg: bytes | None = None
        if vr is not None and hasattr(vr, "crop_and_zoom"):
            try:
                jpeg = vr.crop_and_zoom(im, region, min_width=min_width, max_height=max_height,
                                        quality=quality)
            except Exception:
                jpeg = None
        if jpeg is None:
            # 裁剪失败不能当成成功块，走降级
            self.status = "retry"
            return _fallback("retry", "重试中", "题区裁剪编码失败，重试下一帧")

        entry = {"region": region, "jpeg": jpeg, "qid": str(focus_qid or ""),
                 "ts": t, "quality": q}
        self.last_good = entry
        self.retry_count = 0
        if skew_bad:
            self.status = "skewed"
            badge = f"已定位题区 · 倾斜 {abs(q['skew_deg']):.1f}°"
            note = f"题区已框出，但画面倾斜约 {q['skew_deg']:.1f}°，建议摆正"
        else:
            self.status = "ok"
            badge = "已定位完整题"
            note = "本地题块定位成功"
        return {"status": self.status, "badge": badge, "region": region, "jpeg": jpeg,
                "source": "local_block", "qid": entry["qid"], "note": note, "quality": q}
