"""Background study observer for AITutorAir.

The observer keeps a lightweight, local record of what is on the workbook:
which questions have been seen, how long the student has been on each one,
what the scratch work looks like, a behavioural guess (thinking / writing /
stuck / no idea), and a small set of pre-computed teaching angles prepared by
the background analysis.  Nothing here talks to the network; the board feeds
normalised analysis dictionaries into :class:`StudyTracker`.
"""
from __future__ import annotations

import json
import re
import time
from pathlib import Path
from typing import Any

OBSERVER_VERSION = 1
VALID_STATUS = ("observing", "thinking", "writing", "stuck", "no_idea", "solved", "unknown")

_CN_DIGITS = {"零": 0, "〇": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4,
              "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def _cn_to_int(s: str) -> int | None:
    s = s.strip()
    if not s:
        return None
    if all(ch in _CN_DIGITS for ch in s):
        # 单字或逐位写法（如 一八）
        if len(s) == 1:
            return _CN_DIGITS[s]
        v = 0
        for ch in s:
            v = v * 10 + _CN_DIGITS[ch]
        return v
    if "十" in s:
        left, _, right = s.partition("十")
        tens = _CN_DIGITS.get(left, 1) if left else 1
        ones = _CN_DIGITS.get(right, 0) if right else 0
        return tens * 10 + ones
    return None


def normalize_question_id(value: Any) -> str:
    """Return a compact question id such as ``18`` from ``第18题`` / ``18.``."""
    if value is None:
        return ""
    if isinstance(value, (int, float)):
        try:
            return str(int(value))
        except Exception:
            return ""
    s = str(value).strip()
    if not s:
        return ""
    m = re.search(r"第\s*([0-9]{1,3}|[一二三四五六七八九十百零〇两]{1,4})\s*题", s)
    if m:
        g = m.group(1)
        return g if g.isdigit() else str(_cn_to_int(g) or g)
    m = re.search(r"(?<!\d)([0-9]{1,3})(?!\d)", s)
    if m:
        return str(int(m.group(1)))
    g = re.sub(r"[题号第\s\.、（）()]", "", s)
    if g and all(ch in _CN_DIGITS or ch == "十" for ch in g):
        v = _cn_to_int(g)
        if v is not None:
            return str(v)
    return g[:16]


def extract_question_ids(text: str) -> list[str]:
    out: list[str] = []
    for m in re.finditer(r"第\s*([0-9]{1,3}|[一二三四五六七八九十百零〇两]{1,4})\s*题", str(text or "")):
        qid = normalize_question_id("第" + m.group(1) + "题")
        if qid and qid not in out:
            out.append(qid)
    return out


def _clean_text(value: Any, limit: int = 160) -> str:
    s = re.sub(r"\s+", " ", str(value or "")).strip()
    return s[:limit]


def _clean_angles(value: Any) -> list[str]:
    if isinstance(value, str):
        value = re.split(r"[\n；;]+", value)
    out: list[str] = []
    if isinstance(value, (list, tuple)):
        for item in value:
            s = _clean_text(item, 90)
            if s and s not in out:
                out.append(s)
            if len(out) >= 4:
                break
    return out


def parse_analysis(text: Any) -> dict[str, Any]:
    """Parse the background observer JSON returned by the model.

    Tolerates a fenced code block or a leading/trailing sentence.  Returns a
    normalised dictionary; never raises on malformed model output.
    """
    if isinstance(text, dict):
        raw = dict(text)
    else:
        s = str(text or "").strip()
        s = re.sub(r"^```(?:json)?\s*", "", s, flags=re.I)
        s = re.sub(r"\s*```$", "", s)
        raw = None
        try:
            raw = json.loads(s)
        except Exception:
            start, end = s.find("{"), s.rfind("}")
            if start >= 0 and end > start:
                try:
                    raw = json.loads(s[start:end + 1])
                except Exception:
                    raw = None
        if not isinstance(raw, dict):
            return {"page_visible": False, "page_title": "", "focus_question": "",
                    "progress_note": "", "questions": [], "parse_error": True}

    page_visible = raw.get("page_visible", True)
    if isinstance(page_visible, str):
        page_visible = page_visible.strip().lower() not in ("false", "0", "no", "否")
    page_visible = bool(page_visible)
    qs_raw = raw.get("questions") or []
    if isinstance(qs_raw, dict):
        qs_raw = [{"id": k, **(v if isinstance(v, dict) else {})} for k, v in qs_raw.items()]
    questions: list[dict[str, Any]] = []
    if isinstance(qs_raw, list):
        for i, item in enumerate(qs_raw[:12]):
            if not isinstance(item, dict):
                continue
            qid = normalize_question_id(item.get("id") or item.get("question") or item.get("number") or i + 1)
            if not qid:
                qid = str(i + 1)
            status = _clean_text(item.get("status"), 20).lower()
            if status not in VALID_STATUS:
                status = "unknown"
            try:
                conf = float(item.get("confidence", 0.5))
            except Exception:
                conf = 0.5
            angles = _clean_angles(item.get("angles") or item.get("approaches") or item.get("methods"))
            questions.append({
                "id": qid,
                "status": status,
                "scratch": _clean_text(item.get("scratch") or item.get("scratch_work"), 100),
                "thought": _clean_text(item.get("thought") or item.get("current_thought"), 100),
                "stuck": _clean_text(item.get("stuck") or item.get("stuck_point"), 100),
                "quick_hint": _clean_text(item.get("quick_hint") or item.get("first_hint"), 120),
                "angles": angles,
                "confidence": max(0.0, min(1.0, conf)),
            })
    focus = normalize_question_id(raw.get("focus_question") or raw.get("focus") or "")
    if page_visible and not focus and questions:
        focus = questions[0]["id"]
    return {
        "page_visible": page_visible,
        "page_title": _clean_text(raw.get("page_title") or raw.get("title"), 80),
        "focus_question": focus,
        "progress_note": _clean_text(raw.get("progress_note") or raw.get("progress"), 120),
        "questions": questions if page_visible else [],
    }


def _scratch_present(scratch: str) -> bool:
    s = scratch.strip().lower()
    return bool(s) and s not in ("无", "没有", "未见", "空白", "none", "n/a", "nan", "-", "—", "暂无")


class StudyTracker:
    """Local question/progress tracker plus pre-computed hint store."""

    def __init__(self, path: str | Path | None = None, *, max_questions: int = 16,
                 ttl_s: float = 300.0, reset_absent_s: float = 120.0) -> None:
        self.path = Path(path) if path else None
        self.max_questions = max_questions
        self.ttl_s = float(ttl_s)
        self.reset_absent_s = float(reset_absent_s)
        self._lock = __import__("threading").RLock()
        self.state: dict[str, Any] = {
            "version": OBSERVER_VERSION,
            "page_visible": False,
            "page_title": "",
            "focus_id": "",
            "progress_note": "",
            "questions": {},
            "updated_at": 0.0,
        }
        self._load()

    # ---- persistence
    def _load(self) -> None:
        if not self.path or not self.path.exists():
            return
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and isinstance(data.get("questions"), dict):
                self.state.update(data)
        except Exception:
            pass

    def save(self) -> None:
        if not self.path:
            return
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(self.state, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self.path)
        except Exception:
            pass

    # ---- observation
    def mark_page_absent(self, now: float | None = None) -> None:
        now = time.time() if now is None else float(now)
        with self._lock:
            self.state["page_visible"] = False
            self.state["updated_at"] = now
            for rec in self.state["questions"].values():
                if rec.get("visible"):
                    rec["visible"] = False
                    rec["dwell_s"] = self._settled_dwell(rec, now)
                    rec["last_absent_at"] = now
            self.save()

    def observe(self, analysis: dict[str, Any], now: float | None = None) -> dict[str, Any]:
        now = time.time() if now is None else float(now)
        with self._lock:
            st = self.state
            st["updated_at"] = now
            if not analysis.get("page_visible", False):
                st["page_visible"] = False
                if analysis.get("page_title"):
                    st["page_title"] = _clean_text(analysis.get("page_title"), 80)
                st["progress_note"] = _clean_text(analysis.get("progress_note"), 120)
                for rec in st["questions"].values():
                    if rec.get("visible"):
                        rec["visible"] = False
                        rec["dwell_s"] = self._settled_dwell(rec, now)
                        rec["last_absent_at"] = now
                self.save()
                return dict(st)

            st["page_visible"] = True
            if analysis.get("page_title"):
                st["page_title"] = _clean_text(analysis.get("page_title"), 80)
            if analysis.get("progress_note"):
                st["progress_note"] = _clean_text(analysis.get("progress_note"), 120)
            seen_ids: list[str] = []
            for item in analysis.get("questions") or []:
                qid = normalize_question_id(item.get("id") or "")
                if not qid:
                    continue
                seen_ids.append(qid)
                rec = st["questions"].get(qid)
                if rec is None:
                    rec = {"id": qid, "first_seen": now, "observations": 0, "dwell_s": 0.0,
                           "visible": True, "scratch": "", "thought": "", "stuck": "",
                           "quick_hint": "", "angles": [], "ai_status": "unknown",
                           "behavior": "observing", "confidence": 0.0, "scratch_changes": 0,
                           "last_scratch_change": 0.0}
                    st["questions"][qid] = rec
                else:
                    last_seen = float(rec.get("last_seen") or rec.get("first_seen") or 0.0)
                    absent_for = now - float(rec.get("last_absent_at") or last_seen)
                    long_gap = (now - last_seen) > self.reset_absent_s
                    if long_gap or (not rec.get("visible") and absent_for > self.reset_absent_s):
                        rec["first_seen"] = now
                        rec["scratch_changes"] = 0
                        rec["dwell_s"] = 0.0
                old_scratch = str(rec.get("scratch") or "")
                new_scratch = _clean_text(item.get("scratch"), 100)
                if new_scratch and new_scratch != old_scratch:
                    # 从空白到出现草稿，或草稿内容发生变化，都算一次草稿进展
                    rec["scratch_changes"] = int(rec.get("scratch_changes") or 0) + 1
                    rec["last_scratch_change"] = now
                rec["scratch"] = new_scratch or old_scratch
                rec["thought"] = _clean_text(item.get("thought"), 100) or rec.get("thought", "")
                rec["stuck"] = _clean_text(item.get("stuck"), 100) or rec.get("stuck", "")
                rec["quick_hint"] = _clean_text(item.get("quick_hint"), 120) or rec.get("quick_hint", "")
                angles = _clean_angles(item.get("angles"))
                if angles:
                    rec["angles"] = angles
                rec["ai_status"] = str(item.get("status") or "unknown")
                rec["confidence"] = float(item.get("confidence") or 0.0)
                rec["visible"] = True
                rec["last_seen"] = now
                rec["observations"] = int(rec.get("observations") or 0) + 1
                rec["dwell_s"] = round(max(0.0, now - float(rec.get("first_seen") or now)), 1)
                rec["behavior"] = self.predict_behavior(rec, now)
                rec.pop("last_absent_at", None)

            for qid, rec in st["questions"].items():
                if qid not in seen_ids and rec.get("visible"):
                    rec["visible"] = False
                    rec["dwell_s"] = self._settled_dwell(rec, now)
                    rec["last_absent_at"] = now

            focus = normalize_question_id(analysis.get("focus_question") or "")
            if focus and (focus in st["questions"] or focus in seen_ids):
                st["focus_id"] = focus
            elif st.get("focus_id") not in st["questions"]:
                st["focus_id"] = seen_ids[0] if seen_ids else ""

            # cap history
            if len(st["questions"]) > self.max_questions:
                ordered = sorted(st["questions"].values(),
                                 key=lambda r: float(r.get("last_seen") or r.get("first_seen") or 0.0),
                                 reverse=True)
                st["questions"] = {r["id"]: r for r in ordered[:self.max_questions]}
            self.save()
            return dict(st)

    def _settled_dwell(self, rec: dict[str, Any], now: float) -> float:
        first = float(rec.get("first_seen") or now)
        return round(max(float(rec.get("dwell_s") or 0.0), now - first), 1)

    def predict_behavior(self, rec: dict[str, Any], now: float) -> str:
        """Blend the vision model's status with local dwell / scratch heuristics."""
        ai = str(rec.get("ai_status") or "unknown")
        if ai in ("stuck", "no_idea", "solved"):
            return ai
        first = float(rec.get("first_seen") or now)
        dwell = max(0.0, now - first)
        scratch = str(rec.get("scratch") or "")
        has_scratch = _scratch_present(scratch)
        changes = int(rec.get("scratch_changes") or 0)
        last_change = float(rec.get("last_scratch_change") or 0.0)
        recent_change = bool(last_change and (now - last_change) <= 20.0)
        if has_scratch and (recent_change or dwell < 30.0 or ai == "writing"):
            return "writing"
        if has_scratch and dwell >= 45.0:
            return "stuck"
        if not has_scratch and dwell >= 25.0:
            return "no_idea"
        if dwell >= 5.0:
            return "thinking"
        return "observing"

    # ---- lookup / prompt
    def _fresh(self, rec: dict[str, Any] | None, now: float) -> bool:
        if not rec:
            return False
        last = float(rec.get("last_seen") or rec.get("first_seen") or 0.0)
        return (now - last) <= self.ttl_s

    def match(self, question: str, now: float | None = None) -> dict[str, Any] | None:
        now = time.time() if now is None else float(now)
        with self._lock:
            qs = self.state.get("questions") or {}
            ids = extract_question_ids(question)
            for qid in ids:
                rec = qs.get(qid)
                if rec and self._fresh(rec, now):
                    return self._snapshot(rec, now)
            text = str(question or "")
            refers_current = bool(re.search(r"这道|这题|这个题|本题|当前|现在|刚才|上面|这一题|接着|还是不会|没思路", text))
            if not ids or refers_current:
                focus = str(self.state.get("focus_id") or "")
                rec = qs.get(focus)
                if rec and self._fresh(rec, now):
                    return self._snapshot(rec, now)
                fresh = [r for r in qs.values() if self._fresh(r, now)]
                if fresh:
                    fresh.sort(key=lambda r: float(r.get("last_seen") or 0.0), reverse=True)
                    return self._snapshot(fresh[0], now)
            # exact numeric mention without "第X题"
            for token in re.findall(r"\b([0-9]{1,3})\b", text):
                rec = qs.get(str(int(token)))
                if rec and self._fresh(rec, now):
                    return self._snapshot(rec, now)
            return None

    def _snapshot(self, rec: dict[str, Any], now: float) -> dict[str, Any]:
        snap = dict(rec)
        snap["dwell_s"] = self._settled_dwell(rec, now) if rec.get("visible") else float(rec.get("dwell_s") or 0.0)
        snap["behavior"] = self.predict_behavior(rec, now) if rec.get("visible") else rec.get("behavior", "unknown")
        snap["age_s"] = round(max(0.0, now - float(rec.get("last_seen") or now)), 1)
        return snap

    def prompt_block(self, question: str, now: float | None = None, max_chars: int = 1400) -> str:
        now = time.time() if now is None else float(now)
        rec = self.match(question, now)
        if not rec:
            return ""
        dwell = int(round(float(rec.get("dwell_s") or 0.0)))
        behavior_cn = {
            "observing": "刚开始看题",
            "thinking": "在思考/审题",
            "writing": "在动笔写草稿",
            "stuck": "可能卡住了",
            "no_idea": "可能还没有思路",
            "solved": "看起来已经完成",
            "unknown": "暂不确定",
        }.get(str(rec.get("behavior") or "unknown"), "暂不确定")
        lines = [
            "【后台预思考（此前静默观察同一纸面所得，仅供加速参考；必须以本次最新图片为准，题号/题面不符则忽略本段）】",
            f"当前关注：第{rec.get('id')}题（约 {dwell // 60}分{dwell % 60:02d}秒，{behavior_cn}；{int(rec.get('age_s') or 0)} 秒前观察，置信度 {float(rec.get('confidence') or 0):.2f}）",
        ]
        if rec.get("scratch"):
            lines.append("草稿观察：" + str(rec["scratch"])[:120])
        if rec.get("thought"):
            lines.append("推测当前思路：" + str(rec["thought"])[:120])
        if rec.get("stuck"):
            lines.append("可能卡点：" + str(rec["stuck"])[:120])
        if rec.get("quick_hint"):
            lines.append("备用首步提示：" + str(rec["quick_hint"])[:140])
        angles = rec.get("angles") or []
        if angles:
            lines.append("已准备好的备用方法：")
            for i, a in enumerate(angles[:4], 1):
                lines.append(f"{i}. {str(a)[:100]}")
        block = "\n".join(lines)
        return block[:max_chars]

    # ---- display helpers
    def status_text(self, now: float | None = None) -> str:
        now = time.time() if now is None else float(now)
        with self._lock:
            if not self.state.get("page_visible"):
                if self.state.get("questions") or self.state.get("updated_at"):
                    return "后台陪学：卷面暂离，等待回到镜头前"
                return ""
            rec = self.match("", now) or None
            if not rec:
                return str(self.state.get("page_title") or "")
            dwell = int(round(float(rec.get("dwell_s") or 0.0)))
            mm, ss = divmod(dwell, 60)
            bits = [f"第{rec.get('id')}题", f"停留{mm}:{ss:02d}"]
            if _scratch_present(str(rec.get("scratch") or "")):
                bits.append("草稿✓")
            n_angles = len(rec.get("angles") or [])
            if n_angles:
                bits.append(f"已备{n_angles}条思路")
            return " · ".join(bits)

    def detail_text(self, now: float | None = None) -> str:
        now = time.time() if now is None else float(now)
        with self._lock:
            rec = self.match("", now)
            if not rec:
                return str(self.state.get("page_title") or "")
            lines = []
            if self.state.get("page_title"):
                lines.append(f"页面：{self.state['page_title']}")
            if self.state.get("progress_note"):
                lines.append(f"进度：{self.state['progress_note']}")
            lines.append(f"第{rec.get('id')}题：{self.status_text(now)}")
            if rec.get("scratch"):
                lines.append("草稿：" + str(rec["scratch"]))
            if rec.get("thought"):
                lines.append("推测思路：" + str(rec["thought"]))
            if rec.get("stuck"):
                lines.append("可能卡点：" + str(rec["stuck"]))
            if rec.get("angles"):
                lines.append("已备方法：" + "；".join(str(a) for a in rec["angles"][:3]))
            return "\n".join(lines)