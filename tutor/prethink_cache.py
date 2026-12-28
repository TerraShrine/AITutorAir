"""prethink_cache.py — 待机期帧缓存 + 预思考缓存（纯离线、纯逻辑，不联网、不调模型）。

r11 问题 3 的本地支撑模块：

- 待机时持续记录最新高分辨率帧（``record_frame``），唤醒到来时直接复用，
  跳过“等收音结束 → 再抓一帧 → 再冷启动”的串行等待；
- 后台观察得到的题目思路/提示/草稿在待机期就预生成并按题号缓存（``prepare``），
  提问到来时 ``match`` 命中即复用，命中记录可统计命中率；
- 所有条目带时间戳与 TTL，过期自动失效；线程安全，便于后台线程写、问答线程读。

本模块不依赖 Qt / cv2 / 网络；题号归一化复用 ``background_observer`` 的规则。
"""
from __future__ import annotations

import threading
import time
from typing import Any, Optional

try:
    import background_observer as _bo
    _normalize = _bo.normalize_question_id
    _extract = _bo.extract_question_ids
except Exception:  # pragma: no cover - 兜底：模块缺失时用内置简易规则
    import re

    def _normalize(value: Any) -> str:
        s = str(value or "").strip()
        m = re.search(r"第\s*([0-9]{1,3})\s*题", s)
        if m:
            return m.group(1)
        m = re.search(r"(?<!\d)([0-9]{1,3})(?!\d)", s)
        return m.group(1) if m else s[:16]

    def _extract(text: str) -> list[str]:
        return [_normalize(m.group(0)) for m in re.finditer(r"第\s*[0-9]{1,3}\s*题", str(text or ""))]


class PrethinkCache:
    """待机帧缓存 + 预思考思路缓存。"""

    def __init__(self, ttl_s: float = 300.0, max_entries: int = 16) -> None:
        self._lock = threading.RLock()
        self._entries: dict[str, dict[str, Any]] = {}
        self._latest_frame: dict[str, Any] | None = None
        self.ttl_s = float(ttl_s)
        self.max_entries = int(max_entries)
        self._hits = 0
        self._misses = 0

    # ---- 帧缓存 -----------------------------------------------------------
    def record_frame(self, frame_b64: str, qid: str = "", sharp: float = 0.0,
                     now: Optional[float] = None) -> None:
        """记录待机期最新一帧；frame_b64 为 JPEG base64（不带 data: 前缀亦可）。"""
        if not frame_b64:
            return
        t = time.time() if now is None else float(now)
        with self._lock:
            self._latest_frame = {"b64": str(frame_b64), "qid": _normalize(qid),
                                  "sharp": float(sharp or 0.0), "ts": t}

    def latest_frame(self, now: Optional[float] = None, max_age_s: float = 30.0) -> dict[str, Any] | None:
        """返回仍在有效期内的最新帧；过期或无帧返回 None。"""
        t = time.time() if now is None else float(now)
        with self._lock:
            fr = self._latest_frame
            if not fr:
                return None
            if t - float(fr.get("ts") or 0.0) > max_age_s:
                return None
            return dict(fr)

    # ---- 预思考条目 -------------------------------------------------------
    def prepare(self, question: str, ideas: Optional[list[str]] = None,
                quick_hint: str = "", thought: str = "", stuck: str = "",
                frame_b64: str = "", now: Optional[float] = None) -> dict[str, Any]:
        """把一条待机期预思考写入缓存（按题号归一化去重/覆盖）。"""
        t = time.time() if now is None else float(now)
        qid = _normalize(question)
        ideas = [str(x).strip() for x in (ideas or []) if str(x).strip()][:4]
        entry: dict[str, Any] = {
            "id": qid,
            "ideas": ideas,
            "quick_hint": str(quick_hint or "").strip()[:140],
            "thought": str(thought or "").strip()[:120],
            "stuck": str(stuck or "").strip()[:120],
            "frame_b64": str(frame_b64 or ""),
            "prepared_at": t,
            "hit_count": 0,
        }
        with self._lock:
            self._entries[qid] = entry
            if len(self._entries) > self.max_entries:
                # 淘汰最久未命中/最早准备的条目
                old = sorted(self._entries.values(),
                             key=lambda r: (r.get("hit_count", 0), r.get("prepared_at", 0.0)))
                for rec in old[:len(self._entries) - self.max_entries]:
                    self._entries.pop(rec["id"], None)
            return dict(entry)

    def _fresh(self, rec: dict[str, Any], now: float) -> bool:
        return (now - float(rec.get("prepared_at") or 0.0)) <= self.ttl_s

    def match(self, question: str, now: Optional[float] = None) -> dict[str, Any] | None:
        """按题号匹配一条仍在 TTL 内的预思考；未命中返回 None（不计入 miss 计数）。"""
        t = time.time() if now is None else float(now)
        ids = _extract(question) or [_normalize(question)]
        with self._lock:
            matched = [qid for qid in ids if qid]
            for qid in matched:
                rec = self._entries.get(qid)
                if rec and self._fresh(rec, t):
                    return dict(rec)
            # 能识别出题号但都没命中：不退回其他条目，避免把上一题思路误当新题命中
            if matched:
                return None
            # 完全无法识别题号：才退回最新准备的一条（沿用 focus 题）
            fresh = [r for r in self._entries.values() if self._fresh(r, t)]
            if fresh:
                fresh.sort(key=lambda r: float(r.get("prepared_at") or 0.0), reverse=True)
                return dict(fresh[0])
            return None

    def mark_hit(self, question: str) -> None:
        qid = _normalize(question)
        with self._lock:
            rec = self._entries.get(qid)
            if rec:
                rec["hit_count"] = int(rec.get("hit_count") or 0) + 1
            self._hits += 1
            return
        self._misses += 1

    def miss(self) -> None:
        with self._lock:
            self._misses += 1

    def stats(self, now: Optional[float] = None) -> dict[str, Any]:
        t = time.time() if now is None else float(now)
        with self._lock:
            total = self._hits + self._misses
            hit_rate = round(self._hits / total, 3) if total else 0.0
            fresh = [r for r in self._entries.values() if self._fresh(r, t)]
            fr = self._latest_frame
            frame_age = round(t - float(fr["ts"]), 2) if fr else None
            return {
                "entries": len(fresh),
                "hits": self._hits,
                "misses": self._misses,
                "hit_rate": hit_rate,
                "frame_cached": bool(fr),
                "frame_age_s": frame_age,
            }
