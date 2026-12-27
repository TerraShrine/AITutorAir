#!/usr/bin/env python3
"""MiniSkydive 会话与历史存储（纯本地 JSON，原子写入，线程安全）。

一个 session = 从一次「加特林」开始，到下一次「加特林」之前结束；
session 内记录原问题、所有补充要求、每次快答以及最后“整段打通”的完整解答。
另外首次运行会把旧的 solutions/board_*.md 回填成历史记录，保证旧问题也能回看。
"""
from __future__ import annotations

import copy
import datetime as _dt
import json
import os
import re
import threading
import time
from pathlib import Path
from typing import Any

from app import APPDIR, SOLUTION_DIR


def _iso(ts: float | None = None) -> str:
    return _dt.datetime.fromtimestamp(float(ts if ts is not None else time.time())).isoformat(timespec="seconds")


def combine_session_question(base: str, supplements: list[str]) -> str:
    """把原问题和会话内补充要求合并成一条完整提问。"""
    base = (base or "").strip()
    supps = [str(s).strip().rstrip("。；;") for s in (supplements or []) if str(s).strip()]
    if not base:
        return ""
    if not supps:
        return base
    if len(supps) == 1:
        sup_text = supps[0]
    else:
        sup_text = "；".join(f"({i + 1}) {x}" for i, x in enumerate(supps))
    return (
        f"{base.rstrip('。')}。补充要求：{sup_text}。"
        "（这是学生在同一个会话里逐步补充的完整要求，请把原问题和所有补充作为一个整体，重新做通并给出完整的思路、关键步骤和解题方法）"
    )


class SessionStore:
    def __init__(self, path: Path | str | None = None,
                 solutions_dir: Path | str | None = None,
                 backfill: bool = True) -> None:
        self.path = Path(path or os.environ.get("SKYDIVE_SESSIONS_PATH") or (APPDIR / "sessions.json"))
        self.solutions_dir = Path(solutions_dir or os.environ.get("SKYDIVE_SOLUTIONS_DIR") or SOLUTION_DIR)
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {"version": 1, "next_seq": 1, "sessions": [], "legacy_backfilled": False}
        self._load()
        if backfill:
            try:
                self.backfill_legacy()
            except Exception:
                pass

    # ---- persistence
    def _load(self) -> None:
        try:
            if self.path.exists():
                data = json.loads(self.path.read_text(encoding="utf-8", errors="ignore"))
                if isinstance(data, dict) and isinstance(data.get("sessions"), list):
                    data.setdefault("version", 1)
                    data.setdefault("next_seq", len(data["sessions"]) + 1)
                    data.setdefault("legacy_backfilled", False)
                    self._data = data
        except Exception:
            self._data = {"version": 1, "next_seq": 1, "sessions": [], "legacy_backfilled": False}

    def _save_locked(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(self.path.suffix + ".tmp")
            tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except Exception:
            pass

    # ---- legacy backfill
    def backfill_legacy(self) -> int:
        """把已有 solutions/board_*.md 转成可回看的历史条目（只做一次）。"""
        with self._lock:
            if self._data.get("legacy_backfilled"):
                return 0
            added = 0
            existing_ids = {str(s.get("id")) for s in self._data.get("sessions", [])}
            if self.solutions_dir.exists():
                files = sorted(self.solutions_dir.glob("board_*.md"), key=lambda p: p.stat().st_mtime)
                for p in files:
                    sid = "legacy_" + p.stem.replace("board_", "")
                    if sid in existing_ids:
                        continue
                    try:
                        raw = p.read_text(encoding="utf-8", errors="ignore").strip()
                    except Exception:
                        continue
                    if not raw:
                        continue
                    m = re.match(r"提问：\s*(.*?)\n耗时：\s*([0-9.]+)s\s*\n+(.*)", raw, re.S)
                    if m:
                        question, secs, answer = m.group(1).strip(), float(m.group(2) or 0), m.group(3).strip()
                    else:
                        answer = raw
                        question = "(旧记录，未保存提问原文)"
                        secs = 0.0
                    if not answer:
                        continue
                    try:
                        ts = p.stat().st_mtime
                    except Exception:
                        ts = time.time()
                    rec = {
                        "id": sid, "started_at": _iso(ts), "started_ts": ts,
                        "ended_at": _iso(ts), "ended_ts": ts, "closed_reason": "legacy",
                        "legacy": True, "title": question[:60],
                        "base_question": question, "supplements": [],
                        "revision": 1, "synthesis_revision": 1, "synthesis_done": True,
                        "raw_answer": answer, "raw_question": question,
                        "final_answer": "", "final_question": "", "final_ts": "",
                        "turns": [
                            {"ts": _iso(ts), "role": "user", "kind": "question", "text": question},
                            {"ts": _iso(ts), "role": "assistant", "kind": "answer", "question": question,
                             "text": answer, "seconds": secs, "source": "legacy"},
                        ],
                    }
                    self._data["sessions"].append(rec)
                    existing_ids.add(sid)
                    added += 1
            # 按时间升序保存（展示时再倒序）
            self._data["sessions"].sort(key=lambda s: float(s.get("started_ts") or 0))
            self._data["legacy_backfilled"] = True
            self._save_locked()
            return added

    # ---- session lifecycle
    def start_session(self) -> dict[str, Any]:
        with self._lock:
            now = time.time()
            seq = int(self._data.get("next_seq", 1))
            self._data["next_seq"] = seq + 1
            sid = "s" + _dt.datetime.fromtimestamp(now).strftime("%Y%m%d_%H%M%S") + f"_{seq:03d}"
            rec = {
                "id": sid, "started_at": _iso(now), "started_ts": now,
                "ended_at": "", "ended_ts": 0.0, "closed_reason": "",
                "legacy": False, "title": "",
                "base_question": "", "supplements": [],
                "revision": 0, "synthesis_revision": -1, "synthesis_done": False,
                "synthesis_error": "",
                "raw_answer": "", "raw_question": "",
                "final_answer": "", "final_question": "", "final_ts": "",
                "turns": [],
            }
            self._data["sessions"].append(rec)
            # 控制体积：保留最近 500 条非 legacy 记录
            non_legacy = [s for s in self._data["sessions"] if not s.get("legacy")]
            if len(non_legacy) > 500:
                drop = {s["id"] for s in non_legacy[:-500]}
                self._data["sessions"] = [s for s in self._data["sessions"] if s.get("id") not in drop]
            self._save_locked()
            return copy.deepcopy(rec)

    def record_user(self, session_id: str, kind: str, text: str) -> None:
        """kind: question（首问）| supplement（补充）| end | note（记忆命令等）"""
        with self._lock:
            rec = self._find_locked(session_id)
            if rec is None:
                return
            now = time.time()
            text = str(text or "").strip()
            rec.setdefault("turns", []).append({"ts": _iso(now), "role": "user", "kind": kind, "text": text})
            if kind == "question" and not rec.get("base_question"):
                rec["base_question"] = text
                rec["title"] = text[:60]
            elif kind == "supplement":
                rec.setdefault("supplements", []).append(text.rstrip("。；;"))
            if kind in ("question", "supplement"):
                rec["revision"] = int(rec.get("revision") or 0) + 1
                rec["synthesis_error"] = ""
            self._save_locked()

    def record_assistant(self, session_id: str, kind: str, text: str, *,
                         seconds: float = 0.0, usage: dict[str, Any] | None = None,
                         question: str = "", extra: dict[str, Any] | None = None) -> None:
        """kind: answer（单次快答）| synthesis（整段会话打通版）"""
        with self._lock:
            rec = self._find_locked(session_id)
            if rec is None:
                return
            now = time.time()
            text = str(text or "").strip()
            turn = {
                "ts": _iso(now), "ts_epoch": now, "role": "assistant", "kind": kind,
                "question": question, "text": text, "seconds": round(float(seconds or 0), 2),
                "usage": usage or {},
            }
            if isinstance(extra, dict):
                for k, v in extra.items():
                    if v not in (None, "", [], {}):
                        turn[k] = v
            rec.setdefault("turns", []).append(turn)
            if kind == "answer":
                rec["raw_answer"] = text
                rec["raw_question"] = question
            elif kind == "synthesis":
                rec["final_answer"] = text
                rec["final_question"] = question
                rec["final_ts"] = _iso(now)
                rec["synthesis_done"] = True
                rec["synthesis_revision"] = int(rec.get("revision") or 0)
                rec["synthesis_error"] = ""
            self._save_locked()

    def record_error(self, session_id: str, kind: str, message: str) -> None:
        with self._lock:
            rec = self._find_locked(session_id)
            if rec is None:
                return
            now = time.time()
            rec.setdefault("turns", []).append({
                "ts": _iso(now), "role": "system", "kind": kind,
                "text": str(message or "")[:400],
            })
            if kind == "synthesis_error":
                rec["synthesis_error"] = str(message or "")[:400]
            self._save_locked()

    def close_session(self, session_id: str, reason: str = "next_wake") -> None:
        with self._lock:
            rec = self._find_locked(session_id)
            if rec is None:
                return
            if not rec.get("ended_at"):
                now = time.time()
                rec["ended_at"] = _iso(now)
                rec["ended_ts"] = now
                rec["closed_reason"] = reason
            self._save_locked()

    # ---- queries
    def _find_locked(self, session_id: str) -> dict[str, Any] | None:
        for s in self._data.get("sessions", []):
            if s.get("id") == session_id:
                return s
        return None

    def get(self, session_id: str) -> dict[str, Any] | None:
        with self._lock:
            rec = self._find_locked(str(session_id))
            return copy.deepcopy(rec) if rec is not None else None

    def update(self, session_id: str, **fields: Any) -> None:
        with self._lock:
            rec = self._find_locked(session_id)
            if rec is None:
                return
            rec.update(fields)
            self._save_locked()

    def list_sessions(self, newest_first: bool = True) -> list[dict[str, Any]]:
        with self._lock:
            out = copy.deepcopy(self._data.get("sessions", []))
        out.sort(key=lambda s: float(s.get("started_ts") or 0), reverse=newest_first)
        return out

    def combined_question(self, session_id: str) -> str:
        rec = self.get(session_id)
        if not rec:
            return ""
        return combine_session_question(rec.get("base_question", ""), rec.get("supplements", []))

    def stats(self) -> dict[str, int]:
        with self._lock:
            sessions = self._data.get("sessions", [])
            return {
                "sessions": len(sessions),
                "legacy": sum(1 for s in sessions if s.get("legacy")),
                "finalized": sum(1 for s in sessions if s.get("final_answer")),
            }
